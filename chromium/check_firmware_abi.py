#!/usr/bin/env python3
# Copyright (c) 2026 ls-jl.
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#
# 本文件是 Pb 项目的一部分。
# 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
#
# This file is part of Pb.
# Choose GNU AGPL version 3 only, or separate written authorization
# from the applicable rightsholder(s), limited to the rights expressly granted.
#
# 第三方材料仍适用其原有许可。
# Third-party materials remain under their respective licenses.
"""Compare packaged versioned imports with actual firmware/sysroot providers."""

import argparse
from dataclasses import dataclass
from functools import lru_cache
import json
from pathlib import Path

from elftools.elf.elffile import ELFFile


@dataclass
class Interface:
    needed: tuple = ()
    required_versions: tuple = ()
    imports: tuple = ()
    versions: frozenset = frozenset()
    exports: frozenset = frozenset()


PREFIXES = ('GLIBC_', 'GLIBCXX_', 'CXXABI_', 'GCC_')


@lru_cache(maxsize=256)
def interface(path):
    with path.open('rb') as stream:
        if stream.read(4) != b'\x7fELF':
            return Interface()
        stream.seek(0)
        elf = ELFFile(stream)
        if elf['e_machine'] != 'EM_AARCH64':
            raise ValueError(f'Non-AArch64 ABI input: {path}')
        dynamic = elf.get_section_by_name('.dynamic')
        needed = tuple(tag.needed for tag in dynamic.iter_tags('DT_NEEDED')) if dynamic else ()
        definitions = elf.get_section_by_name('.gnu.version_d')
        required = elf.get_section_by_name('.gnu.version_r')
        indices = elf.get_section_by_name('.gnu.version')
        symbols = elf.get_section_by_name('.dynsym')
        defs = {item['vd_ndx']: next(aux).name for item, aux in definitions.iter_versions()} if definitions else {}
        names = {item['vna_other'] & 0x7fff: (provider.name, item.name)
                 for provider, aux in required.iter_versions() for item in aux} if required else {}
        exported, imported = set(), set()
        if indices and symbols:
            for i, sym in enumerate(symbols.iter_symbols()):
                index = indices.get_symbol(i).entry['ndx']
                if not isinstance(index, int):
                    continue
                index &= 0x7fff
                if sym['st_shndx'] == 'SHN_UNDEF' and index in names and sym['st_info']['bind'] != 'STB_WEAK':
                    provider, version = names[index]
                    if version.startswith(PREFIXES):
                        imported.add((provider, version, sym.name))
                elif (sym['st_shndx'] != 'SHN_UNDEF' and index in defs and
                      sym['st_info']['bind'] != 'STB_LOCAL' and
                      sym['st_other']['visibility'] in ('STV_DEFAULT', 'STV_PROTECTED')):
                    exported.add((sym.name, defs[index]))
        return Interface(needed, tuple(sorted(set(names.values()))), tuple(sorted(imported)),
                         frozenset(defs.values()), frozenset(exported))


def compare(paths, provider_dirs, *, runtime=None):
    missing = {}
    for name, path in paths:
        obj = interface(path)
        if not obj.needed and not obj.required_versions:
            continue
        # g29's loader scope differs from ordinary renderer/Browser scope.
        # An input outside the GPU directory never silently resolves to Mali.
        scoped_gpu = name.startswith('gpu/mali/') or name == 'libexec/pen-gpu-probe'
        package_dirs = [runtime/'gpu/mali/lib'] if runtime and scoped_gpu else []
        if runtime:
            package_dirs += [runtime, runtime/'lib']
        search = (*package_dirs, *provider_dirs)
        closure = {}
        pending = set(obj.needed)
        while pending - closure.keys():
            library = min(pending - closure.keys())
            if '/' in library:
                raise ValueError(f'Invalid absolute/relative dependency: {library}')
            provider = next((d / library for d in search if (d / library).is_file()), None)
            closure[library] = interface(provider) if provider else None
            if provider:
                pending.update(closure[library].needed)
            else:
                missing.setdefault(name, set()).add(f'{library}: missing dependency')
        for library, version in obj.required_versions:
            supplier = closure.get(library)
            if supplier is None or version not in supplier.versions:
                missing.setdefault(name, set()).add(f'{library}: missing version {version}')
        # The version node must exist in its declared provider, but a symbol
        # can legally be supplied by another object in the search closure.
        # Mali on 2.31, for example, can resolve wait@GLIBC_2.17 from libc.
        symbols = set().union(*(lib.exports for lib in closure.values() if lib))
        symbols.update(obj.exports)
        for library, version, symbol in obj.imports:
            if (symbol, version) not in symbols:
                missing.setdefault(name, set()).add(f'{library}:{symbol}@{version}')
    return {name: sorted(symbols) for name, symbols in sorted(missing.items())}


def firmware_dirs(sysroot):
    return [sysroot / d for d in ('lib/aarch64-linux-gnu', 'usr/lib/aarch64-linux-gnu', 'lib', 'usr/lib')]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', required=True, type=Path)
    parser.add_argument('--sysroot', required=True, type=Path)
    parser.add_argument('--jsapi', type=Path)
    args = parser.parse_args()
    manifest = json.loads((args.runtime / 'runtime-manifest.json').read_text())
    paths = [(row['path'], args.runtime / row['path']) for row in manifest['files']]
    if args.jsapi:
        paths.append(('JSAPI', args.jsapi))
    missing = compare(paths, firmware_dirs(args.sysroot), runtime=args.runtime)
    print(json.dumps({'compatible': not missing, 'missing': missing}, indent=2))
    return int(bool(missing))


if __name__ == '__main__':
    raise SystemExit(main())
