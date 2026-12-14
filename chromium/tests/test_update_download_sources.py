# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 Pb 测试编排、项目参数及结果核对。
# Only Pb test orchestration, project parameters and result checks.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Execute actual downloader integration handlers with real model/source policy.

Transport/header containers/disk completion are explicit host fakes. Scheduling,
source selection, response preflight, failure/retry and completion bodies are
production code, not a duplicated test-only transition model. No device/network
or Chromium loader/IO-thread behavior is certified by this host test.
"""
import os
from pathlib import Path
import subprocess
import tempfile
from test_local_keyboard_press import block_end

ROOT = Path(__file__).resolve().parents[2]
production = (ROOT/'chromium/embedder/pen_update_download.cc').read_text()
fixture = (ROOT/'chromium/tests/update_download_sources_test.cc').read_text()
methods = {
    'PRODUCTION_RESPONSE': '  void Response(',
    'PRODUCTION_ON_COMPLETE': '  void OnComplete(',
    'PRODUCTION_WRITE_COMPLETE': '  void WriteComplete(',
    'PRODUCTION_COMPLETE_AFTER_WRITES': '  void CompleteAfterWrites(',
    'PRODUCTION_COMPLETE': 'void UpdateDownload::Complete(',
    'PRODUCTION_POLL': 'void UpdateDownload::Poll(',
    'PRODUCTION_START_REQUEST': 'void UpdateDownload::StartRequest(',
    'PRODUCTION_PRIMARY_PROGRESS': 'void UpdateDownload::PrimaryProgress(',
    'PRODUCTION_THROTTLED': 'void UpdateDownload::Throttled(',
}
for marker, signature in methods.items():
    start = production.index(signature)
    end = block_end(production, production.index('{', start))
    fixture = fixture.replace(marker, production[start:end].replace(' override', ''))

with tempfile.TemporaryDirectory(prefix='pen-download-sources-') as temporary:
    source = Path(temporary)/'integration.cc'
    source.write_text(fixture)
    binary = Path(temporary)/'integration'
    subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
        '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
        '-I'+str(ROOT/'chromium/embedder'), str(ROOT/'chromium/embedder/pen_update_sources.cc'),
        str(ROOT/'chromium/embedder/pen_update_model.cc'), str(source), '-o', str(binary)],
        check=True, timeout=90)
    subprocess.run([str(binary)], check=True, timeout=20, env=dict(os.environ,
        ASAN_OPTIONS='halt_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
