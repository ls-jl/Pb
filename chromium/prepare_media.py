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
"""Build and seal isolated target media libraries without using a shared stage."""

import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import tarfile
import tempfile

from build_paths import isolated_path, verify_loader_path, verify_provenance
from media_inputs import (KIND, PROJECT, RECEIPT, SOURCE_ARCHIVE, SOURCE_SHA256,
                          default_stage, digest, files_for, source_hashes, verify_stage)
from media_source import stage_mpp, verify_checkout
from mpp_license import verify_mpp
from sdk_config import SDKConfig


def run(*command, env, **kwargs):
    subprocess.run([str(part) for part in command], check=True, env=env, **kwargs)


def program(name):
    found = shutil.which(name)
    if not found:
        raise FileNotFoundError(f'Missing media build tool: {name}')
    isolated_path(found)
    return Path(found).absolute()


def inputs(config, archive, repositories, programs):
    value = dict(archive_sha256=digest(archive), sources=source_hashes(), legacy=bool(repositories),
                 revisions={name: verify_checkout(name, repo) for name, repo in repositories.items()},
                 repositories={name: str(repo) for name, repo in repositories.items()},
                 toolchain=config.record(), cxx_toolchain=config.record(cxx=True),
                 tools={name: dict(path=str(path), sha256=digest(path)) for name, path in programs.items()})
    if value['archive_sha256'] != SOURCE_SHA256:
        raise ValueError('Pinned V4L source archive hash mismatch')
    verify_provenance(value, 'media build inputs')
    return value


def validate_library(path, name, readelf, env):
    result = subprocess.check_output([readelf, '-Whd', path], text=True, env=env)
    if not re.search(r'Machine:\s+AArch64\b', result) or not re.search(r'Type:\s+DYN\b', result):
        raise ValueError(f'Not an ARM64 shared library: {name}')
    for tag, value in re.findall(r'\((RPATH|RUNPATH|NEEDED)\).*\[([^\]]*)\]', result):
        verify_loader_path(name, 'DT_' + tag, value)


def build(config, args):
    root = isolated_path(config.root)
    sdk, gcc = config.sysroot, config.gcc
    archive = isolated_path(root / 'sources' / SOURCE_ARCHIVE)
    programs = {name: program(name) for name in ('make', 'patch', 'readelf', 'llvm-strip-18', 'pkg-config')}
    compiler = {kind: config.compiler(cxx=kind == 'CXX') for kind in ('CC', 'CXX')}
    for path in compiler.values():
        isolated_path(path)
    ar = isolated_path(gcc / 'bin/aarch64-buildroot-linux-gnu-ar')
    repositories = {}
    if args.legacy_rkmpp:
        repositories = {'mpp': isolated_path(root / 'sources/mpp'), 'libv4l_rkmpp': isolated_path(
            os.environ.get('LIBV4L_RKMPP_SOURCE', config.work / 'research/chromium/libv4l-rkmpp'))}
        programs.update({name: program(name) for name in ('cmake', 'ninja', 'meson')})
    dest = default_stage(root, bool(repositories))
    if isolated_path(dest) != dest:
        raise ValueError('Media stage output must not be a symlink')
    if not (sdk / 'usr/include/stdlib.h').is_file() or not ar.is_file():
        raise ValueError('Missing standalone ARM64 SDK or Buildroot toolchain')
    env = dict(PATH=os.environ.get('PATH', os.defpath), LC_ALL='C',
               PKG_CONFIG_LIBDIR=f'{sdk}/usr/lib/aarch64-linux-gnu/pkgconfig:{sdk}/usr/share/pkgconfig',
               PKG_CONFIG_SYSROOT_DIR=str(sdk))
    verify_provenance(env, 'media build environment')
    # Do not let an inherited PATH entry point at a retired tree via a symlink.
    for entry in env['PATH'].split(os.pathsep):
        if entry:
            isolated_path(entry)

    with (root / 'build.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        fingerprint = inputs(config, archive, repositories, programs)
        if dest.exists():
            recorded = verify_stage(dest, legacy=bool(repositories))
            if recorded['inputs'] != fingerprint:
                raise ValueError(f'{dest} contains a different build; archive it before rebuilding')
            print(f'CHROMIUM_MEDIA_STAGE={dest}')
            return
        if shutil.disk_usage(root).free < 1024**3:
            raise ValueError('Need at least 1 GiB free for the isolated media build')
        dest.parent.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=dest.parent, prefix='.media-build-') as temp:
            work = Path(temp)
            destdir, sealed = work / 'install', work / 'sealed'
            prefix = destdir / 'usr'
            (work / 'home').mkdir()
            env['HOME'] = str(work / 'home')
            with tarfile.open(archive) as stream:
                stream.extractall(work, filter='data')
            source = work / 'v4l-utils-1.22.1'
            for patch in sorted((PROJECT / 'dependency-patches').glob('*.patch')):
                run(programs['patch'], '--batch', '--fuzz=0', '-p1', '-i', patch, env=env, cwd=source)
            v4l = work / 'v4l-build'
            v4l.mkdir()
            flags = ['--target=aarch64-buildroot-linux-gnu', f'--gcc-toolchain={gcc}', f'--sysroot={sdk}']
            v4l_env = dict(env, **{name: shlex.join([path, *flags]) for name, path in compiler.items()},
                AR=str(ar), CFLAGS='-Os -fPIC -mcpu=cortex-a53 -D_FILE_OFFSET_BITS=64 -D_LARGEFILE64_SOURCE',
                LDFLAGS='-fuse-ld=lld-18')
            # Libtool honors the target install directory at relink time even
            # with --disable-rpath. Keep the host scratch path in DESTDIR only.
            run(source / 'configure', '--host=aarch64-linux-gnu', '--prefix=/usr',
                '--libdir=/usr/lib', '--disable-rpath', '--disable-static', '--disable-v4l-utils',
                '--disable-libdvbv5', '--disable-qv4l2', '--disable-qvidcap', '--without-jpeg', env=v4l_env, cwd=v4l)
            run(programs['make'], '-j', args.jobs, '-C', 'lib', env=v4l_env, cwd=v4l)
            run(programs['make'], '-C', 'lib', 'install', f'DESTDIR={destdir}', env=v4l_env, cwd=v4l)
            if repositories:
                mpp = work / 'mpp-source'
                stage_mpp(repositories['mpp'], mpp)
                dep_env = dict(env, CHROMIUM_MEDIA_SYSROOT=str(sdk), CHROMIUM_MEDIA_GCC=str(gcc),
                               CHROMIUM_CLANG=compiler['CC'], CHROMIUM_CLANGXX=compiler['CXX'])
                cmake = programs['cmake']
                run(cmake, '-G', 'Ninja', '-S', mpp, '-B', work / 'mpp',
                    f'-DCMAKE_TOOLCHAIN_FILE={PROJECT}/media-toolchain.cmake', '-DCMAKE_BUILD_TYPE=MinSizeRel',
                    '-DCMAKE_INSTALL_PREFIX=/usr', '-DCMAKE_INSTALL_LIBDIR=lib', '-DCMAKE_SKIP_RPATH=ON', '-DRKPLATFORM=ON',
                    '-DHAVE_DRM=ON', '-DBUILD_TEST=OFF', '-DCMAKE_EXPORT_COMPILE_COMMANDS=ON', env=dep_env)
                verify_mpp(mpp, work/'mpp/compile_commands.json')
                run(cmake, '--build', work / 'mpp', '-j', args.jobs, env=dep_env)
                verify_mpp(mpp, work/'mpp/compile_commands.json')
                run(cmake, '--install', work / 'mpp', env=dict(dep_env, DESTDIR=str(destdir)))
                cross = work / 'media-cross.ini'
                cross.write_text(config.meson_cross())
                dep_env['PKG_CONFIG_LIBDIR'] = str(prefix / 'lib/pkgconfig')
                dep_env['PKG_CONFIG_SYSROOT_DIR'] = str(destdir)
                meson = programs['meson']
                run(meson, 'setup', work / 'plugin', repositories['libv4l_rkmpp'], '--cross-file', cross,
                    '--prefix=/usr', '--libdir=lib', '--buildtype=minsize', '-Dmax-dec-width=1920',
                    '-Dmax-dec-height=1080', env=dep_env)
                run(meson, 'compile', '-C', work / 'plugin', '-j', args.jobs, env=dep_env)
                run(meson, 'install', '-C', work / 'plugin', env=dict(dep_env, DESTDIR=str(destdir)))
            for name in files_for(bool(repositories)):
                binary = isolated_path(prefix / name)
                if not binary.is_relative_to(prefix):
                    raise ValueError(f'Media install member escaped the candidate: {name}')
                (sealed / name).parent.mkdir(parents=True, exist_ok=True)
                run(programs['llvm-strip-18'], '--strip-all', '-o', sealed / name, binary, env=env)
                validate_library(sealed / name, name, programs['readelf'], env)
            if inputs(config, archive, repositories, programs) != fingerprint:
                raise ValueError('Media inputs changed during compilation')
            receipt = dict(kind=KIND, inputs=fingerprint,
                files={name: digest(sealed / name) for name in files_for(bool(repositories))})
            (sealed / RECEIPT).write_text(json.dumps(receipt, indent=2) + '\n')
            verify_stage(sealed, legacy=bool(repositories))
            sealed.rename(dest)
        print(f'CHROMIUM_MEDIA_STAGE={dest}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--legacy-rkmpp', action='store_true',
                        help='Also build the private-only V4L plugin and its pinned MPP library')
    parser.add_argument('--jobs', type=int, default=int(os.environ.get('JOBS', '6')))
    args = parser.parse_args()
    if not 1 <= args.jobs <= 72:
        parser.error('jobs must be between 1 and 72')
    build(SDKConfig(media=True), args)
