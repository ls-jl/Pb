#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
"""Rebuild three private MPP DSOs from a verified supplement, never install on a device."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tarfile

# Only a virtual path. MPP uses __FILE__, and CMake reserves space for
# the temporary SDK RPATH. Never mount or write the original build tree.
BUILD = Path('/srv/Pb-build/Pb/builds/refine-1212/pen/build/direct-mpp-ffe5c7745deb3493')
SYSROOT = '/srv/Pb-build/glibc231/sysroot'
GCC = '/srv/Pb-build/sdk/toolchains/aarch64--glibc--stable-2018.11-1'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def rebuild(args):
    linked = args.linked.resolve(strict=True)
    record = json.loads((linked/'manifest.json').read_bytes())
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
    sdk, adapters = BUILD/'sdk', BUILD/'adapters'
    isolate = ['bwrap', '--die-with-parent', '--unshare-all', '--ro-bind', '/usr', '/usr',
               '--symlink', 'usr/lib', '/lib', '--symlink', 'usr/lib64', '/lib64',
               '--symlink', 'usr/bin', '/bin', '--dev', '/dev', '--proc', '/proc', '--tmpfs', '/tmp',
               '--ro-bind', args.sysroot.resolve(strict=True), SYSROOT,
               '--ro-bind', args.gcc.resolve(strict=True), GCC,
               '--ro-bind', linked/'build-controls', '/review',
               '--bind', out, BUILD, '--chdir', BUILD]
    env = dict(PATH='/usr/bin:/bin', LC_ALL='C', HOME='/tmp', TMPDIR='/tmp',
               CHROMIUM_MEDIA_SYSROOT=SYSROOT, CHROMIUM_MEDIA_GCC=GCC,
               GIT_CEILING_DIRECTORIES=str(out))
    with tarfile.open(linked/'mpp-original.tar.gz') as archive:
        archive.extractall(src, filter='data')
    for patch in [linked/'build-controls/chromium/dependency-patches/mpp/0001-use-selected-drm-primary.patch', *args.patch]:
        subprocess.run(['git', 'apply', patch.resolve(strict=True)], cwd=src, env=env, check=True)
    for folder, source, prefix, options in (
            ('mpp', BUILD/src.name, sdk, ['-DRKPLATFORM=ON', '-DHAVE_DRM=ON', '-DBUILD_TEST=OFF']),
            ('adapter', controls/'media', adapters, ['-DMPP_PREFIX='+str(sdk)]),
            ('encoder', controls/'encoder', adapters, ['-DMPP_PREFIX='+str(sdk)])):
        build = BUILD/folder
        common = ['-G', 'Ninja', '-DCMAKE_TOOLCHAIN_FILE='+str(controls/'media-toolchain.cmake'),
                  '-DCMAKE_BUILD_TYPE=MinSizeRel', '-DCMAKE_EXPORT_COMPILE_COMMANDS=ON',
                  '-DCMAKE_INSTALL_PREFIX='+str(prefix)]
        if folder != 'encoder':
            common.append('-DCMAKE_INSTALL_LIBDIR=lib')
        for cmd in (['cmake', '-S', source, '-B', build, *common, *options],
                    ['cmake', '--build', build, '-j', '6'], ['cmake', '--install', build]):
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
