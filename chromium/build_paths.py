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
"""Filesystem boundary shared by build inputs and shipped loader metadata."""

from pathlib import Path
import re


_RETIRED = re.compile(
    r'/(?:srv/' + 'wpe-build' + r'|home/pve|Users/me)(?=/|[\s:\x22\x27;,]|$)|'
    r'(?:^|/)(?:miniapp-projects|projects)/web_' + r'browser(?:_v2)?(?=/|[\s:\x22\x27;,]|$)|'
    r'(?:^|/)(?:WPE4YDPv2|wpe-' + r'drm|assets/wpe-' + r'runtime)(?=/|[\s:\x22\x27;,]|$)')


def retired_reference(value):
    return bool(_RETIRED.search(value))


def isolated_path(value):
    path = Path(value)
    if retired_reference(str(path)):
        raise ValueError(f'Retired build input: {path}')
    resolved = path.resolve()
    if retired_reference(str(resolved)):
        raise ValueError(f'Build input resolves into a retired root: {path}')
    return resolved


def verify_provenance(value, field='manifest'):
    if isinstance(value, str):
        if retired_reference(value):
            raise ValueError(f'{field}: retired host path in build provenance')
    elif isinstance(value, dict):
        for key, item in value.items():
            if retired_reference(key):
                raise ValueError(f'{field}: retired host path in build provenance key')
            verify_provenance(item, f'{field}.{key}')
    elif isinstance(value, list):
        for item in value:
            verify_provenance(item, field)


def verify_loader_path(name, tag, value):
    if retired_reference(value):
        raise ValueError(f'{name}: retired path in {tag}: {value}')
    if tag == 'PT_INTERP':
        allowed = value == '/lib/ld-linux-aarch64.so.1'
    elif tag == 'DT_NEEDED':
        allowed = bool(value) and '/' not in value
    else:
        allowed = all(
            re.fullmatch(r'\$ORIGIN(?:/[\w.+-]+)*', part) and
            not {'..', '.'}.intersection(part.split('/')) for part in value.split(':'))
    if not allowed:
        raise ValueError(f'{name}: nonportable {tag}: {value}')
