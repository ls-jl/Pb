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
"""Source-bound, isolated GPU upload-buffer experiment; never ordinary default."""
import hashlib
from pathlib import Path
import re
import stat

VERSION = 'completed-tokens-v1'
MARKER = 'gpu-upload-reclaim-policy'
FIELD = 'gpu_upload_reclaim_trial'
PATCH = '0690-opt-in-unused-gpu-upload-reclamation.patch'


def require(value, message):
    if not value:
        raise ValueError('GPU upload reclamation: ' + message)


def verify_manifest(manifest):
    require(isinstance(manifest, dict), 'invalid manifest')
    version = manifest.get(FIELD)
    require(version in (None, VERSION), 'unknown policy')
    inputs = manifest.get('launcher_inputs', {})
    require(isinstance(inputs, dict), 'invalid launcher inputs')
    if version is not None or FIELD in inputs:
        require(inputs.get(FIELD) == version, 'assembly configuration differs')
    if version is None:
        return None
    platform = manifest.get('platform', {})
    require(manifest.get('engine') == 'pen_browser' and isinstance(platform, dict) and
            platform.get('available') == 'cooperative' and
            manifest.get('distribution_variant') == 'gpu-private', 'unsupported engine/platform')
    require(not any(manifest.get(key) for key in (
        'mali_driver_experiment', 'diagnostic_gpu_owner', 'tile_raster_trial',
        'generated_code_cache_trial', 'browser_pm_diagnostic', 'wayland_sync_file',
        'wayland_frame_clock', 'rga_output', 'visibility_transfer', 'visibility_reader',
        'visibility_gpu', 'gbm_allocation_trace', 'repaint_window_trial_ms')), 'mixed experiments')
    policy = manifest.get('memory_policy', {})
    require(isinstance(policy, dict) and policy.get('accepted') is False and
            policy.get('compiler_profile') == '4-2', 'baseline memory/compiler policy required')
    source = manifest.get('source', {})
    require(isinstance(source, dict), 'invalid engine source')
    entries = source.get('patches', [])
    expected = hashlib.sha256(Path(__file__).with_name('patches').joinpath(PATCH).read_bytes()).hexdigest()
    require(isinstance(entries, list), 'invalid engine patches')
    matches = [row for row in entries if isinstance(row, dict) and row.get('file') == PATCH]
    require(len(matches) == 1 and matches[0].get('sha256') == expected, 'missing or stale engine patch')
    return version


def verify_runtime(root, manifest):
    version = verify_manifest(manifest)
    path = Path(root) / MARKER
    require(not path.is_symlink() and path.exists() == (version is not None), 'marker mismatch')
    if version:
        mode = path.stat().st_mode
        require(stat.S_ISREG(mode) and not mode & 0o022 and
                path.read_bytes() == (VERSION + '\n').encode(), 'unsafe marker')
    return version


def verify_launch(manifest, *, diagnostics, capture, touch, timeout, data_tag,
                  gpu_mode, startup_override=None, timing=False, experiment=''):
    version = verify_manifest(manifest)
    if version:
        require(diagnostics is True and capture is True and touch is True and
                type(timeout) is int and 15 <= timeout <= 900, 'bounded diagnostics required')
        require(type(data_tag) is str and
                re.fullmatch(r'lab-[a-z0-9][a-z0-9-]{0,43}', data_tag), 'isolated Profile required')
        require(gpu_mode == 'auto' and startup_override in (None, '') and
                timing is False and experiment in ('', 'baseline'), 'GPU baseline required')
    return version


def verify_archive_marker(archive, manifest):
    version = verify_manifest(manifest)
    path = 'assets/browser-runtime/' + MARKER
    require(archive.namelist().count(path) == (1 if version else 0), 'unbound archived marker')
    if version:
        info = archive.getinfo(path)
        require(info.file_size <= 32 and stat.S_ISREG(info.external_attr >> 16) and
                not (info.external_attr >> 16) & 0o022 and
                archive.read(path) == (VERSION + '\n').encode(), 'unsafe archived marker')
    return version
