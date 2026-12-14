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
"""Explicit finite GPU allocation diagnostics, never an ordinary policy."""
from pathlib import Path

MODE = 'bounded-v1'
MARKER = 'gbm-allocation-trace'
LIBRARY = 'libexec/libpen-gbm-allocation-trace.so'
SOURCE = 'chromium/runtime/pen-gbm-allocation-trace.c'


def verify_runtime(root, manifest):
    root = Path(root)
    mode = manifest.get('gbm_allocation_trace')
    assert mode is None or mode == MODE, 'Unknown GBM allocation diagnostic'
    for relative in (MARKER, LIBRARY):
        path = root / relative
        assert not path.is_symlink() and path.exists() == bool(mode), 'GBM diagnostic payload mismatch'
    if mode:
        assert manifest.get('engine') == 'pen_browser' and manifest.get('distribution_variant') == 'gpu-private'
        assert manifest.get('platform', {}).get('available') == 'cooperative'
        assert (root / MARKER).read_text() == MODE + '\n'
        assert not ((root / MARKER).stat().st_mode & 0o022), 'Writable GBM diagnostic marker'
        assert SOURCE in manifest.get('helper_inputs', {}), 'Unbound GBM diagnostic source'


def verify_launch(manifest, gpu_mode, diagnostics, timeout, override=''):
    if manifest.get('gbm_allocation_trace'):
        assert manifest['gbm_allocation_trace'] == MODE
        assert diagnostics and 15 <= timeout <= 3600 and gpu_mode in ('auto', 'required')
        assert override != 'off', 'GBM allocation diagnostic requires GPU'
