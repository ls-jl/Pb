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
"""Build the locked RGA Linux source, never replace WPE or browser runtimes."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / 'chromium'))
from rga_source import SPEC, LOCK, archive_source, candidate_fingerprint, digest, require, verify_candidate, verify_source
from sdk_config import SDKConfig


def dependency_inputs(commands, compiler, env=None):
    inputs = {}
    for row in commands:
        command = row.get('arguments') or shlex.split(row['command'])
        require(isinstance(command, list) and command and all(isinstance(v, str) for v in command),
                'Invalid RGA compiler arguments')
        require(Path(command[0]).resolve(strict=True) == compiler, 'Unexpected RGA compiler')
        source = Path(row['file'])
        if not source.is_absolute():
            source = Path(row['directory']) / source
        require(source.is_file() and command.count('-c') == 1, 'Invalid RGA translation unit')
        args = []; skip = False
        for argument in command:
            if skip:
                skip = False
            elif argument in ('-o', '-MF', '-MT', '-MQ'):
                skip = True
            elif argument not in ('-c', '-MD', '-MMD', '-MP'):
                args.append(argument)
        require(not skip and not any(arg.startswith('@') for arg in args), 'Unbound RGA compiler arguments')
        output = subprocess.check_output([*args, '-M', '-MT', 'rga-inputs'],
            cwd=row['directory'], env=env, text=True, timeout=30)
        require(output.startswith('rga-inputs:'), 'Unexpected RGA compiler dependency output')
        for name in shlex.split(output[len('rga-inputs:'):].replace('\\\n', ' ')):
            path = Path(name)
            if not path.is_absolute():
                path = Path(row['directory']) / path
            path = path.resolve(strict=True)
            inputs[str(path)] = digest(path)
        require(str(source.resolve()) in inputs, 'RGA compiler omitted its translation unit')
    return inputs


def link_candidates(cpp, env):
    names = ('libstdc++.so', 'libm.so', 'libm.so.6', 'libgcc_s.so', 'libgcc_s.so.1',
             'libgcc.a', 'libgcc_eh.a', 'libc.so', 'libc.so.6', 'libpthread.a',
             'crtbeginS.o', 'crtendS.o', 'crti.o', 'crtn.o')
    result = {}
    for name in names:
        value = subprocess.check_output([*cpp, '--print-file-name=' + name], env=env,
                                        text=True, timeout=10).strip()
        path = Path(value)
        require(path.is_absolute() and path.is_file(), 'Unresolved RGA target link candidate: ' + name)
        result[name] = str(path.resolve(strict=True))
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', type=Path, required=True, help='Full SDK component or extracted locked source bundle')
    args = parser.parse_args()
    recipes = {str(path): digest(path) for path in (SPEC, LOCK, Path(__file__).resolve(),
                PROJECT / 'chromium/rga_source.py', PROJECT / 'scripts/verify_elf_abi.mjs')}
    source = args.source.resolve(strict=True)
    files = verify_source(source)
    spec = json.loads(SPEC.read_text())
    config = SDKConfig(media=True)
    root, sdk, gcc = config.root, config.sysroot, config.gcc
    jobs = int(os.environ.get('JOBS', '6'))
    require(1 <= jobs <= 6, 'RGA jobs must be between 1 and 6')
    require(shutil.disk_usage(root).free >= 20 * 1024**3, 'Preserve build-disk reserve')
    lock = (root / 'build.lock').open('a')
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    workspace = Path(tempfile.mkdtemp(prefix='rga-work-', dir=root / 'build'))
    snapshot, objects, install = workspace / 'source', workspace / 'objects', workspace / 'install'
    snapshot.mkdir()
    for name in files:
        target = snapshot / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, target)
    compiler = Path(shutil.which('clang++-18')).resolve(strict=True)
    linker = Path(shutil.which('ld.lld-18')).resolve(strict=True)
    meson = Path(shutil.which('meson')).resolve(strict=True)
    ninja = Path(shutil.which('ninja')).resolve(strict=True)
    cpp = [str(compiler), '--driver-mode=g++', '--target=aarch64-buildroot-linux-gnu', '--sysroot=' + str(sdk),
           '--gcc-toolchain=' + str(gcc), '-fuse-ld=lld-18']
    flags = ['-mcpu=cortex-a53', '-D_FILE_OFFSET_BITS=64', '-D_LARGEFILE64_SOURCE',
             '-ffile-prefix-map=' + str(workspace) + '=/usr/src/pen-rga']
    cross = workspace / 'cross.ini'
    cross.write_text('[binaries]\ncpp = ' + repr(cpp) + '\n'
        '[host_machine]\nsystem = \'linux\'\ncpu_family = \'aarch64\'\ncpu = \'cortex-a53\'\nendian = \'little\'\n'
        '[built-in options]\ncpp_args = ' + repr(flags) + '\n')
    env = dict(os.environ, SOURCE_DATE_EPOCH='0', PKG_CONFIG_LIBDIR=str(sdk / 'usr/lib/aarch64-linux-gnu/pkgconfig'),
               PKG_CONFIG_SYSROOT_DIR=str(sdk))
    for name in ('LD_PRELOAD', 'LD_LIBRARY_PATH', 'CPATH', 'CPLUS_INCLUDE_PATH', 'LIBRARY_PATH', 'PKG_CONFIG_PATH'):
        env.pop(name, None)
    log_path = workspace / 'build.log'
    with log_path.open('x') as log:
        def run(command):
            subprocess.run([str(p) for p in command], env=env, check=True,
                           stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT)
        run([meson, 'setup', objects, snapshot, '--cross-file', cross, '--prefix=/', '--libdir=lib',
             '-Doptimization=2', '-Ddebug=false', '-Db_ndebug=true', '-Dbackend_max_links=1', '-Dlibrga_demo=false'])
        options_file = objects / 'meson-info/intro-buildoptions.json'
        options = {row['name']: row['value'] for row in json.loads(options_file.read_text())}
        expected = dict(optimization='2', debug=False, b_ndebug='true', backend_max_links=1,
                        b_lto=False, b_pgo='off', librga_demo='false')
        require(all(options.get(k) == v for k, v in expected.items()), 'Actual Meson options differ from requested RGA profile')
        commands = json.loads((objects / 'compile_commands.json').read_text())
        require(len(commands) == 13 and all('/source/' in row['file'] for row in commands), 'Unexpected RGA translation-unit set')
        for row in commands:
            argv = row.get('arguments') or shlex.split(row['command'])
            require('-O2' in argv and '-O3' not in argv and '-DLINUX=1' in argv, 'Unqualified RGA compiler profile')
        compiler_inputs = dependency_inputs(commands, compiler, env)
        inputs = dict(compiler_inputs)
        inputs.update(recipes)
        libraries = link_candidates(cpp, env)
        for path in libraries.values():
            inputs[path] = digest(Path(path))
        for path in (compiler, linker, meson, ninja, cross, options_file):
            inputs[str(path)] = digest(path)
        run([ninja, '-C', objects, '-j' + str(jobs)])
        require(dependency_inputs(commands, compiler, env) == compiler_inputs, 'RGA compiler inputs changed during build')
        run([meson, 'install', '-C', objects, '--destdir', install, '--no-rebuild'])
        library = (install / 'lib/librga.so.2').resolve(strict=True)
        run(['node', PROJECT / 'scripts/verify_elf_abi.mjs', library])
    require(verify_source(source) == files and verify_source(snapshot) == files, 'RGA source changed during build')
    require(all(digest(Path(path)) == value for path, value in inputs.items()), 'RGA inputs changed during build')
    configuration = dict(cpp=cpp, cpp_args=flags, options=options)
    fingerprint = candidate_fingerprint(inputs, workspace, configuration, files)
    parent = root / 'build' / ('rga-source-' + fingerprint[:16])
    if parent.exists():
        existing = verify_candidate(parent / 'candidate')
        require(existing['input_fingerprint'] == fingerprint, 'Existing RGA fingerprint differs')
        require(digest(library) == existing['files']['lib/librga.so.2'], 'Same-input RGA rebuild is not byte-identical')
        # Preserve the accepted workspace/manifest; discard only this newly
        # created duplicate after keeping its independent build transcript.
        shutil.copyfile(log_path, root / 'logs' / (workspace.name + '-verified-rebuild.log'))
        shutil.rmtree(workspace)
        print('RGA_SOURCE_REBUILD_VERIFIED=' + str(parent / 'candidate'))
        return
    candidate = parent / '.candidate.staging'
    candidate.mkdir(parents=True)
    (candidate / 'lib').mkdir()
    shutil.copyfile(library, candidate / 'lib/librga.so.2')
    shutil.copytree(install / 'include/rga', candidate / 'include/rga')
    for name in spec['notices']:
        target = candidate / 'licenses/rga' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(snapshot / name, target)
    (candidate / 'share/sources').mkdir(parents=True)
    archive_source(snapshot, files, candidate / 'share/sources/librga-source.tar.gz')
    for path in candidate.rglob('*'):
        path.chmod(0o755 if path.is_dir() else 0o644)
    candidate.chmod(0o700)
    outputs = {p.relative_to(candidate).as_posix(): digest(p) for p in sorted(candidate.rglob('*')) if p.is_file()}
    manifest = dict(kind='rga_source_candidate_v1', source_spec_sha256=digest(SPEC), source_lock_sha256=digest(LOCK),
        source=spec, inputs=inputs, input_fingerprint=fingerprint, files=outputs,
        workspace=str(workspace), configuration=configuration,
        compile_commands_sha256=digest(objects / 'compile_commands.json'),
        build_log_sha256=digest(log_path), jobs=jobs, link_jobs=1,
        compiler_resolved_link_candidates=libraries,
        limits=['Linux source build and static ABI only, not RGA hardware or browser acceptance.',
                'No existing browser runtime, driver, kernel module or WPE file is replaced.',
                'Link dependency/source-delivery and whole-package release checks remain separate.'])
    (candidate / 'rga-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    (candidate / 'rga-manifest.json').chmod(0o644)
    candidate = candidate.rename(parent / 'candidate')
    verify_candidate(candidate)
    print('RGA_SOURCE_CANDIDATE=' + str(candidate))


if __name__ == '__main__':
    main()
