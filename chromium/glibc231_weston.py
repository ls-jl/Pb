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
"""Build Weston 10 from pinned source and assemble its Bullseye library closure."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile

from elftools.elf.elffile import ELFFile

from build_paths import isolated_path
from media_inputs import digest
from sdk_config import SDKConfig


RECEIPT = 'weston-glibc231.json'
SOURCE_SHA256 = 'b1957a11a40ceee33c79f9a6f575283953c4d9d746d1c5e7a0ad2de8cd3415c8'
# These are firmware providers, not library payloads.
SYSTEM = frozenset(('libc.so.6', 'libdl.so.2', 'libm.so.6', 'libpthread.so.0', 'librt.so.1',
                    'libresolv.so.2', 'ld-linux-aarch64.so.1', 'libstdc++.so.6', 'libutil.so.1'))
ROOT_LIBRARIES = ('libEGL.so.1', 'libGLESv2.so.2', 'libgbm.so.1', 'libsqlite3.so.0',
                  'libz.so.1', 'libnssckbi.so', 'libsoftokn3.so', 'libfreebl3.so', 'libfreeblpriv3.so')
DISABLED = ('backend-drm-screencast-vaapi', 'backend-rdp', 'screenshare', 'backend-wayland',
            'backend-x11', 'xwayland', 'systemd', 'remoting', 'pipewire', 'shell-desktop',
            'shell-fullscreen', 'shell-ivi', 'shell-kiosk', 'color-management-lcms',
            'color-management-colord', 'launcher-logind', 'image-jpeg', 'image-webp',
            'demo-clients', 'wcap-decode', 'test-junit-xml', 'test-gl-renderer')


def libraries(path):
    with path.open('rb') as stream:
        elf = ELFFile(stream)
        if elf['e_machine'] != 'EM_AARCH64':
            raise ValueError(f'Not an AArch64 library: {path}')
        dynamic = elf.get_section_by_name('.dynamic')
        return {tag.needed for tag in dynamic.iter_tags('DT_NEEDED')} if dynamic else set()


def tree_hashes(directory):
    return {path.relative_to(directory).as_posix(): digest(path)
            for path in sorted(directory.rglob('*')) if path.is_file() and path.name != RECEIPT}


def verify(directory):
    directory = isolated_path(directory)
    receipt = json.loads((directory / RECEIPT).read_text())
    if (receipt['kind'] != 'weston-10-bullseye-v1' or receipt['source_sha256'] != SOURCE_SHA256 or
            receipt['recipe_sha256'] != digest(Path(__file__)) or
            receipt['files'] != tree_hashes(directory)):
        raise ValueError('Stale, incomplete or modified Bullseye Weston receipt')
    return receipt


def build(root, config, jobs):
    sdk = root / 'sysroot'
    archive = config.root / 'sources/weston_10.0.1.orig.tar.gz'
    if digest(archive) != SOURCE_SHA256 or not (sdk / '.chromium-glibc231-sdk').is_file():
        raise ValueError('Need the pinned Weston source archive and standalone Bullseye SDK')
    if (root / 'weston').exists():
        verify(root / 'weston')
        return
    host = config.sdk / 'host/packages/usr/bin/wayland-scanner'
    protocol_root = config.sdk / 'debian12-arm64/usr/share/wayland-protocols'
    pcdirs = [sdk / 'usr/lib/aarch64-linux-gnu/pkgconfig', sdk / 'usr/share/pkgconfig']
    cc = [config.compiler(), '--target=aarch64-linux-gnu', '--gcc-toolchain=' + str(sdk/'usr'),
          '--sysroot=' + str(sdk), '-fuse-ld=lld-18']
    for required in (host, protocol_root/'stable/xdg-shell/xdg-shell.xml'):
        if not required.is_file():
            raise ValueError(f'Missing Weston protocol build input {required}')

    with tempfile.TemporaryDirectory(dir=root, prefix='.weston-') as temp:
        work = Path(temp)
        artifact = work / 'candidate'
        with tarfile.open(archive) as source_archive:
            source_archive.extractall(work, filter='data')
        source = work/'weston-10.0.1'
        shutil.copytree(protocol_root, source/'protocol/pen-build-protocols')
        (work/'native-pc').mkdir()
        (work/'target-pc').mkdir()
        # Protocol XML is architecture independent. Weston 10 needs newer XML
        # than the Bullseye metadata package, not newer target libraries.
        (work/'native-pc/wayland-scanner.pc').write_text(
            f'wayland_scanner={host}\nName: Wayland scanner\nDescription: Build host scanner\nVersion: 1.26.0\n')
        (work/'target-pc/wayland-protocols.pc').write_text(
            'pkgdatadir=pen-build-protocols\nName: Wayland protocols\nDescription: Protocol XML\nVersion: 1.31\n')
        cross = work/'cross.ini'
        cross.write_text('[binaries]\nc = ' + repr(cc) +
            "\nstrip = 'llvm-strip-18'\nar = 'llvm-ar-18'\npkg-config = 'pkg-config'\n"
            '[host_machine]\n'
            "system = 'linux'\ncpu_family = 'aarch64'\ncpu = 'aarch64'\nendian = 'little'\n"
            "[properties]\nneeds_exe_wrapper = true\nsys_root = " + repr(str(sdk)) +
            '\npkg_config_libdir = ' + repr([str(work/'target-pc'), *map(str, pcdirs)]) +
            "\n[built-in options]\nc_args = ['-DMAJOR_IN_SYSMACROS=1']\n")
        native = work/'native.ini'
        native.write_text("[binaries]\npkg-config = 'pkg-config'\n"
                          '[built-in options]\npkg_config_path = ' + repr(str(work/'native-pc')) + '\n')
        env = {k: v for k, v in os.environ.items() if k not in
               ('PKG_CONFIG_PATH', 'PKG_CONFIG_LIBDIR', 'PKG_CONFIG_SYSROOT_DIR',
                'CC', 'CXX', 'CFLAGS', 'CXXFLAGS', 'LDFLAGS', 'LD_PRELOAD', 'LD_LIBRARY_PATH')}
        opts = ['--prefix=/usr', '--libdir=lib', '--buildtype=minsize', '-Dtools=[]',
                '-Dsimple-clients=[]', '-Dbackend-default=headless', *('-D'+name+'=false' for name in DISABLED)]
        objects = work/'objects'
        subprocess.run(['meson', 'setup', objects, source, '--cross-file', cross, '--native-file', native, *opts],
                       check=True, env=env)
        outputs = {
            'weston': 'compositor/weston',
            'lib/libweston-10.so.0': 'libweston/libweston-10.so.0.0.1',
            'lib/libweston-desktop-10.so.0': 'libweston-desktop/libweston-desktop-10.so.0.0.1',
            'lib/libexec_weston.so.0': 'compositor/libexec_weston.so.0.0.0',
            'modules/drm-backend.so': 'libweston/backend-drm/drm-backend.so',
            'modules/gl-renderer.so': 'libweston/renderer-gl/gl-renderer.so',
            'modules/headless-backend.so': 'libweston/backend-headless/headless-backend.so',
        }
        subprocess.run(['ninja', '-C', objects, '-j', str(jobs), *outputs.values()], check=True, env=env)
        target = artifact/'runtime'
        for name in ('fonts', 'share', 'etc', 'licenses'):
            shutil.copytree(config.weston_runtime/name, target/name)
        shutil.copy2(config.weston_runtime/'weston.ini', target/'weston.ini')
        shutil.copytree(source/'include/libweston', artifact/'headers/libweston')
        shutil.copy2(objects/'include/libweston/version.h', artifact/'headers/libweston/version.h')
        (artifact/'headers/libweston-desktop').mkdir()
        shutil.copy2(source/'include/libweston-desktop/libweston-desktop.h', artifact/'headers/libweston-desktop')
        shutil.move(source, artifact/'source')
        weston_files = {}
        for name, relative in outputs.items():
            dest = target/name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(objects/relative, dest)
            subprocess.run([config.gcc/'bin/patchelf', '--remove-rpath', dest], check=True, env=env)
            weston_files[dest.name] = dest
        # Include dependencies of the actual unchanged engine as well as Weston.
        chromium = config.source/'out/dictpen-arm64'
        seeds = list(weston_files.values()) + [chromium/name for name in ('pen_browser', 'pen_state', 'libEGL.so', 'libGLESv2.so')]
        pending = set(ROOT_LIBRARIES).union(*(libraries(path) for path in seeds))
        seen = set(SYSTEM) | set(weston_files)
        dirs = [sdk/'lib/aarch64-linux-gnu', sdk/'usr/lib/aarch64-linux-gnu', sdk/'usr/lib/aarch64-linux-gnu/nss']
        while pending - seen:
            name = sorted(pending-seen)[0]
            if '/' in name:
                raise ValueError(f'Invalid loader dependency {name}')
            provider = next((p/name for p in dirs if (p/name).is_file()), None)
            if provider is None or not provider.resolve().is_relative_to(sdk):
                raise ValueError(f'Missing standalone Bullseye library {name}')
            shutil.copy2(provider, target/'lib'/name)
            pending.update(libraries(provider))
            seen.add(name)
        notices = target/'share/licenses/debian-bullseye'
        for notice in (sdk/'usr/share/doc').glob('*/copyright'):
            dest = notices/notice.parent.name/'copyright'
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(notice, dest)
        shutil.copy2(artifact/'source/COPYING', target/'licenses/WESTON-10-COPYING')
        receipt = dict(kind='weston-10-bullseye-v1', source_sha256=SOURCE_SHA256,
                       sdk_archive_list_sha256=digest(root/'debian-packages.sha256'),
                       compiler=cc, options=opts, recipe_sha256=digest(Path(__file__)),
                       files=tree_hashes(artifact))
        (artifact/RECEIPT).write_text(json.dumps(receipt, indent=2) + '\n')
        verify(artifact)
        artifact.rename(root/'weston')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--jobs', type=int, default=6)
    args = parser.parse_args()
    if not 1 <= args.jobs <= 6:
        parser.error('Use 1 to 6 build jobs')
    build(isolated_path(args.root), SDKConfig(), args.jobs)
