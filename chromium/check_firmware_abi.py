#!/usr/bin/env python3
"""Compare packaged versioned imports with actual firmware/sysroot providers."""

import argparse
import json
from pathlib import Path

from elftools.elf.elffile import ELFFile


def exports(path):
    with path.open('rb') as stream:
        elf = ELFFile(stream)
        definitions = elf.get_section_by_name('.gnu.version_d')
        versions = elf.get_section_by_name('.gnu.version')
        symbols = elf.get_section_by_name('.dynsym')
        if elf['e_machine'] != 'EM_AARCH64' or not (definitions and versions and symbols):
            return set()
        names = {item['vd_ndx']: next(aux).name for item, aux in definitions.iter_versions()}
        return {(sym.name, names[index & 0x7fff]) for i, sym in enumerate(symbols.iter_symbols())
                if sym['st_shndx'] != 'SHN_UNDEF' and sym['st_info']['bind'] != 'STB_LOCAL' and
                isinstance(index := versions.get_symbol(i).entry['ndx'], int) and (index & 0x7fff) in names}


def imports(path):
    with path.open('rb') as stream:
        if stream.read(4) != b'\x7fELF':
            return
        stream.seek(0)
        elf = ELFFile(stream)
        needed = elf.get_section_by_name('.gnu.version_r')
        versions = elf.get_section_by_name('.gnu.version')
        symbols = elf.get_section_by_name('.dynsym')
        if not (needed and versions and symbols):
            return
        names = {item['vna_other'] & 0x7fff: (provider.name, item.name)
                 for provider, aux in needed.iter_versions() for item in aux}
        for i, sym in enumerate(symbols.iter_symbols()):
            index = versions.get_symbol(i).entry['ndx']
            if sym['st_shndx'] == 'SHN_UNDEF' and isinstance(index, int) and (index & 0x7fff) in names:
                provider, version = names[index & 0x7fff]
                if version.startswith(('GLIBC_', 'GLIBCXX_', 'CXXABI_')):
                    yield provider, version, sym.name


def compare(paths, provider_dirs):
    providers = {}
    missing = {}
    for name, path in paths:
        for library, version, symbol in imports(path):
            if library not in providers:
                provider = next((d / library for d in provider_dirs if (d / library).is_file()), None)
                providers[library] = exports(provider) if provider else set()
            if (symbol, version) not in providers[library]:
                missing.setdefault(name, set()).add(f'{library}:{symbol}@{version}')
    return {name: sorted(symbols) for name, symbols in sorted(missing.items())}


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
    provider_dirs = [args.sysroot / d for d in ('lib/aarch64-linux-gnu', 'usr/lib/aarch64-linux-gnu', 'lib', 'usr/lib')]
    missing = compare(paths, provider_dirs)
    print(json.dumps({'compatible': not missing, 'missing': missing}, indent=2))
    return int(bool(missing))


if __name__ == '__main__':
    raise SystemExit(main())
