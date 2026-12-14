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
"""Run real Tabs API parsing, scope, query and completion methods with host stubs.

This exercises the bridge and native Window together, not generated Chromium
schema decoding, ExtensionFunction framework, rendering or rebuilt binaries.
"""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_tab_query import method
from test_tab_window import EMBEDDER, fixture_code


class TabFunction(unittest.TestCase):
    def test_actual_api_many_tabs_dedup_permissions_and_stale_completion(self):
        code = fixture_code() + Path(__file__).with_name('tab_function_fixture.cc').read_text()
        source = (EMBEDDER / 'pen_extensions_tab_api.cc').read_text()
        for name, signature in {
            'RUN': 'ExtensionFunction::ResponseAction TabFunction::Run(',
            'SCOPE_VALID': 'bool TabFunction::ScopeValid(',
            'CAN_CONTINUE': 'bool TabFunction::CanContinue(',
            'COMPLETED': 'void TabFunction::Completed(',
        }.items():
            code = code.replace('PRODUCTION_' + name, method(source, signature))
        with tempfile.TemporaryDirectory(prefix='pen-tab-function-') as temporary:
            path = Path(temporary) / 'test.cc'
            binary = path.with_suffix('')
            path.write_text(code)
            subprocess.run(['c++', '-std=c++23', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                            '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
                            '-I' + str(EMBEDDER), str(path), str(EMBEDDER / 'pen_tab_departure.cc'),
                            '-o', str(binary)], check=True, timeout=60)
            subprocess.run([str(binary)], check=True, timeout=10,
                           env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',
                                    UBSAN_OPTIONS='halt_on_error=1'))


if __name__ == '__main__':
    unittest.main()
