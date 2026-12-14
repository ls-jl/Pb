#!/usr/bin/env python3
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Read-only AArch64 function/direct-relocation comparison, not a module ABI gate."""
import argparse
import hashlib
import json
from pathlib import Path

import elftools
from elftools.elf.elffile import ELFFile
from elftools.elf.relocation import RelocationSection
from elftools.elf.sections import SymbolTableSection


def digest(data):
    return hashlib.sha256(data).hexdigest()


def inspect(path):
    with path.open('rb') as stream:
        file_sha = hashlib.file_digest(stream, 'sha256').hexdigest()
        stream.seek(0)
        elf = ELFFile(stream)
        if elf.elfclass != 64 or elf['e_machine'] != 'EM_AARCH64' or elf['e_type'] != 'ET_REL' or not elf.little_endian:
            raise ValueError('Requires little-endian AArch64 relocatable ELF: ' + str(path))
        symtab = elf.get_section_by_name('.symtab')
        if not isinstance(symtab, SymbolTableSection):
            raise ValueError('Missing symbol table: ' + str(path))
        sections = list(elf.iter_sections())
        data = {index: section.data() for index, section in enumerate(sections)
                if section['sh_flags'] & 2 and section['sh_type'] != 'SHT_NOBITS'}
        allocated = {}
        for index, section in enumerate(sections):
            if not section['sh_flags'] & 2:
                continue
            if section.name in allocated:
                raise ValueError('Ambiguous allocated section name: ' + section.name)
            allocated[section.name] = dict(type=section['sh_type'], flags=section['sh_flags'],
                size=section['sh_size'], sha256=digest(data[index]) if index in data else None)
        relocations = {}
        scaffold = []
        for section in sections:
            if not isinstance(section, RelocationSection):
                continue
            target_index = section['sh_info']
            if not 0 < target_index < len(sections):
                raise ValueError('Invalid relocation target section')
            if not sections[target_index]['sh_flags'] & 4:
                continue
            if not section.is_RELA():
                raise ValueError('Unexpected non-RELA AArch64 code relocation')
            symbols = sections[section['sh_link']]
            if not isinstance(symbols, SymbolTableSection):
                raise ValueError('Invalid relocation symbol table')
            for relocation in section.iter_relocations():
                symbol = symbols.get_symbol(relocation['r_info_sym'])
                index = symbol['st_shndx']
                definition = sections[index].name if isinstance(index, int) else index
                reference = dict(name=symbol.name, section=definition, value=symbol['st_value'],
                    size=symbol['st_size'], type=symbol['st_info']['type'], binding=symbol['st_info']['bind'])
                if symbol.name == '__this_module':
                    if (symbol['st_info']['bind'] != 'STB_GLOBAL' or
                        (definition == 'SHN_UNDEF' and symbol['st_info']['type'] not in ('STT_NOTYPE', 'STT_OBJECT')) or
                        (definition == '.gnu.linkonce.this_module' and symbol['st_info']['type'] != 'STT_OBJECT') or
                        definition not in ('SHN_UNDEF', '.gnu.linkonce.this_module')):
                        raise ValueError('Unexpected __this_module definition')
                    scaffold.append(reference)
                    # The final .mod.o defines this symbol; an aggregate .o does not.
                    reference = dict(name='__this_module', module_scaffolding=True)
                offset = relocation['r_offset']
                if not 0 <= offset < sections[target_index]['sh_size']:
                    raise ValueError('Relocation offset exceeds its code section')
                relocations.setdefault(target_index, []).append(dict(offset=offset,
                    type=relocation['r_info_type'], addend=relocation['r_addend'], symbol=reference))
        functions = {}
        for symbol in symtab.iter_symbols():
            if symbol['st_info']['type'] != 'STT_FUNC' or not symbol['st_size'] or not symbol.name:
                continue
            index = symbol['st_shndx']
            if not isinstance(index, int):
                continue
            if index not in data or not sections[index]['sh_flags'] & 4:
                raise ValueError('Function outside initialized executable section: ' + symbol.name)
            start = symbol['st_value'] - sections[index]['sh_addr']
            end = start + symbol['st_size']
            if start < 0 or end > len(data[index]):
                raise ValueError('Function exceeds its code section: ' + symbol.name)
            records = [dict(record, offset=record['offset'] - start)
                       for record in relocations.get(index, []) if start <= record['offset'] < end]
            records.sort(key=lambda value: json.dumps(value, sort_keys=True))
            functions.setdefault(symbol.name, []).append(dict(section=sections[index].name,
                bytes=symbol['st_size'], body_sha256=digest(data[index][start:end]), relocations=records))
        for group in functions.values():
            group.sort(key=lambda value: json.dumps(value, sort_keys=True))
        return dict(path=str(path.resolve()), sha256=file_sha, functions=functions,
            function_symbols=sum(map(len, functions.values())), allocated_sections=allocated,
            undefined_symbols=sorted({symbol.name for symbol in symtab.iter_symbols()
                                     if symbol.name and symbol['st_shndx'] == 'SHN_UNDEF'}),
            this_module_references=scaffold)


def compare(left, right):
    a, b = inspect(left), inspect(right)
    common = sorted(a['functions'].keys() & b['functions'].keys())
    matched = [name for name in common if a['functions'][name] == b['functions'][name]]
    matched_set = set(matched)
    different = [name for name in common if name not in matched_set]
    def bodies(group):
        return sorted((item['section'], item['bytes'], item['body_sha256']) for item in group)
    body_equal = [name for name in common if bodies(a['functions'][name]) == bodies(b['functions'][name])]
    section_names = sorted(a['allocated_sections'].keys() | b['allocated_sections'].keys())
    return dict(kind='g17-function-and-direct-relocation-comparison', left=a, right=b,
        analyzer_sha256=digest(Path(__file__).read_bytes()), elftools_version=elftools.__version__,
        matched_names=matched, different_names=different,
        body_equal_names=body_equal,
        added_undefined_symbols=sorted(set(b['undefined_symbols']) - set(a['undefined_symbols'])),
        removed_undefined_symbols=sorted(set(a['undefined_symbols']) - set(b['undefined_symbols'])),
        missing_right=sorted(a['functions'].keys() - b['functions'].keys()),
        added_right=sorted(b['functions'].keys() - a['functions'].keys()),
        allocated_section_differences=[name for name in section_names
            if a['allocated_sections'].get(name) != b['allocated_sections'].get(name)],
        scope='Function bytes and direct code relocations only; data, export and module-layout equivalence not established',
        module_abi_accepted=False, hardware_accepted=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--original', type=Path, required=True)
    parser.add_argument('--candidate', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(compare(args.original, args.candidate), indent=2))


if __name__ == '__main__':
    main()
