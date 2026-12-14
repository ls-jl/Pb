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
"""Run the real bounded decoder; no strace download or device is needed."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest


class AtomicDecoder(unittest.TestCase):
    def test_bounds_read_failures_and_read_only_semantics(self):
        project = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory(prefix='pb-atomic-decoder-') as temporary:
            binary = Path(temporary) / 'decoder'
            subprocess.run([
                'cc', '-std=c11', '-Wall', '-Wextra', '-Werror',
                '-fsanitize=address,undefined', '-fno-omit-frame-pointer',
                '-fno-pie', '-no-pie',
                str(project / 'chromium/tests/strace_drm_atomic_test.c'),
                '-o', str(binary),
            ], check=True, timeout=30)
            subprocess.run([str(binary)], check=True, timeout=10, env=dict(
                os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',
                UBSAN_OPTIONS='halt_on_error=1'))


if __name__ == '__main__':
    unittest.main()
