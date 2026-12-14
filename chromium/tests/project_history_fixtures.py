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
"""Frozen source-only regression data; never execute or import the old sources."""
import hashlib
import json
from pathlib import Path

FIXTURE = Path(__file__).with_name('fixtures')/'project-history-baselines.json'
FIXTURE_SHA256 = 'e9df26a2cddd0f74c9d22ec255651963478763faf5ba6285ce85526c1ca28c4c'


def baseline(group):
    data = FIXTURE.read_bytes()
    assert hashlib.sha256(data).hexdigest() == FIXTURE_SHA256, 'Project baseline fixture hash mismatch'
    record = json.loads(data)
    assert record['schema'] == 1, 'Unexpected project baseline fixture schema'
    return record['groups'][group]


def source_bytes(group, name):
    record = baseline(group)[str(name)]
    data = record['text'].encode('utf-8')
    assert hashlib.sha256(data).hexdigest() == record['sha256'], 'Project baseline source hash mismatch: '+str(name)
    return data
