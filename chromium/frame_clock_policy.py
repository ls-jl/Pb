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
"""Admission for the rebuilt monotonic clock trial, not the retired prototype."""
import hashlib
import json

VERSION='monotonic-v1'
PATCH='0390-coalesce-duplicate-wayland-clock-slots.patch'
PATCH_SHA='52511b612e500362ce311d00fb11caa69714f057dece6d72cc44c8e574e730c7'


def verify_clock_manifest(manifest):
    assert not manifest.get('wayland_begin_frames'), 'Retired Wayland BeginFrame experiment failed the animation gate'
    version=manifest.get('wayland_frame_clock')
    if version is None:return
    assert version==VERSION, 'Unknown Wayland clock trial'
    assert manifest.get('engine')=='pen_browser' and manifest.get('platform',{}).get('available')=='cooperative', 'Clock trial requires cooperative Pen Browser'
    assert manifest.get('distribution_variant')=='gpu-private' and not manifest.get('wayland_sync_file'), 'Clock trial requires isolated GPU configuration'
    source=manifest['source'];build=manifest['engine_build']
    assert build['kind']=='completed_engine_build_v1' and build['engine']=='pen_browser', 'Clock trial requires completed engine provenance'
    assert build['inputs']['source_inputs']==hashlib.sha256(json.dumps(source,indent=2).encode()).hexdigest(), 'Clock source does not match the completed build'
    assert build['outputs']['pen_browser']==manifest['unstripped_content_sha256'], 'Clock engine does not match the completed build'
    assert [p for p in source['patches'] if p['file']==PATCH]==[dict(file=PATCH,sha256=PATCH_SHA)], 'Clock repair is missing or differs from the tested patch'


def verify_clock_launch(manifest,gpu_mode,diagnostics,timeout,startup_override=''):
    verify_clock_manifest(manifest)
    if manifest.get('wayland_frame_clock') is not None:
        assert gpu_mode=='auto' and diagnostics and timeout>0 and startup_override!='off', 'Clock trial requires bounded GPU diagnostics'
