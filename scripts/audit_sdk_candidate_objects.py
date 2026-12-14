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
"""Build full JSAPI and relink without exactly three SDK objects, outside the tree.

Requires pyelftools (the build host venv provides it). Produces an experimental
receipt, never a production build manifest or a deletion/host-ABI approval.
"""

import argparse
import difflib
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone

from elftools.elf.elffile import ELFFile
from elftools.elf.relocation import RelocationSection

import audit_falcon_sdk as sdk


CANDIDATES = ('JQIterObject.cpp', 'JQPublishObject.cpp', 'JQTypes.cpp')
OBJECT_PREFIX = 'CMakeFiles/jsapi_browser.dir/iot-miniapp-sdk/src/jqutil_v2/'
INIT_PREFIXES = ('.init', '.fini', '.preinit_array', '.ctors', '.dtors')


def pin(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def inventory(directory):
    result = {}
    for path in sorted(directory.rglob('*')):
        name = path.relative_to(directory).as_posix()
        if path.is_symlink():
            result[name] = {'symlink': os.readlink(path)}
            if path.is_file():
                result[name]['sha256'] = pin(path)
        elif path.is_file():
            result[name] = {'sha256': pin(path), 'size': path.stat().st_size}
    return result


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + '\n')


def source_snapshot(root):
    result = sdk.snapshot(root)
    for name in ('audit_falcon_sdk.py', 'audit_sdk_candidate_objects.py',
                 'test_sdk_candidate_objects.py'):
        result['scripts/' + name] = pin(root / 'scripts' / name)
    return result


def candidate_link(original, output):
    expected = {OBJECT_PREFIX + name + '.o' for name in CANDIDATES}
    if any(arg.startswith('@') for arg in original):
        raise ValueError('Response files require explicit review')
    if original.count('-o') != 1:
        raise ValueError('Expected exactly one linker output')
    for obj in expected:
        if original.count(obj) != 1:
            raise ValueError('Missing or duplicate candidate object: ' + obj)
    result = [arg for arg in original if arg not in expected]
    result[result.index('-o') + 1] = str(output)
    return result, sorted(expected)


def compare_symbols(full, candidate):
    exports = lambda rows: {s['name']: s for s in rows if not s['undefined']
                           and s['visibility'] in ('DEFAULT', 'PROTECTED')}
    imports = lambda rows: {s['name']: s for s in rows if s['undefined']}
    f, c = exports(full), exports(candidate)
    fu, cu = imports(full), imports(candidate)
    return {
        'full_export_count': len(f), 'candidate_export_count': len(c),
        'full_undefined_count': len(fu), 'candidate_undefined_count': len(cu),
        'removed_exports': sorted(f.keys() - c.keys()),
        'retained_exports': sorted(f.keys() & c.keys()),
        'added_exports': sorted(c.keys() - f.keys()),
        'new_undefined': [cu[n] for n in sorted(cu.keys() - fu.keys())],
        'removed_undefined': [fu[n] for n in sorted(fu.keys() - cu.keys())],
        'changed_retained_metadata': [dict(name=n, full=f[n], candidate=c[n])
                                      for n in sorted(f.keys() & c.keys()) if f[n] != c[n]],
        'changed_undefined_metadata': [dict(name=n, full=fu[n], candidate=cu[n])
                                       for n in sorted(fu.keys() & cu.keys()) if fu[n] != cu[n]],
        'deletion_approved': False, 'host_abi_verified': False,
        'production_policy': 'retain-full-sdk',
    }


def symbol_rows(text):
    rows = sdk.symbols(text)
    sizes = {}
    for line in text.splitlines():
        fields = line.split()
        if len(fields) >= 8 and fields[0].rstrip(':').isdigit():
            sizes[fields[7]] = int(fields[2], 16 if fields[2].startswith('0x') else 10)
    return [dict(row, size=sizes[row['name']]) for row in rows]


def inspect_elf(path):
    with path.open('rb') as stream:
        elf = ELFFile(stream)
        if elf.elfclass != 64 or elf['e_machine'] != 'EM_AARCH64':
            raise ValueError('Expected ELF64 AArch64: ' + str(path))
        all_symbols = list(elf.get_section_by_name('.symtab').iter_symbols())
        names = {}
        for symbol in all_symbols:
            if symbol.name and symbol['st_shndx'] != 'SHN_UNDEF':
                names.setdefault(symbol['st_value'], []).append(symbol.name)
        relocations = {}
        for section in elf.iter_sections():
            if isinstance(section, RelocationSection):
                for rel in section.iter_relocations():
                    relocations.setdefault(rel['r_offset'], []).append(dict(rel.entry))
        sections = []
        for section in elf.iter_sections():
            if not section.name.startswith(INIT_PREFIXES):
                continue
            data = section.data()
            row = dict(name=section.name, address=section['sh_addr'], size=len(data),
                       sha256=hashlib.sha256(data).hexdigest(), entries=[])
            if section['sh_type'] in ('SHT_INIT_ARRAY', 'SHT_FINI_ARRAY', 'SHT_PREINIT_ARRAY'):
                if len(data) % 8:
                    raise ValueError('Unexpected initializer entry size')
                for offset in range(0, len(data), 8):
                    address = section['sh_addr'] + offset
                    value = int.from_bytes(data[offset:offset + 8],
                                           'little' if elf.little_endian else 'big')
                    rels = relocations.get(address, [])
                    # R_AARCH64_RELATIVE has type 1027. Other relocation forms
                    # remain explicitly unresolved rather than guessed.
                    relatives = [r['r_addend'] for r in rels if r['r_info_type'] == 1027]
                    target = relatives[0] if len(relatives) == 1 else value
                    row['entries'].append(dict(offset=offset, target=target,
                                               symbols=sorted(names.get(target, [])),
                                               relocations=rels))
            sections.append(row)
        bodies = {}
        for symbol in all_symbols:
            index = symbol['st_shndx']
            if symbol['st_info']['type'] != 'STT_FUNC' or not isinstance(index, int):
                continue
            section = elf.get_section(index)
            start = symbol['st_value'] - section['sh_addr']
            data = section.data()[start:start + symbol['st_size']]
            bodies[symbol.name] = dict(size=symbol['st_size'],
                                       sha256=hashlib.sha256(data).hexdigest())
        return dict(sha256=pin(path), size=path.stat().st_size, sections=sections,
                    function_bodies=bodies)


def init_targets(inspection):
    return {s['name']: [e['symbols'] for e in s['entries']]
            for s in inspection['sections'] if s['entries']}


class Runner:
    def __init__(self, output):
        self.output = output
        self.commands = []
        self.env = dict(PATH=os.defpath, HOME=os.environ.get('HOME', '/tmp'),
                        LC_ALL='C', TZ='UTC')

    def run(self, argv, cwd, label):
        argv = list(map(str, argv))
        log = self.output / (label + '.log')
        self.commands.append(dict(argv=argv, cwd=str(cwd), log=log.name))
        write_json(self.output / 'commands.json', dict(environment=self.env, commands=self.commands))
        with log.open('w') as stream:
            process = subprocess.run(argv, cwd=cwd, env=self.env, stdout=stream,
                                     stderr=subprocess.STDOUT)
        self.commands[-1]['returncode'] = process.returncode
        write_json(self.output / 'commands.json', dict(environment=self.env, commands=self.commands))
        if process.returncode:
            raise RuntimeError('Command failed; see ' + str(log))
        return log.read_text()


def audit(root, toolchain, parent):
    root, toolchain, parent = root.resolve(), toolchain.resolve(), parent.resolve()
    if parent.is_relative_to(root):
        raise ValueError('Build parent must be outside the project')
    if not parent.is_dir():
        raise ValueError('Build parent must already exist')
    sdk.locked_sdk(root)
    output = Path(tempfile.mkdtemp(prefix='sdk-candidate-', dir=parent))
    print('Evidence directory: ' + str(output), flush=True)
    runner = Runner(output)
    prefix = toolchain / 'bin/aarch64-buildroot-linux-gnu-'
    cc, cxx, readelf, objdump = [Path(str(prefix) + suffix)
                               for suffix in ('gcc', 'g++', 'readelf', 'objdump')]
    before = source_snapshot(root)
    write_json(output / 'source-hashes.json', before)
    for name in before:
        destination = output / 'source' / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / name, destination)
    toolchain_before = inventory(toolchain)
    write_json(output / 'toolchain-hashes.json', toolchain_before)
    tools = {}
    for tool in (cc, cxx, readelf, objdump, Path(shutil.which('cmake')),
                 Path(shutil.which('make')), Path(sys.executable)):
        tools[str(tool)] = dict(realpath=str(tool.resolve()), sha256=pin(tool))
    for tool in ('cmake', 'make'):
        runner.run([tool, '--version'], output, tool + '-version')
    runner.run([sys.executable, '--version'], output, 'python-version')
    import elftools
    write_json(output / 'python-elftools-hashes.json', inventory(Path(elftools.__file__).parent))
    machine = runner.run([cxx, '-dumpmachine'], output, 'compiler-target').strip()
    if not machine.startswith('aarch64'):
        raise ValueError('Requires an AArch64 compiler')
    for tool in (cc, cxx, readelf, objdump):
        runner.run([tool, '--version'], output, tool.name + '-version')
    runner.run([cxx, '-print-sysroot'], output, 'compiler-sysroot')
    runner.run([cxx, '-print-search-dirs'], output, 'compiler-search-dirs')
    head = runner.run(['git', 'rev-parse', 'HEAD'], root, 'source-head').strip()
    runner.run(['git', 'status', '--porcelain=v1', '--untracked-files=all'], root, 'source-status')
    runner.run([sys.executable, '-B', root / 'scripts/test_sdk_candidate_objects.py'],
               root, 'focused-tests')
    build = output / 'build'
    runner.run(['cmake', '-G', 'Unix Makefiles', '-S', root / 'jsapi', '-B', build,
                '-DCMAKE_BUILD_TYPE=Release', '-DCMAKE_SYSTEM_NAME=Linux',
                '-DCMAKE_SYSTEM_PROCESSOR=aarch64', '-DCMAKE_C_COMPILER=' + str(cc),
                '-DCMAKE_CXX_COMPILER=' + str(cxx), '-DCMAKE_EXPORT_COMPILE_COMMANDS=ON'],
               output, 'configure')
    # Only one library link; no browser-spawn link can run alongside it.
    runner.run(['cmake', '--build', build, '--target', 'jsapi_browser', '-j6'], output, 'build')
    original = shlex.split((build / 'CMakeFiles/jsapi_browser.dir/link.txt').read_text())
    objects = [arg for arg in original if arg.endswith('.o')]
    if len(objects) != len(set(objects)):
        raise ValueError('Duplicate object on original link')
    compiled, dependencies = set(), set()
    for command in json.loads((build / 'compile_commands.json').read_text()):
        args = command.get('arguments') or shlex.split(command['command'])
        obj = args[args.index('-o') + 1]
        if not obj.startswith('CMakeFiles/jsapi_browser.dir/'):
            continue
        compiled.add(obj)
        depfile = build / (obj + '.d')
        dependencies.update((build / dep.replace('$$', '$')).resolve()
                            for dep in sdk.dep_paths(depfile.read_text()))
    if compiled != set(objects):
        raise ValueError('Compiled and linked JSAPI objects differ')
    # Build the expected paths directly from the immutable SDK inventory.
    expected_sdk = {'CMakeFiles/jsapi_browser.dir/iot-miniapp-sdk/' + name + '.o'
                    for name in json.loads((root / sdk.LOCK).read_text())['files']
                    if name.startswith('src/') and name.endswith('.cpp')}
    if {o for o in objects if '/iot-miniapp-sdk/' in o} != expected_sdk:
        raise ValueError('Not a full SDK baseline')
    for path in dependencies:
        if path.is_relative_to(root):
            name = path.relative_to(root).as_posix()
            if name not in before or before[name] != pin(path):
                raise ValueError('Unsnapshotted or changed project dependency: ' + name)
    dependency_hashes = {str(p): pin(p) for p in sorted(dependencies)}
    write_json(output / 'dependencies.json', dependency_hashes)
    write_json(output / 'objects.json', {obj: pin(build / obj) for obj in objects})
    full_dir, candidate_dir = output / 'full', output / 'candidate'
    full_dir.mkdir()
    candidate_dir.mkdir()
    full = full_dir / 'libjsapi_browser.so'
    candidate = candidate_dir / 'libjsapi_browser.so'
    shutil.copy2(build / 'libjsapi_browser.so', full)
    reduced, excluded = candidate_link(original, candidate)
    write_json(output / 'link-comparison.json', dict(cwd=str(build), full=original,
               candidate=reduced, excluded=excluded, only_other_change='-o output path'))
    # -### is a separate non-executing diagnostic; the actual relink is unchanged.
    runner.run([*original, '-###'], build, 'full-driver-plan')
    runner.run(reduced, build, 'candidate-link')
    rows, inspections = {}, {}
    for label, binary in (('full', full), ('candidate', candidate)):
        symbols = runner.run([readelf, '-W', '--dyn-syms', binary], output, label + '-dynsym')
        rows[label] = symbol_rows(symbols)
        inspections[label] = inspect_elf(binary)
        for suffix, flags in (('headers', ['-hW']), ('sections', ['-SW']),
                              ('symbols', ['-Ws']), ('relocations', ['-Wr']),
                              ('dynamic', ['-Wd']), ('versions', ['-WV']),
                              ('notes', ['-Wn'])):
            runner.run([readelf, *flags, binary], output, label + '-' + suffix)
        runner.run([objdump, '-drwC', binary], output, label + '-disassembly')
    for obj in excluded:
        label = Path(obj).name
        runner.run([readelf, '-WSsr', build / obj], output, label + '-elf')
        runner.run([objdump, '-drwC', build / obj], output, label + '-disassembly')
    diff = compare_symbols(rows['full'], rows['candidate'])
    full_exports = set(diff['retained_exports']) | set(diff['removed_exports'])
    ownership = {}
    for obj in objects:
        data = runner.run([readelf, '-Ws', build / obj], output, Path(obj).name + '-symbols')
        for symbol in sdk.symbols(data):
            if not symbol['undefined'] and symbol['name'] in full_exports:
                ownership.setdefault(symbol['name'], []).append(obj)
    diff['removed_export_providers'] = {name: ownership.get(name, [])
                                        for name in diff['removed_exports']}
    diff['retained_candidate_exports'] = {name: owners for name, owners in ownership.items()
                                          if name in diff['retained_exports']
                                          and any(o in excluded for o in owners)}
    bodies_f = inspections['full']['function_bodies']
    bodies_c = inspections['candidate']['function_bodies']
    diff['changed_retained_function_bytes'] = [n for n in diff['retained_exports']
                                               if n in bodies_f and n in bodies_c
                                               and bodies_f[n] != bodies_c[n]]
    diff['function_comparison_caveat'] = 'Raw bytes include relocated addresses; not semantic equivalence.'
    diff['initialization_targets'] = {k: init_targets(v) for k, v in inspections.items()}
    diff['initialization_target_lists_equal'] = (init_targets(inspections['full']) ==
                                                 init_targets(inspections['candidate']))
    for suffix in ('disassembly', 'relocations', 'sections'):
        a = (output / ('full-' + suffix + '.log')).read_text().splitlines(keepends=True)
        b = (output / ('candidate-' + suffix + '.log')).read_text().splitlines(keepends=True)
        (output / (suffix + '.diff')).write_text(''.join(difflib.unified_diff(a, b, 'full', 'candidate')))
    after = source_snapshot(root)
    if before != after or inventory(toolchain) != toolchain_before:
        raise RuntimeError('Source/toolchain changed during experiment; outputs are not accepted')
    if {str(p): pin(p) for p in sorted(dependencies)} != dependency_hashes:
        raise RuntimeError('Dependencies changed during experiment')
    if {obj: pin(build / obj) for obj in objects} != json.loads((output / 'objects.json').read_text()):
        raise RuntimeError('Objects changed during relink')
    write_json(output / 'elf-inspection.json', inspections)
    write_json(output / 'comparison.json', diff)
    receipt = dict(schema=1, kind='sdk-candidate-experiment-not-production-manifest',
                   completed_utc=datetime.now(timezone.utc).isoformat(), project=str(root),
                   source_commit=head, source_snapshot='source/', toolchain=str(toolchain),
                   pyelftools_version=elftools.__version__,
                   tools=tools, full=str(full), candidate=str(candidate),
                   full_sha256=pin(full), candidate_sha256=pin(candidate),
                   excluded=excluded, source_and_toolchain_unchanged=True,
                   objects_unchanged=True, host_test_executed=False, device_operations=False,
                   abi_preserved=False if diff['removed_exports'] else None,
                   abi_failure='exported-symbol-set-shrunk' if diff['removed_exports'] else 'not-proven',
                   production_policy='retain-full-sdk', deletion_approved=False,
                   package_or_production_manifest_created=False)
    write_json(output / 'receipt.json', receipt)
    # The checksum list binds evidence and actual payload bytes, not release status.
    checksums = {p.relative_to(output).as_posix(): pin(p)
                 for p in sorted(output.rglob('*')) if p.is_file()}
    (output / 'SHA256SUMS').write_text(''.join(value + '  ' + name + '\n'
                                             for name, value in checksums.items()))
    print(json.dumps(dict(evidence=str(output), full_sha256=receipt['full_sha256'],
                          candidate_sha256=receipt['candidate_sha256'],
                          removed_exports=len(diff['removed_exports']),
                          retained_exports=len(diff['retained_exports']),
                          new_undefined=len(diff['new_undefined']),
                          production_policy=receipt['production_policy']), indent=2), flush=True)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=sdk.ROOT)
    parser.add_argument('--toolchain', type=Path, default=Path(sdk.DEFAULT_TOOLCHAIN))
    parser.add_argument('--output-parent', type=Path, required=True)
    args = parser.parse_args()
    audit(args.root, args.toolchain, args.output_parent)


if __name__ == '__main__':
    try:
        main()
    except (ValueError, RuntimeError, OSError) as error:
        print(str(error), file=sys.stderr)
        sys.exit(1)
