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
"""Source-bound diagnostic-only flip-event completion A/B."""
DEFINE = '-DPEN_KMS_FLIP_COMPLETION_TRIAL=1'


def command_enabled(command):
    assert type(command) is list and all(type(arg) is str for arg in command)
    relevant = [arg for arg in command if 'PEN_KMS_FLIP_COMPLETION_TRIAL' in arg]
    assert relevant in ([], [DEFINE]), 'Invalid or repeated KMS trial define'
    assert not any(arg == '-U' and index + 1 < len(command) and
                   command[index + 1] == 'PEN_KMS_FLIP_COMPLETION_TRIAL'
                   for index, arg in enumerate(command))
    return bool(relevant)


def platform_enabled(build):
    if build is None:
        return False
    declared = build.get('kms_flip_completion_trial', False)
    assert type(declared) is bool
    assert command_enabled(build.get('compile_command', [])) == declared, 'Unbound KMS completion trial'
    return declared


def verify_manifest(manifest):
    enabled = platform_enabled(manifest.get('platform', {}).get('build'))
    if enabled:
        assert manifest.get('engine') == 'pen_browser'
        assert manifest.get('platform', {}).get('available') == 'cooperative'
        assert manifest.get('distribution_variant') == 'gpu-private'
        assert not any(manifest.get(key) for key in (
            'wayland_sync_file', 'wayland_frame_clock', 'repaint_window_trial_ms',
            'rga_output', 'gpu_upload_reclaim_trial', 'gbm_allocation_trace',
            'experimental_mali', 'diagnostic_gpu_owner', 'tile_raster_trial'))
    return enabled


def verify_launch(manifest, diagnostics, timeout, startup_override):
    enabled = verify_manifest(manifest)
    if enabled:
        assert diagnostics and type(timeout) is int and 15 <= timeout <= 3600, 'KMS flip trial requires bounded diagnostics'
        assert startup_override == 'required', 'Flip trial requires explicit GPU startup'
    return enabled
