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
"""Run the actual policy and queue predicates under ASan and UBSan."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest

class PerformancePolicyTest(unittest.TestCase):
    def test_native_policy(self):
        source=Path(__file__).with_name('performance_policy_test.cc')
        with tempfile.TemporaryDirectory(prefix='pb-performance-') as directory:
            binary=Path(directory)/'policy-test'
            subprocess.run(['c++','-std=c++17','-O1','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie',str(source),
                '-ldl','-pthread','-o',str(binary)],check=True)
            subprocess.run([str(binary)],check=True,timeout=30,
                env=dict(os.environ,ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',
                    UBSAN_OPTIONS='halt_on_error=1'))

if __name__=='__main__':unittest.main()
