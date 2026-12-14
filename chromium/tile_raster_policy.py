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
"""Admission for CPU tile painting with Mali composition, not CPU fallback."""
from pathlib import Path
import re

VERSION = 'cpu-tiles-v1'
MARKER = 'tile-raster-policy'


def verify_manifest(manifest):
    version = manifest.get('tile_raster_trial')
    assert version in (None, VERSION), 'Unknown tile raster trial'
    if version is not None:
        assert manifest.get('engine') == 'pen_browser' and manifest.get('distribution_variant') == 'gpu-private'
        assert manifest.get('platform', {}).get('available') == 'cooperative'
        assert not manifest.get('wayland_sync_file') and not manifest.get('wayland_frame_clock')
        assert manifest.get('repaint_window_trial_ms') is None, 'Keep tile raster and timing trials separate'
    return version


def verify_runtime(root, manifest):
    version = verify_manifest(manifest)
    marker = Path(root) / MARKER
    assert not marker.is_symlink() and marker.exists() == (version is not None), 'Tile raster marker mismatch'
    if version is not None:
        assert marker.is_file() and not marker.stat().st_mode & 0o022, 'Unsafe tile raster marker'
        assert marker.read_text() == VERSION + '\n', 'Invalid tile raster marker'
    return version


def verify_launch(manifest, gpu_mode, diagnostics, timeout, startup_override=''):
    version = verify_manifest(manifest)
    if version is not None:
        assert gpu_mode == 'auto' and diagnostics and type(timeout) is int and 15 <= timeout <= 3600 and startup_override != 'off', \
            'Tile raster trial requires bounded Mali tile diagnostics'
    return version


def observed_gpu_path(version, information, command):
    assert version in (None, VERSION)
    switches = re.findall(r'(?:^|\s)(--(?:enable|disable)-gpu-rasterization)(?=\s|$)', command)
    expected = '--disable-gpu-rasterization' if version else '--enable-gpu-rasterization'
    assert switches == [expected], 'Actual browser tile-raster argv differs'
    features = information['featureStatus']
    assert features['gpu_compositing'] == features['webgl'] == features['2d_canvas'] == 'enabled', \
        'Tile comparison must retain GPU composition, WebGL and Canvas acceleration'
    status = 'disabled_software' if version else 'enabled_force'
    assert features['rasterization'] == status, 'Actual GPU tile-raster feature differs'
    return dict(tile_raster='cpu-tiles' if version else 'gpu', compositor='gpu',
                switches=switches, raster_feature=status, webgl='enabled', canvas='enabled')
