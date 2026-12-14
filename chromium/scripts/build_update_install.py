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
"""Isolated installer build/test; never stages a runtime or calls miniapp_cli."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT / 'chromium'))
from sdk_config import SDKConfig


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host-test', action='store_true')
    parser.add_argument('--sanitize', action='store_true')
    parser.add_argument('--build-root', type=Path, default=Path('/tmp/pen-update-build'))
    parser.add_argument('--jsoncpp-source', type=Path)
    args = parser.parse_args()
    if args.sanitize and not args.host_test:
        parser.error('--sanitize requires --host-test')
    config = SDKConfig()
    upstream = args.jsoncpp_source or config.source / 'third_party/jsoncpp/source'
    json_sources = [upstream / 'src/lib_json' / name for name in
                    ('json_reader.cpp', 'json_value.cpp', 'json_writer.cpp')]
    sources = [PROJECT / 'chromium/runtime/pen-update-install.cc', *json_sources]
    if args.host_test:
        sources.append(PROJECT / 'chromium/tests/update_install_test.cc')
        compiler = shutil.which('g++')
        if compiler is None:
            raise FileNotFoundError('g++')
        flags = subprocess.check_output(['pkg-config', '--cflags', 'glib-2.0'], text=True).split()
        libdir = Path(subprocess.check_output(['pkg-config', '--variable=libdir', 'glib-2.0'], text=True).strip())
        flags += ['-DPEN_UPDATE_INSTALL_NO_MAIN']
        target = {}
    else:
        compiler = config.compiler(cxx=True)
        libdir = config.sysroot / 'usr/lib/aarch64-linux-gnu'
        flags = ['--driver-mode=g++', '--target=aarch64-buildroot-linux-gnu',
                 '--gcc-toolchain=' + str(config.gcc), '--sysroot=' + str(config.sysroot),
                 '-mcpu=cortex-a53', '-fuse-ld=lld-18',
                 '-I' + str(config.sysroot / 'usr/include/glib-2.0'),
                 '-I' + str(libdir / 'glib-2.0/include')]
        target = config.record(cxx=True)
    archives = [libdir / 'libglib-2.0.a', libdir / 'libpcre2-8.a']
    extra_notices = []
    if args.host_test and (libdir / 'libsysprof-capture-4.a').exists():
        archives.append(libdir / 'libsysprof-capture-4.a')
        extra_notices.append(Path('/usr/share/doc/libsysprof-capture-4-dev/copyright'))
    if not args.host_test:
        # Debian's GLib archive uses outlined ARM atomics absent in the 2018
        # C++ toolchain. Use Debian's established implementations, not shims.
        archives.append(config.sysroot / 'usr/lib/gcc/aarch64-linux-gnu/12/libgcc.a')
        extra_notices.append(config.sysroot / 'usr/share/doc/gcc-12-base/copyright')
    # PIC objects can also be linked into the parent's JSAPI shared library.
    flags += ['-std=c++17', '-Os', '-g', '-fPIC', '-fstack-protector-strong',
              '-D_FORTIFY_SOURCE=2', '-I' + str(upstream / 'include')]
    if args.sanitize:
        # Match the repository's non-PIE host sanitizer policy: PIE ASan startup
        # is unstable on this host. Production remains PIE.
        flags += ['-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                  '-fno-omit-frame-pointer', '-fno-pie', '-O1']
    args.build_root.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix='installer-', dir=args.build_root.resolve()))
    inputs = [*sources, PROJECT / 'chromium/shared/pen-update-job.h',
              PROJECT / 'chromium/runtime/pen-update-install.h', Path(__file__),
              PROJECT / 'chromium/runtime/pen-update-native-adapter.h',
              PROJECT / 'chromium/runtime/pen-update-install-cohort.h',
              PROJECT / 'chromium/sdk_config.py',
              *upstream.glob('include/json/*.h'), *upstream.glob('src/lib_json/*.h'),
              upstream / 'LICENSE', *archives]
    # Preserve exact dependency notices; static LGPL objects remain relinkable.
    glib_notice = (Path('/usr/share/doc/libglib2.0-0/copyright') if args.host_test else
                   config.sysroot / 'usr/share/doc/libglib2.0-0/copyright')
    if not glib_notice.exists() and args.host_test:
        glib_notice = Path('/usr/share/doc/libglib2.0-0t64/copyright')
    pcre_notice = (Path('/usr/share/doc/libpcre2-8-0/copyright') if args.host_test else
                   config.sysroot / 'usr/share/doc/libpcre2-8-0/copyright')
    inputs += [glib_notice, pcre_notice, *extra_notices]
    inputs.append(libdir / 'glib-2.0/include/glibconfig.h')
    for library in ('libstdc++.a', 'libgcc.a'):
        inputs.append(Path(subprocess.check_output(
            [compiler, *flags, '-print-file-name=' + library], text=True).strip()))
    inputs += list((config.sysroot / 'usr/include/glib-2.0').rglob('*.h')) if not args.host_test else []
    before = {str(p): sha(p) for p in inputs}
    report = dict(kind='pen-update-install-build-v1', outcome='building', sources=before,
                  compiler=dict(path=compiler, sha256=sha(compiler), version=subprocess.check_output(
                      [compiler, '--version'], text=True).strip()), sdk=target, commands=[],
                  self_update_admitted=False, hardware_tested=False,
                  release_qualified=False, static_glib_corresponding_source_required=True)
    print(out, flush=True)
    binary = out / ('update-install-test' if args.host_test else 'pen-update-install')
    extra_outputs = []
    try:
        objects = []
        with (out / 'build.log').open('w') as log:
            for source in sources:
                obj = out / (source.stem + '.o')
                command = [compiler, *(f for f in flags if not f.startswith('-fuse-ld=')), '-Wall', '-Wextra']
                if source in (sources[0], sources[-1]) and source not in json_sources:
                    command += ['-Werror']
                command += ['-c', str(source), '-o', str(obj)]
                report['commands'].append(command)
                subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True)
                objects.append(obj)
            command = [compiler, *flags, '-pie', '-static-libstdc++', '-static-libgcc',
                       '-Wl,-z,relro,-z,now', *map(str, objects), *map(str, archives),
                       '-pthread', '-ldl', '-lm', '-o', str(binary)]
            if args.sanitize:
                # ASan's dynamic interposition needs the dynamic host C++ runtime.
                command.remove('-static-libstdc++')
                command.remove('-static-libgcc')
                command.remove('-pie')
                command.append('-no-pie')
            report['commands'].append(command)
            subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True)
            # Emit either a genuine production host entrypoint for smoke tests,
            # or a no-main API archive for the parent's native IO worker.
            secondary = out / ('pen-update-install-main.o' if args.host_test else 'pen-update-install-api.o')
            secondary_flags = [f for f in flags if not f.startswith('-fuse-ld=') and
                               f != '-DPEN_UPDATE_INSTALL_NO_MAIN']
            if not args.host_test:
                secondary_flags.append('-DPEN_UPDATE_INSTALL_NO_MAIN')
            compile_secondary = [compiler, *secondary_flags, '-Wall', '-Wextra', '-Werror',
                                 '-c', str(sources[0]), '-o', str(secondary)]
            report['commands'].append(compile_secondary)
            subprocess.run(compile_secondary, stdout=log, stderr=subprocess.STDOUT, check=True)
            extra_outputs.append(secondary)
            if args.host_test:
                production = out / 'pen-update-install'
                link_secondary = [str(secondary) if arg == str(objects[0]) else arg
                                  for arg in command if arg != str(objects[-1])]
                link_secondary[link_secondary.index(str(binary))] = str(production)
                report['commands'].append(link_secondary)
                subprocess.run(link_secondary, stdout=log, stderr=subprocess.STDOUT, check=True)
                extra_outputs.append(production)
            else:
                api = out / 'libpen-update-install.a'
                ar = config.gcc / 'bin/aarch64-buildroot-linux-gnu-ar'
                report['archiver'] = dict(path=str(ar), sha256=sha(ar))
                archive_command = [str(ar), 'rcs', str(api), str(secondary), *map(str, objects[1:])]
                report['commands'].append(archive_command)
                subprocess.run(archive_command, stdout=log, stderr=subprocess.STDOUT, check=True)
                extra_outputs.append(api)
                report['api_link_inputs'] = [str(api), *map(str, archives)]
                report['api_link_flags'] = ['-pthread', '-ldl', '-lm', '-Wl,--exclude-libs,ALL']
                strip = config.gcc / 'bin/aarch64-buildroot-linux-gnu-strip'
                report['stripper'] = dict(path=str(strip), sha256=sha(strip))
                strip_command = [str(strip), '--strip-unneeded', str(binary)]
                report['commands'].append(strip_command)
                subprocess.run(strip_command, stdout=log, stderr=subprocess.STDOUT, check=True)
        if args.host_test:
            subprocess.run([str(binary), str(production)], check=True, timeout=60)
        else:
            subprocess.run(['node', str(PROJECT / 'scripts/verify_elf_abi.mjs'),
                            str(binary), '--closure'], check=True)
            dynamic = subprocess.check_output(['readelf', '-Wd', str(binary)], text=True)
            for forbidden in ('libstdc++', 'libglib', 'libpcre', 'libMali', 'RPATH', 'RUNPATH'):
                if forbidden in dynamic:
                    raise ValueError('Non-neutral dependency: ' + forbidden)
        if any(sha(p) != digest for p, digest in before.items()):
            raise ValueError('Build inputs changed')
        if target and target != config.record(cxx=True):
            raise ValueError('Toolchain changed')
        notices = out / 'notices'
        notices.mkdir()
        for name, path in [('JsonCpp', upstream / 'LICENSE'), ('GLib', glib_notice), ('PCRE2', pcre_notice)]:
            shutil.copyfile(path, notices / (name + '.txt'))
        for index, path in enumerate(extra_notices):
            shutil.copyfile(path, notices / ('extra-' + str(index) + '.txt'))
        report.update(outcome='tested' if args.host_test else 'built',
                      outputs={p.name: sha(p) for p in [binary, *objects, *extra_outputs]},
                      sources_unchanged=True)
    finally:
        (out / 'build-manifest.json').write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    main()
