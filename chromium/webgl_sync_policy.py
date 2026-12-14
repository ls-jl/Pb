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
"""Explicit bounded launch admission for diagnostic-only ANGLE experiments."""
import re

CANDIDATE_AVAILABLE = False

def verify_data_tag(tag, *, diagnostics, capture, touch, timeout):
    if type(tag) is not str:
        raise ValueError('Diagnostic data tag must be a string')
    if tag and not (re.fullmatch(r'lab-[a-z0-9][a-z0-9-]{0,47}', tag) and
        diagnostics is True and capture is True and touch is True and
        type(timeout) is int and 15 <= timeout <= 900):
        raise ValueError('Diagnostic data tag requires a bounded diagnostic package')
    return tag

def verify_launch(*, enabled, diagnostics, capture, touch, timeout, gpu_mode, startup_override,
                  experiment=''):
    if type(enabled) is not bool:
        raise ValueError('WebGL sync timing must be boolean')
    if type(experiment) is not str or experiment not in ('', 'baseline', 'driver-default', 'candidate'):
        raise ValueError('Unknown WebGL sync experiment')
    if experiment == 'candidate' and not CANDIDATE_AVAILABLE:
        raise ValueError('No source-bound WebGL sync candidate is available')
    if (enabled or experiment) and not (diagnostics is True and capture is True and touch is True and
        type(timeout) is int and 15 <= timeout <= 900 and gpu_mode in ('auto', 'required') and
        not startup_override):
        raise ValueError('WebGL sync timing requires bounded GPU diagnostics, capture and touch')
    return enabled
