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
"""Fingerprint an offscreen GBM/production-worker test; never promote a runtime."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile

from build_chromium_visibility_copy_probe import PROJECT, ROOT, SDK, digest

KERNEL_REVISION = 'acdf68dc443a7c9a68be769abc6cf4d85617f283'


def main():
    compiler = Path(shutil.which('clang-18')).resolve(strict=True)
    linker = Path(shutil.which('ld.lld-18')).resolve(strict=True)
    source = PROJECT / 'chromium/tests/pen-gbm-copy-probe.c'
    visibility_source = PROJECT / 'chromium/tests/pen-visibility-gem-probe.c'
    checker = PROJECT / 'scripts/verify_elf_abi.mjs'
    kernel = Path(os.environ.get('DICTPEN_KERNEL_ROOT',
        '/home/ls-jl/Documents/ChatGPT/词典笔内核驱动/rk3562-linux-5.10.160-g17p0')).resolve(strict=True)
    kernel_names = ('include/uapi/drm/rockchip_drm.h', 'drivers/gpu/drm/rockchip/rockchip_drm_gem.c')
    assert subprocess.check_output(['git', '-C', str(kernel), 'rev-parse', 'HEAD'], text=True).strip() == KERNEL_REVISION
    assert not subprocess.check_output(['git', '-C', str(kernel), 'status', '--porcelain', '--', *kernel_names], text=True).strip()
    flags = ['--target=aarch64-linux-gnu', '--sysroot=' + str(SDK), '-std=c11', '-O2',
             '-Wall', '-Wextra', '-Werror', '-I' + str(SDK / 'usr/include/libdrm')]
    inputs = {str(p): digest(p) for p in
              (Path(__file__).resolve(), compiler, linker, checker,
               PROJECT / 'scripts/build_chromium_visibility_copy_probe.py')}
    inputs.update({str(kernel / name): digest(kernel / name) for name in kernel_names})
    for unit in (source, visibility_source):
        dependencies = subprocess.check_output([str(compiler), *flags, '-M', '-MT', 'probe', str(unit)], text=True)
        assert dependencies.startswith('probe:')
        for name in shlex.split(dependencies[6:].replace('\\\n', ' ')):
            path = Path(name).resolve(strict=True)
            inputs[str(path)] = digest(path)
    library = (SDK / 'usr/lib/aarch64-linux-gnu/libgbm.so').resolve(strict=True)
    inputs[str(library)] = digest(library)
    fingerprint = hashlib.sha256(json.dumps(dict(inputs=inputs, flags=flags), sort_keys=True).encode()).hexdigest()
    parent = ROOT / 'build'
    parent.mkdir(parents=True, exist_ok=True)
    output = parent / ('gbm-copy-probe-' + fingerprint[:16])
    with (ROOT / 'build.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert not output.exists(), 'Prior candidates are immutable; inspect their manifests'
        stage = Path(tempfile.mkdtemp(prefix='gbm-copy-probe-stage-', dir=parent))
        include = stage / 'uapi-reference/drm'
        include.mkdir(parents=True)
        (include / 'drm.h').write_text('#include <drm.h>\n')
        # Only an unrelated VCNT declaration needs this kernel-private type.
        # None of its layout is used to check the two GEM wire interfaces.
        (include / 'drm_file.h').write_text('struct drm_pending_event { unsigned char unused; };\n')
        abi_source = stage / 'uapi-check.c'
        abi_source.write_text('#define _GNU_SOURCE\n#include <stdint.h>\n' +
            '#include ' + json.dumps(str(kernel / kernel_names[0]), ensure_ascii=False) + '\n' +
            '#include ' + json.dumps(str(PROJECT / 'chromium/platform/pen-cached-gem.c')) + '\n' +
            '_Static_assert(PEN_GEM_CREATE == DRM_IOCTL_ROCKCHIP_GEM_CREATE, "create ioctl");\n' +
            '_Static_assert(PEN_GEM_MAP == DRM_IOCTL_ROCKCHIP_GEM_MAP_OFFSET, "map ioctl");\n' +
            '_Static_assert(PEN_GEM_CACHABLE == ROCKCHIP_BO_CACHABLE && PEN_GEM_DMA32 == ROCKCHIP_BO_DMA32, "flags");\n' +
            '_Static_assert(sizeof(struct pen_gem_create) == sizeof(struct drm_rockchip_gem_create), "create size");\n' +
            '_Static_assert(sizeof(struct pen_gem_map) == sizeof(struct drm_rockchip_gem_map_off), "map size");\n' +
            ''.join('_Static_assert(offsetof(struct pen_gem_create, '+field+') == offsetof(struct drm_rockchip_gem_create, '+field+'), "create field");\n'
                    for field in ('size', 'flags', 'handle')) +
            ''.join('_Static_assert(offsetof(struct pen_gem_map, '+field+') == offsetof(struct drm_rockchip_gem_map_off, '+field+'), "map field");\n'
                    for field in ('handle', 'pad', 'offset')))
        abi_command = [str(compiler), *flags, '-I' + str(include.parent), '-fsyntax-only', str(abi_source)]
        command = [str(compiler), *flags, '-fuse-ld=lld-18', str(source), '-lgbm', '-o', str(stage / 'probe')]
        visibility_command = [str(compiler), *flags, '-fuse-ld=lld-18', str(visibility_source), '-lgbm', '-o', str(stage / 'visibility-probe')]
        with (stage / 'build.log').open('x') as log:
            subprocess.run(abi_command, check=True, stdout=log, stderr=subprocess.STDOUT)
            subprocess.run(command, check=True, stdout=log, stderr=subprocess.STDOUT)
            subprocess.run(['node', str(checker), str(stage / 'probe')], check=True, stdout=log, stderr=subprocess.STDOUT)
            subprocess.run(visibility_command, check=True, stdout=log, stderr=subprocess.STDOUT)
            subprocess.run(['node', str(checker), str(stage / 'visibility-probe')], check=True, stdout=log, stderr=subprocess.STDOUT)
        assert all(digest(Path(name)) == value for name, value in inputs.items()), 'Inputs changed during build'
        report = dict(kind='gbm_copy_probe', input_fingerprint=fingerprint, inputs=inputs,
                      compile_command=command, visibility_compile_command=visibility_command,
                      outputs={name: digest(stage / name) for name in ('probe', 'visibility-probe')},
                      uapi_reference=dict(revision=KERNEL_REVISION, root=str(kernel),
                          checked=['GEM_CREATE', 'GEM_MAP_OFFSET', 'CACHABLE', 'DMA32'],
                          command=abi_command, running_kernel_accepted=False,
                          evidence={name: digest(stage / name) for name in
                              ('uapi-check.c', 'uapi-reference/drm/drm.h', 'uapi-reference/drm/drm_file.h')}),
                      production_runtime_modified=False, hardware_browser_accepted=False,
                      limits=['Offscreen owned buffers only; no DRM commit or input authority.',
                              'Worker, target loader and Mali/RGA binaries must be bound by the device receipt.',
                              'No SDK link-closure, driver cacheability or public-delivery acceptance is claimed.'])
        (stage / 'manifest.json').write_text(json.dumps(report, indent=2) + '\n')
        stage.rename(output)
    print(output)


if __name__ == '__main__':
    main()
