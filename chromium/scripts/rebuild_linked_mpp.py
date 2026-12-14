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
"""Rebuild three private MPP DSOs from a verified supplement, never install on a device."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tarfile

# Only a virtual path. MPP uses __FILE__, and CMake reserves space for
# the temporary SDK RPATH. Never mount or write the original build tree.
HISTORICAL_BUILD = Path('/srv/Pb-build/Pb/builds/refine-1212/pen/build/direct-mpp-ffe5c7745deb3493')
SYSROOT = '/srv/Pb-build/glibc231/sysroot'
GCC = '/srv/Pb-build/sdk/toolchains/aarch64--glibc--stable-2018.11-1'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def mpp_recipe(record):
    prefix = 'build-controls/chromium/dependency-patches/mpp/'
    drm = prefix+'0001-use-selected-drm-primary.patch'
    correction = prefix+'0002-restore-lgpl.patch'
    files = record['files']
    if drm not in files:
        raise ValueError('Missing MPP DRM patch')
    if 'mpp_build_path' not in record and correction not in files and prefix+'reviewed.json' not in files:
        return HISTORICAL_BUILD, [drm]
    build = Path(record['mpp_build_path'])
    if (not build.is_relative_to('/srv/Pb-build') or '..' in build.parts or
            not re.fullmatch(r'direct-mpp-[0-9a-f]{16}', build.name) or
            not {correction, prefix+'reviewed.json', 'build-controls/chromium/mpp_license.py'} <= files.keys()):
        raise ValueError('Incomplete or invalid reviewed MPP recipe')
    return build, [drm, correction]


def rebuild(args):
    linked = args.linked.resolve(strict=True)
    record = json.loads((linked/'manifest.json').read_bytes())
    build_root, patches = mpp_recipe(record)
    for path, pin in record['files'].items():
        target = linked/path
        if not target.is_relative_to(linked) or target.resolve() != target or digest(target) != pin:
            raise ValueError('Input mismatch: '+path)
    out = args.output.absolute()
    if out.is_relative_to(linked) or out.resolve() != out:
        raise ValueError('Supply a new output directory outside the inputs')
    out.mkdir(mode=0o700)
    src = out/'mpp-source'
    controls = Path('/review/chromium')
    sdk, adapters = build_root/'sdk', build_root/'adapters'
    isolate = ['bwrap', '--die-with-parent', '--unshare-all', '--ro-bind', '/usr', '/usr',
               '--symlink', 'usr/lib', '/lib', '--symlink', 'usr/lib64', '/lib64',
               '--symlink', 'usr/bin', '/bin', '--dev', '/dev', '--proc', '/proc', '--tmpfs', '/tmp',
               '--ro-bind', args.sysroot.resolve(strict=True), SYSROOT,
               '--ro-bind', args.gcc.resolve(strict=True), GCC,
               '--ro-bind', linked/'build-controls', '/review',
               '--bind', out, build_root, '--chdir', build_root]
    env = dict(PATH='/usr/bin:/bin', LC_ALL='C', HOME='/tmp', TMPDIR='/tmp',
               CHROMIUM_MEDIA_SYSROOT=SYSROOT, CHROMIUM_MEDIA_GCC=GCC,
               GIT_CEILING_DIRECTORIES=str(out))
    with tarfile.open(linked/'mpp-original.tar.gz') as archive:
        archive.extractall(src, filter='data')
    for patch in [*(linked/name for name in patches), *args.patch]:
        subprocess.run(['git', 'apply', patch.resolve(strict=True)], cwd=src, env=env, check=True)
    for folder, source, prefix, options in (
            ('mpp', build_root/src.name, sdk, ['-DRKPLATFORM=ON', '-DHAVE_DRM=ON', '-DBUILD_TEST=OFF']),
            ('adapter', controls/'media', adapters, ['-DMPP_PREFIX='+str(sdk)]),
            ('encoder', controls/'encoder', adapters, ['-DMPP_PREFIX='+str(sdk)])):
        build = build_root/folder
        common = ['-G', 'Ninja', '-DCMAKE_TOOLCHAIN_FILE='+str(controls/'media-toolchain.cmake'),
                  '-DCMAKE_BUILD_TYPE=MinSizeRel', '-DCMAKE_EXPORT_COMPILE_COMMANDS=ON',
                  '-DCMAKE_INSTALL_PREFIX='+str(prefix)]
        if folder != 'encoder':
            common.append('-DCMAKE_INSTALL_LIBDIR=lib')
        for cmd in (['cmake', '-S', source, '-B', build, *common, *options],
                    ['cmake', '--build', build, '-j', '6'], ['cmake', '--install', build]):
            if folder == 'mpp' and cmd[1] == '--build' and len(patches) == 2 and not args.patch:
                check = ("import sys; sys.path.insert(0, '/review/chromium'); "
                         "from pathlib import Path; from mpp_license import verify_mpp; "
                         "verify_mpp(Path('mpp-source'), Path('mpp/compile_commands.json'))")
                subprocess.run([*isolate, 'python3', '-B', '-c', check], cwd=out, env=env, check=True)
            subprocess.run([*isolate, *cmd], cwd=out, env=env, check=True)
    pins = {}
    for name, info in record['libraries'].items():
        if info['source'] != 'mpp':
            continue
        origin = out/('sdk' if name == 'lib/librockchip_mpp.so.1' else 'adapters')
        target = out/name
        target.parent.mkdir(exist_ok=True)
        subprocess.run([args.llvm_strip, '--strip-all', '-o', target, origin/name], env=env, check=True)
        pins[name] = digest(target)
    if set(pins) != {'lib/librockchip_mpp.so.1', 'lib/libpen_mpp.so.1', 'lib/libpen_mpp_encoder.so.2'}:
        raise ValueError('Unexpected MPP inventory')
    result = dict(amr_sha256=record['amr_sha256'], output=pins,
                  matches={k: record['libraries'][k]['sha256'] == v for k, v in pins.items()},
                  patches=[digest(p) for p in args.patch], installed_on_device=False)
    (out/'comparison.json').write_text(json.dumps(result, indent=2)+'\n')
    if not args.patch and not all(result['matches'].values()):
        raise ValueError('MPP build differs; see comparison.json')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ('linked', 'sysroot', 'gcc', 'llvm-strip', 'output'):
        cli.add_argument('--'+name, type=Path, required=True)
    cli.add_argument('--patch', action='append', default=[], type=Path,
                     help='Optional trusted local MPP source change after Pb patch')
    rebuild(cli.parse_args())
