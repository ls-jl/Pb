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
"""The small runtime policy is bound to the same inventory as the engine."""

import hashlib
import json


NAME = 'memory-policy.json'
BASELINE = {'accepted': False, 'compiler_profile': '4-2'}


def payload(policy):
    if (not isinstance(policy, dict) or set(policy) != set(BASELINE) or
            type(policy['accepted']) is not bool or policy['compiler_profile'] not in ('4-2', '2-1', '1-1')):
        raise ValueError('Invalid runtime memory policy')
    return (json.dumps({'memory_policy': policy}, sort_keys=True) + '\n').encode()


def check_inventory(manifest):
    data = payload(manifest.get('memory_policy'))
    rows = [item for item in manifest['files'] if item['path'] == NAME]
    if len(rows) != 1 or rows[0]['bytes'] != len(data) or rows[0]['sha256'] != hashlib.sha256(data).hexdigest():
        raise ValueError('Runtime memory policy does not match the sealed payload')
