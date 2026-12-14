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
"""Read-only SDK selection shared by standalone native builders."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess


class SDKConfig:
    def __init__(self, *, media=False, environ=None):
        env = os.environ if environ is None else environ

        def path(*names, default):
            selected = Path(next((env[name] for name in names if env.get(name)), default)).resolve()
            old_build = Path('/srv') / 'wpe-build'
            old_project = Path(__file__).resolve().parents[2] / 'web_browser'
            if selected == old_build or old_build in selected.parents or selected == old_project or old_project in selected.parents:
                raise ValueError('Legacy WPE build/source paths are not Chromium inputs: ' + names[0])
            return selected

        self.work = path('CHROMIUM_WORK_ROOT', default='/srv/Pb-build')
        self.root = path('CHROMIUM_PEN_ROOT', default=self.work/'Pb')
        self.sdk = path('CHROMIUM_SDK_ROOT', default=self.work/'sdk')
        self.host = path('CHROMIUM_BUILD_ROOT', default=self.work/'host')
        self.downloads = path('CHROMIUM_DOWNLOADS_ROOT', default=self.work/'downloads')
        self.sysroot = path(*(['CHROMIUM_MEDIA_SYSROOT'] if media else []),
            'DEB_SYSROOT', default=self.sdk/'debian12-arm64')
        self.gcc = path(*(['CHROMIUM_MEDIA_GCC'] if media else []),
            'JSAPI_TOOLCHAIN_ROOT', 'BR_TOOLCHAIN',
            default=self.sdk/'toolchains/aarch64--glibc--stable-2018.11-1')
        self.clang = env.get('CHROMIUM_CLANG') or 'clang-18'
        self.clangxx = env.get('CHROMIUM_CLANGXX') or 'clang++-18'
        self.source = path('CHROMIUM_SOURCE', default=self.work/'research/chromium/chromium-150')
        self.weston_runtime = path('CHROMIUM_WESTON_RUNTIME', default=self.host/'device-stage')
        self.weston_headers = path('CHROMIUM_WESTON_HEADERS',
            default=self.host/'weston-root/usr/include/libweston-10')

    def compiler(self, *, cxx=False):
        name = self.clangxx if cxx else self.clang
        found = shutil.which(name)
        if found is None:
            raise FileNotFoundError('Missing configured compiler: '+name)
        # Preserve clang++'s argv[0], even when it is a symlink to clang.
        return str(Path(found).absolute())

    def record(self, *, cxx=False):
        compiler = self.compiler(cxx=cxx)
        with Path(compiler).open('rb') as stream:
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        return dict(sdk_root=str(self.sdk), target_sysroot=str(self.sysroot),
            gcc_toolchain=str(self.gcc), compiler=dict(path=compiler, sha256=digest,
                version=subprocess.check_output([compiler, '--version'], text=True)),
            configuration_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())

    def meson_cross(self, *, device_cxx=None):
        flags = ['--target=aarch64-buildroot-linux-gnu', '--gcc-toolchain='+str(self.gcc),
            '--sysroot='+str(self.sysroot)]
        binaries = dict(c=[self.clang, *flags], cpp=[self.clangxx, *flags],
            ar=str(self.gcc/'bin/aarch64-buildroot-linux-gnu-ar'),
            strip=str(self.gcc/'bin/aarch64-buildroot-linux-gnu-strip'), **{'pkg-config':'pkg-config'})
        def literal(value):
            if isinstance(value, list):
                return '['+', '.join(literal(item) for item in value)+']'
            return "'"+value.replace('\\', '\\\\').replace("'", "\\'")+"'"

        text = '[binaries]\n'+''.join(name+' = '+literal(value)+'\n' for name, value in binaries.items())
        text += Path(__file__).with_name('media-cross.ini').read_text()
        link = ['-fuse-ld=lld-18']
        if device_cxx is not None:
            link.append('-L'+str(device_cxx))
        return text+'cpp_link_args = '+literal(link)+'\n'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cross-file', type=Path, required=True)
    parser.add_argument('--device-cxx', type=Path)
    args = parser.parse_args()
    config = SDKConfig()
    args.cross_file.write_text(config.meson_cross(device_cxx=args.device_cxx))
    args.cross_file.with_suffix(args.cross_file.suffix+'.inputs.json').write_text(
        json.dumps(dict(c=config.record(), cpp=config.record(cxx=True),
            device_cxx=str(args.device_cxx) if args.device_cxx else None), indent=2)+'\n')
