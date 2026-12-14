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
"""Exercise the actual bounded metadata helper, not a synchronization model."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

PROJECT = Path(__file__).resolve().parents[2]


class SourceSyncTrace(unittest.TestCase):
    def test_actual_helper_with_real_fd_and_injected_ioctl_results(self):
        with tempfile.TemporaryDirectory() as directory:
            for mocked in (False, True):
                target = Path(directory) / ('mocked' if mocked else 'real')
                command = ['cc', '-std=c11', '-g', '-O1', '-Wall', '-Wextra', '-Werror',
                    '-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-fno-pie', '-no-pie',
                    '-I' + str(PROJECT / 'chromium/platform')]
                if mocked:
                    command.append('-DPEN_SOURCE_SYNC_MOCK')
                subprocess.run([*command, str(PROJECT / 'chromium/tests/source-sync-trace-test.c'),
                    '-o', str(target)], check=True, timeout=30)
                subprocess.run([str(target)], check=True, timeout=10, env=dict(os.environ,
                    ASAN_OPTIONS='detect_leaks=1:abort_on_error=1', UBSAN_OPTIONS='halt_on_error=1'))


if __name__ == '__main__':
    unittest.main()
