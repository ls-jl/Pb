# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Exact historical source data for tests, never deployment admission or code."""
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

from project_history_fixtures import source_bytes

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT/'chromium'))
import gpu_owner_inputs as inputs

RECEIPT_SHA = '953790d3876e46b84cf4483f515f6a8908d0acc2ac4fe8e3017374357e99b97a'
BINARY_SHA = '3879820347f18f40b752fa4d1e7088cde6bf4a4780863aed60adbf9c65c0ccb0'
HISTORICAL_REVISION = 'bb494e46b58a35eeb382cce9fdd9a53667d0ff7f'
# The sealed working tree used this earlier noncompiled glue, not bb494e4's.
HISTORICAL_GLUE_REVISION = 'd6ab2445842c051032bc8d7be53dd78a86f143ac'
HISTORICAL_SOURCES = (
    'chromium/runtime/pen-gpu-owner.cc',
    'chromium/runtime/pen-gpu-owner-state.h',
    'chromium/runtime/pen-gpu-diagnostic-profile.h',
    'chromium/gpu_owner_inputs.py',
    'chromium/embedder/pen_exit.h',
    'chromium/embedder/pen_exit.cc',
    'chromium/scripts/build_native_gpu_owner.py',
)
NORMAL_PROFILE = 'chromium/runtime/pen-gpu-stock-profile.h'
NORMAL_PROFILE_SHA = 'ad45fe601a65fa5cce231dffefe8715db7dbb10c9ce12e2f5001de482d7e0791'


def sealed_owner_build(receipt, binary):
    assert hashlib.sha256(receipt).hexdigest() == RECEIPT_SHA, 'Malformed sealed owner fixture receipt'
    assert hashlib.sha256(binary).hexdigest() == BINARY_SHA, 'Malformed sealed owner fixture binary'
    return json.loads(receipt)


def historical_project(directory, build):
    """Reconstruct only the verifier's source-data dependencies, not a build."""
    assert set(build['sources']) == set(HISTORICAL_SOURCES), 'Unexpected historical source inventory'
    payloads = {}
    for name, expected in (*build['sources'].items(), (NORMAL_PROFILE, NORMAL_PROFILE_SHA)):
        try:
            data = source_bytes('diagnostic-owner', name)
        except OSError as error:
            raise AssertionError('Historical source blob unavailable: '+name) from error
        assert hashlib.sha256(data).hexdigest() == expected, 'Historical source hash mismatch: '+name
        payloads[name] = data
    # Validate every blob before creating the snapshot. No old module is imported.
    directory.mkdir(mode=0o700)
    for name, data in payloads.items():
        path = directory/name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        path.chmod(0o444)
    for path in sorted((p for p in directory.rglob('*') if p.is_dir()),
                       key=lambda p: len(p.parts), reverse=True):
        path.chmod(0o555)
    directory.chmod(0o555)
    return directory


@contextmanager
def historical_owner_context(receipt, binary):
    """Current verifier, scoped historical source data, unchanged sealed bytes."""
    build = sealed_owner_build(receipt, binary)
    with tempfile.TemporaryDirectory(prefix='pen-diagnostic-history-') as temporary:
        source = historical_project(Path(temporary)/'project', build)
        with patch.object(inputs, 'PROJECT', source):
            yield source
