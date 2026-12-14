# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Compile the real embedder selector against pinned crdtp, not a mock parser."""
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

PROJECT=Path(__file__).resolve().parents[2]
SOURCE=Path(os.environ.get('CHROMIUM_SOURCE','/srv/Pb-build/research/chromium/chromium-150'))


class GpuHistogramCommandTests(unittest.TestCase):
    @unittest.skipUnless((SOURCE/'third_party/inspector_protocol/crdtp/dispatch.cc').is_file(),
        'Pinned Chromium source unavailable; protocol compilation not verified')
    def test_real_cbor_selector_under_sanitizers(self):
        source=(PROJECT/'chromium/embedder/pen_browser_client.cc').read_text()
        body=re.search(r'bool ShouldFetchGpuHistograms\(.*?\n\}',source,re.S)
        self.assertIsNotNone(body)
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);binary=root/'gpu-histogram-command'
            (root/'gpu_histogram_command.inc').write_text(body[0]+'\n')
            sources=[SOURCE/'third_party/inspector_protocol/crdtp'/name for name in
                ('dispatch.cc','cbor.cc','span.cc','serializable.cc','status.cc','protocol_core.cc')]
            subprocess.run(['c++','-std=c++20','-O1','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(SOURCE),'-I'+str(root),
                str(PROJECT/'chromium/tests/gpu_histogram_command_test.cc'),*map(str,sources),'-o',str(binary)],
                check=True,timeout=40)
            subprocess.run([str(binary)],check=True,timeout=10,
                env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))


if __name__=='__main__':unittest.main()
