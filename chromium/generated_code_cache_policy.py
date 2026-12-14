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
"""Isolated, bounded generated-code disk-cache candidate; baseline stays off."""
from pathlib import Path
import re
import stat

VERSION='profile-v1'
MARKER='generated-code-cache-policy'


def require(value,message):
    if not value:raise ValueError('Generated code-cache policy: '+message)


def verify_manifest(manifest):
    version=manifest.get('generated_code_cache_trial')
    require(version in (None,VERSION),'Unknown generated code cache policy')
    inputs=manifest.get('launcher_inputs',{})
    if version is not None or 'generated_code_cache_trial' in inputs:
        require(inputs.get('generated_code_cache_trial')==version,'Code-cache assembly configuration differs')
    if version is not None:
        require(manifest.get('engine')=='pen_browser' and manifest.get('platform',{}).get('available')=='cooperative','Unsupported engine/platform')
        require(manifest.get('distribution_variant') in ('gpu-private','cpu-clean'),'Unknown variant')
        require(not any(manifest.get(key) for key in ('mali_driver_experiment','tile_raster_trial','browser_pm_diagnostic',
            'wayland_sync_file','wayland_frame_clock','rga_output','visibility_transfer',
            'visibility_reader','visibility_gpu','gbm_allocation_trace','repaint_window_trial_ms')), 'Keep code-cache trials isolated')
        # This trial isolates persistent code reuse from memory/concurrency policy.
        policy=manifest.get('memory_policy',{})
        require(policy.get('accepted') is False and policy.get('compiler_profile')=='4-2','Keep baseline memory/compiler policy')
    return version


def verify_runtime(root,manifest):
    version=verify_manifest(manifest);path=Path(root)/MARKER
    require(not path.is_symlink() and path.exists()==(version is not None),'Code-cache marker mismatch')
    if version:
        mode=path.stat().st_mode
        require(stat.S_ISREG(mode) and not mode&0o022 and path.read_bytes()==(VERSION+'\n').encode(), 'Invalid code-cache marker')
    return version


def verify_launch(manifest,*,diagnostics,capture,touch,timeout,data_tag,timing=False,experiment=''):
    version=verify_manifest(manifest)
    if version:
        require(diagnostics is True and capture is True and touch is True and type(timeout) is int and 15<=timeout<=900, 'Code-cache trial requires bounded diagnostics')
        require(type(data_tag) is str and re.fullmatch(r'lab-[a-z0-9][a-z0-9-]{0,43}',data_tag), 'Code-cache trial requires isolated data')
        require(timing is False and experiment in ('','baseline'), 'Do not mix code-cache and sync experiments')
    return version


def verify_archive_marker(archive,manifest):
    version=verify_manifest(manifest);path='assets/browser-runtime/'+MARKER
    require((path in archive.namelist())==(version is not None),'Unbound archived code-cache policy')
    if version:
        info=archive.getinfo(path)
        require(info.file_size<=32 and stat.S_ISREG(info.external_attr>>16) and not (info.external_attr>>16)&0o022,'Unsafe archived policy')
        require(archive.read(path)==(VERSION+'\n').encode(),'Invalid archived code-cache policy')
    return version
