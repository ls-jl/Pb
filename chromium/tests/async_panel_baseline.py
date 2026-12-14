# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Frozen historical snippets, not a second editable production implementation."""
import hashlib
import json
from pathlib import Path

REVISION='5853408a4f8367accc5bd734b2fff7917e824b89'
SOURCE_SHA='b46cdf36d132623236c7903849362fabe1064da371853f386c635a906d6b7d37'
FIXTURE_SHA='ba067655291e791675475c20d39529c3e72ca0e515e25794219bfa7bb5b2ac2a'


def load_baseline():
    raw=Path(__file__).with_name('fixtures').joinpath('async-panel-baseline.json').read_bytes()
    assert hashlib.sha256(raw).hexdigest()==FIXTURE_SHA,'Historical regression input changed'
    value=json.loads(raw)
    assert value['version']==1 and value['revision']==REVISION and value['source_sha256']==SOURCE_SHA
    assert value['unit']=='chromium/embedder/pen_window_menus.cc'
    return value
