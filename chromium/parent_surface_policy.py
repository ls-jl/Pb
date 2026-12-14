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
"""Source-bound, bounded parent-compositor diagnostic backend."""
DEFINE = '-DPEN_PARENT_SURFACE_TRIAL=1'


def platform_enabled(build):
    if build is None:
        return False
    command = build.get('compile_command', [])
    assert type(command) is list and all(type(arg) is str for arg in command)
    flags = [arg for arg in command if 'PEN_PARENT_SURFACE_TRIAL' in arg]
    assert flags in ([], [DEFINE]), 'Invalid parent compositor define'
    declared = build.get('parent_surface_trial', False)
    assert type(declared) is bool and declared == bool(flags), 'Unbound parent compositor trial'
    return declared


def verify_manifest(manifest):
    enabled = platform_enabled(manifest.get('platform', {}).get('build'))
    if enabled:
        assert manifest.get('engine') == 'pen_browser'
        assert manifest.get('platform', {}).get('available') == 'cooperative'
        assert manifest.get('distribution_variant') == 'gpu-private'
        assert not manifest.get('platform', {}).get('build', {}).get('kms_flip_completion_trial')
        assert not manifest.get('rga_output')
    return enabled


def verify_runtime(root, manifest):
    from pathlib import Path
    marker = Path(root) / 'parent-surface-policy'
    enabled = verify_manifest(manifest)
    assert not marker.is_symlink() and marker.exists() == enabled
    if enabled:
        assert marker.read_bytes() == b'trial-v3\n' and not marker.stat().st_mode & 0o022
    return enabled


def verify_launch(manifest, diagnostics, timeout):
    if verify_manifest(manifest):
        assert diagnostics and type(timeout) is int and 15 <= timeout <= 3600, 'Parent compositor requires bounded diagnostics'
