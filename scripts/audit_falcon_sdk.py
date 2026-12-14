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
"""Measure the current JSAPI build; never infer permission or edit SDK inputs."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
SDK = 'jsapi/iot-miniapp-sdk/'
LOCK = 'licenses/falcon-sdk/source-lock.json'
DEFAULT_TOOLCHAIN = '/srv/Pb-build/sdk/toolchains/aarch64--glibc--stable-2018.11-1'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def locked_sdk(root):
    lock = json.loads((root / LOCK).read_text())
    actual = {p.relative_to(root / SDK).as_posix(): p
              for p in (root / SDK).rglob('*') if p.is_file()}
    expected = lock['files']
    if actual.keys() != expected.keys():
        raise ValueError('SDK inventory differs from source lock')
    for name, path in actual.items():
        if path.is_symlink() or digest(path) != expected[name]['sha256']:
            raise ValueError('SDK bytes differ from source lock: ' + name)
    return lock


def snapshot(root):
    paths = {root / LOCK, root / 'scripts/build_jsapi_remote.sh',
             root / 'scripts/build-env.sh', root / 'chromium/platform/pen-evdev.h',
             root / 'chromium/platform/pen-touch-calibration.h'}
    for directory in ('jsapi', 'chromium/shared'):
        paths.update(p for p in (root / directory).rglob('*') if p.is_file())
    return {p.relative_to(root).as_posix(): digest(p) for p in sorted(paths)}


def run(argv, cwd=None):
    result = subprocess.run([str(a) for a in argv], cwd=cwd, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if result.returncode:
        raise RuntimeError('Command failed: ' + shlex.join(map(str, argv)) + '\n'
                           + result.stdout[-6000:] + result.stderr[-6000:])
    return result.stdout


def dep_paths(text):
    """Parse GCC's single-rule Make depfile, including escaped path characters."""
    text = text.replace('\\\r\n', '').replace('\\\n', '')
    if ':' not in text:
        raise ValueError('Dependency rule has no target separator')
    return shlex.split(text.split(':', 1)[1], comments=False, posix=True)


def symbols(text):
    result = []
    for line in text.splitlines():
        fields = line.split()
        if not fields or not fields[0].rstrip(':').isdigit():
            continue
        if len(fields) < 8:
            continue
        _, _, _, kind, binding, visibility, index, name = fields[:8]
        if binding in ('GLOBAL', 'WEAK', 'UNIQUE'):
            result.append({'name': name, 'kind': kind, 'binding': binding,
                           'visibility': visibility, 'undefined': index == 'UND'})
    return result


def dependency_graph(units):
    providers = {}
    for name, unit in units.items():
        for symbol in unit['defined']:
            providers.setdefault(symbol, set()).add(name)
    edges = {}
    for name, unit in units.items():
        edges[name] = {symbol: sorted(providers[symbol] - {name})
                       for symbol in unit['undefined']
                       if providers.get(symbol, set()) - {name}}
    # Whole-object, all-provider closure deliberately overestimates weak/COMDAT use.
    reached = {name for name in units if not name.startswith(SDK)}
    while True:
        added = {provider for name in reached for owners in edges[name].values()
                 for provider in owners} - reached
        if not added:
            break
        reached.update(added)
    return edges, reached


def unit_decision(name, unit, reached):
    blockers = []
    if name in reached:
        blockers.append('object-symbol-reachable-from-browser')
    if unit['dynamic_exports']:
        blockers.append('defines-dynamic-exports-external-use-unreviewed')
    if unit['initializers']:
        blockers.append('has-initialization-sections-side-effects-unreviewed')
    # Absence from a static closure cannot establish a host ABI or runtime contract.
    return {'status': 'retain-not-proven-removable', 'blockers': blockers,
            'safe_to_exclude': False}


def relative(path, base, root):
    path = Path(path)
    resolved = (base / path).resolve() if not path.is_absolute() else path.resolve()
    try:
        return resolved.relative_to(root).as_posix()
    except ValueError:
        return None


def audit(root, toolchain):
    root, toolchain = root.resolve(), toolchain.resolve()
    lock = locked_sdk(root)
    before = snapshot(root)
    prefix = toolchain / 'bin/aarch64-buildroot-linux-gnu-'
    cc, cxx, readelf = (Path(str(prefix) + suffix) for suffix in ('gcc', 'g++', 'readelf'))
    versions = {tool.name: run([tool, '--version']).splitlines()[0]
                for tool in (cc, cxx, readelf)}
    machine = run([cxx, '-dumpmachine']).strip()
    if not machine.startswith('aarch64'):
        raise ValueError('This audit profile requires the AArch64 toolchain')
    with tempfile.TemporaryDirectory(prefix='falcon-sdk-audit-') as temporary:
        build = Path(temporary)
        configure = ['cmake', '-G', 'Unix Makefiles', '-S', root / 'jsapi', '-B', build,
                     '-DCMAKE_BUILD_TYPE=Release', '-DCMAKE_SYSTEM_NAME=Linux',
                     '-DCMAKE_SYSTEM_PROCESSOR=aarch64', '-DCMAKE_C_COMPILER=' + str(cc),
                     '-DCMAKE_CXX_COMPILER=' + str(cxx), '-DCMAKE_EXPORT_COMPILE_COMMANDS=ON']
        run(configure)
        run(['cmake', '--build', build, '--target', 'jsapi_browser', '-j6'])
        commands = json.loads((build / 'compile_commands.json').read_text())
        units, objects, normalized_commands = {}, set(), []
        for entry in commands:
            args = entry.get('arguments') or shlex.split(entry['command'])
            output = args[args.index('-o') + 1]
            if not output.startswith('CMakeFiles/jsapi_browser.dir/'):
                continue
            directory = Path(entry['directory'])
            name = relative(entry['file'], directory, root)
            if name is None or name in units:
                raise ValueError('Unexpected/duplicate JSAPI translation unit')
            obj = directory / output
            objects.add(obj.resolve())
            deps = dep_paths(Path(str(obj) + '.d').read_text())
            local_deps = {n for dep in deps
                          if (n := relative(dep.replace('$$', '$'), directory, root))}
            if local_deps - before.keys():
                raise ValueError('Unsnapshotted local build dependencies: '
                                 + ', '.join(sorted(local_deps - before.keys())))
            sdk_deps = sorted({n[len(SDK):] for dep in deps
                               if (n := relative(dep.replace('$$', '$'), directory, root))
                               and n.startswith(SDK)})
            table = symbols(run([readelf, '--wide', '--symbols', obj]))
            sections = run([readelf, '--wide', '--sections', obj])
            units[name] = {
                'sdk_dependencies': sdk_deps,
                'defined': sorted({s['name'] for s in table if not s['undefined']}),
                'undefined': sorted({s['name'] for s in table if s['undefined']}),
                'weak_undefined': sorted({s['name'] for s in table
                                          if s['undefined'] and s['binding'] == 'WEAK'}),
                'initializers': sorted(set(re.findall(r'\.(?:init_array|ctors)(?:\.[\w.]+)?', sections))),
            }
            normalized_commands.append({
                'source': name,
                'arguments': [a.replace(str(root), '<ROOT>').replace(str(build), '<BUILD>')
                             .replace(str(toolchain), '<TOOLCHAIN>') for a in args],
            })
        if not units:
            raise ValueError('No JSAPI compile commands found')
        compiled_sdk = {n[len(SDK):] for n in units if n.startswith(SDK)}
        expected_sdk = {n for n in lock['files'] if n.startswith('src/') and n.endswith('.cpp')}
        if compiled_sdk != expected_sdk:
            raise ValueError('CMake SDK inputs changed; review this audit profile')
        link = shlex.split((build / 'CMakeFiles/jsapi_browser.dir/link.txt').read_text())
        linked_objects = {(build / token).resolve() for token in link if token.endswith('.o')}
        if linked_objects != objects:
            raise ValueError('Compiled objects and actual linker inputs differ')
        binary = build / 'libjsapi_browser.so'
        dynamic = symbols(run([readelf, '--wide', '--dyn-syms', binary]))
        exports = {s['name'] for s in dynamic if not s['undefined']
                   and s['visibility'] in ('DEFAULT', 'PROTECTED')}
        edges, reached = dependency_graph(units)
        for name, unit in units.items():
            unit['dynamic_exports'] = sorted(set(unit['defined']) & exports)
            unit['provider_edges'] = edges[name]
            if name.startswith(SDK):
                unit['decision'] = unit_decision(name, unit, reached)
        browser_deps = sorted({dep for name, u in units.items() if not name.startswith(SDK)
                               for dep in u['sdk_dependencies'] if dep.startswith('include/')})
        all_deps = sorted({dep for u in units.values() for dep in u['sdk_dependencies']
                           if dep.startswith('include/')})
        direct = {name: {symbol: owners for symbol, owners in edge.items()
                         if any(owner.startswith(SDK) for owner in owners)}
                  for name, edge in edges.items() if not name.startswith(SDK)}
        host_symbols = {s['name'] for s in dynamic if s['undefined']}
        interface_symbols = sorted({s for edge in direct.values() for s in edge} | host_symbols)
        demangled = run([Path(str(prefix) + 'c++filt'), '--', *interface_symbols]).splitlines()
        if len(demangled) != len(interface_symbols):
            raise ValueError('Cannot demangle interface symbol list')
        observed_sdk = sorted({dep for u in units.values() for dep in u['sdk_dependencies']})
        result = {
            'schema': 1,
            'scope': 'Current AArch64 Release compiler/object evidence; not execution, ABI acceptance or permission.',
            'source_lock_sha256': before[LOCK],
            'sdk_archive': lock['archive'],
            'source_inputs': before,
            'toolchain': {'machine': machine, 'versions': versions,
                          'executables_sha256': {p.name: digest(p) for p in (cc, cxx, readelf)}},
            'configure_arguments': [str(a).replace(str(root), '<ROOT>')
                                    .replace(str(build), '<BUILD>')
                                    .replace(str(toolchain), '<TOOLCHAIN>') for a in configure],
            'compile_commands': sorted(normalized_commands, key=lambda c: c['source']),
            'link_arguments': [a.replace(str(root), '<ROOT>').replace(str(build), '<BUILD>')
                               .replace(str(toolchain), '<TOOLCHAIN>') for a in link],
            'browser_sdk_headers': browser_deps,
            'all_sdk_headers': all_deps,
            'sdk_headers_not_observed': sorted(set(n for n in lock['files'] if n.startswith('include/'))
                                               - set(all_deps)),
            'browser_to_sdk_symbols': direct,
            'interface_symbol_names': dict(zip(interface_symbols, demangled)),
            'sdk_object_reachable': sorted(n[len(SDK):] for n in reached if n.startswith(SDK)),
            'sdk_sources_not_compiled': sorted(expected_sdk - compiled_sdk),
            'linked_dynamic_undefined': sorted(host_symbols),
            'link_allows_unresolved': any('unresolved-symbols=ignore-all' in a for a in link),
            'depfile_build_inputs': {
                'scope': 'Exact observed SDK depfile union for this build, not a minimum ABI or permission to delete files.',
                'source_lock_sha256': before[LOCK],
                'files': {name: lock['files'][name] for name in observed_sdk},
                'sdk_sources_not_compiled': sorted(expected_sdk - compiled_sdk),
                'sdk_headers_not_observed': sorted(set(n for n in lock['files'] if n.startswith('include/'))
                                                   - set(all_deps)),
            },
            'units': dict(sorted(units.items())),
            'safe_build_exclusions': [],
            'unproven': [
                'Static closure is whole-object and conservative, not function-level liveness.',
                'Header inclusion does not prove declarations or inline bodies are used.',
                'Missing depfile headers are not safe source-deletion candidates.',
                'Weak/COMDAT providers can be coalesced; every possible provider is retained.',
                'Firmware resolution, dlsym/interposition and exported SDK ABI are not validated.',
                'Constructor side effects and runtime paths are not exercised.',
                'Toolchain wrapper hashes/version are recorded, not a complete hermetic sysroot lock.',
                'SDK source lock verifies local bytes, not publisher identity or license rights.',
            ],
        }
    if snapshot(root) != before:
        raise ValueError('Build inputs changed during audit; discard evidence and retry')
    locked_sdk(root)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--toolchain', type=Path, default=Path(os.environ.get(
        'JSAPI_TOOLCHAIN_ROOT', os.environ.get('BR_TOOLCHAIN', DEFAULT_TOOLCHAIN))))
    parser.add_argument('--depfile-inputs', action='store_true',
                        help='emit only the measured SDK input manifest (still performs isolated build)')
    args = parser.parse_args()
    report = audit(args.root, args.toolchain)
    print(json.dumps(report['depfile_build_inputs'] if args.depfile_inputs else report,
                     indent=2, ensure_ascii=True, sort_keys=True))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, RuntimeError, OSError) as error:
        print('Falcon SDK audit failed: ' + str(error), file=sys.stderr)
        sys.exit(1)
