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
"""Run actual tab query/redaction helpers with explicit Chromium boundaries."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[4]


def method(source, signature):
    start = source.index(signature)
    end = source.index('{', start) + 1
    depth = 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start:end]


def query_fixture():
    api = ROOT / 'chromium/embedder/pen_extensions_tab_api.cc'
    source = api.read_text()
    header = api.with_suffix('.h').read_text()
    code = Path(__file__).with_name('tab_query_fixture.cc').read_text()
    snapshot = method(header, 'struct ExtensionTabSnapshot {')
    # Instrument the actual ordered index, without a separate model of lookups.
    code = code.replace('PRODUCTION_SNAPSHOT', snapshot.replace('std::less<>', 'CountingLess'))
    code = code.replace('PRODUCTION_QUERY', source[source.index('const api::tabs::Tab* FindTab('):
                                                   source.index('class TabFunction final')])
    start = source.index('struct TabEvent {')
    return code.replace('PRODUCTION_EVENTS', source[start:source.index('}  // namespace', start)])


class TabQuery(unittest.TestCase):
    def test_actual_queries_and_reply_event_redaction(self):
        code = query_fixture()
        with tempfile.TemporaryDirectory(prefix='pen-tab-query-') as temporary:
            path = Path(temporary) / 'test.cc'
            binary = path.with_suffix('')
            path.write_text(code)
            subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra',
                            '-Werror', '-fsanitize=address,undefined', '-fno-pie',
                            '-no-pie', str(path), '-o', str(binary)], check=True, timeout=60)
            subprocess.run([str(binary)], check=True, timeout=10,
                           env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',
                                    UBSAN_OPTIONS='halt_on_error=1'))


if __name__ == '__main__':
    unittest.main()
