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
"""Explicit GPU-readiness trial, never a default or public acceptance grant."""
from pathlib import Path
import hashlib
import stat

VERSION='gpu-v1'
MODULE='libexec/pen-gpu-reader.so'
PEERS=('pen-visibility.c','pen-gpu-loader.h','pen-gpu-reader.h','pen-alpha-context.c','pen-alpha-gpu.c','pen-alpha-gpu.h','pen-alpha-wire.h','pen-copy-wire.h')


def digest(path):
    with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def verify_build(build):
    info=build.get('gpu_reader')
    assert isinstance(info,dict) and info.get('version')==VERSION,'Missing GPU reader build binding'
    command=info['compile_command']
    assert '--target=aarch64-linux-gnu' in command and '-shared' in command and '-lEGL' in command and '-lGLESv2' in command
    for name in PEERS:
        assert 'chromium/platform/'+name in build['inputs'],'Missing GPU backend/reader peer'
    assert not any('GPU_TEST' in arg or '/fixtures/' in arg for arg in command),'Test code in GPU module'
    for name in PEERS[2:]:
        assert any(path.endswith('/chromium/platform/'+name) and value==build['inputs']['chromium/platform/'+name]
            for path,value in info['dependency_inputs'].items()),'GPU/backend header or implementation mismatch'
    for name in ('pen-alpha-context.c','pen-alpha-gpu.c'):
        assert sum(arg.endswith('/'+name) for arg in command)==1
        assert any(path.endswith('/chromium/platform/'+name) and value==build['inputs']['chromium/platform/'+name]
            for path,value in info['dependency_inputs'].items()),'Unbound compiled GPU source'
    roots=[Path(path).parents[2] for path in info['dependency_inputs'] if path.endswith('/chromium/platform/pen-alpha-gpu.c')]
    assert len(roots)==1
    root=roots[0]
    assert len(command)==19 and command[0]=='clang-18' and command[2].startswith('--sysroot=')
    sdk=command[2].split('=',1)[1]
    assert Path(sdk).is_absolute()
    expected=['clang-18','--target=aarch64-linux-gnu','--sysroot='+sdk,'-fuse-ld=lld-18',
        '-std=c11','-O2','-fPIC','-shared','-Wall','-Wextra','-Werror','-Wl,--no-undefined',
        '-I'+sdk+'/usr/include/libdrm',str(root/'chromium/platform/pen-alpha-gpu.c'),
        str(root/'chromium/platform/pen-alpha-context.c'),'-lEGL','-lGLESv2','-o']
    assert command[:-1]==expected and Path(command[-1]).is_absolute() and Path(command[-1]).name=='pen-gpu-reader.so'
    assert info['sha256'] and info['dependency_inputs']
    return info


def verify_runtime(root,manifest):
    root=Path(root);version=manifest.get('visibility_gpu')
    assert version in (None,VERSION),'Unknown GPU visibility capability'
    marker=root/'visibility-gpu';module=root/MODULE
    assert not marker.is_symlink() and marker.exists()==(version is not None),'GPU marker mismatch'
    assert not module.is_symlink() and module.exists()==(version is not None),'GPU module mismatch'
    if version is None:return
    assert manifest.get('visibility_transfer') is None and manifest.get('visibility_reader') is None,'Multiple visibility owners'
    assert manifest.get('engine')=='pen_browser' and manifest.get('distribution_variant')=='gpu-private'
    assert manifest.get('platform',{}).get('available')=='cooperative'
    assert marker.is_file() and not marker.stat().st_mode&0o022 and marker.read_text()==VERSION+'\n'
    mode=module.stat().st_mode
    assert stat.S_ISREG(mode) and not mode&0o022
    info=verify_build(manifest['platform']['build'])
    assert digest(module)==info['sha256'],'GPU module/build mismatch'
