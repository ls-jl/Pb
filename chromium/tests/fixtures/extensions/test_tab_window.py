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
"""Execute production extension-tab Window methods under ASan/UBSan.

Views, WebContents, registry and final lifecycle mutation are host boundaries.
The production command/snapshot/completion methods and TabDeparture run directly;
this does not certify Chromium binaries, native UI, persistence or devices.
"""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_tab_query import ROOT, method, query_fixture

EMBEDDER = ROOT / 'chromium/embedder'


def fixture_code():
    query = query_fixture().split('int main() {')[0]
    code = query + Path(__file__).with_name('tab_window_fixture.cc').read_text().split('int main(int argc,')[0]
    header = (EMBEDDER / 'pen_extensions_tab_api.h').read_text()
    types = header[header.index('struct ExtensionTabCaller {'):header.index('struct ExtensionTabSnapshot {')]
    types = types.replace('base::RepeatingCallback<bool()>', 'base::Callback<bool()>')
    code = code.replace('PRODUCTION_COMMAND_TYPES', types)
    api = (EMBEDDER / 'pen_extensions_tab_api.cc').read_text()
    code = code.replace('PRODUCTION_DISPATCH_EVENTS', method(api, 'void DispatchExtensionTabEvents('))
    source = (EMBEDDER / 'pen_window_extension_tabs.cc').read_text()
    # Include every production definition, including the actual completion
    # class, rather than recreating its admission or stale-caller guards.
    code = code.replace('PRODUCTION_WINDOW_SOURCE', source[source.index('namespace pen {'):])
    return code


class TabWindow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        main = Path(__file__).with_name('tab_window_fixture.cc').read_text()
        code = fixture_code() + main[main.index('int main(int argc,'):]
        cls.temporary = tempfile.TemporaryDirectory(prefix='pen-tab-window-')
        cls.addClassCleanup(cls.temporary.cleanup)
        path = Path(cls.temporary.name) / 'test.cc'
        cls.binary = path.with_suffix('')
        path.write_text(code)
        subprocess.run(['c++', '-std=c++23', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                        '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
                        '-I' + str(EMBEDDER), str(path), str(EMBEDDER / 'pen_tab_departure.cc'),
                        '-o', str(cls.binary)], check=True, timeout=60)

    def observe(self, scenario):
        subprocess.run([str(self.binary), scenario], check=True, timeout=10,
                       env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',
                                UBSAN_OPTIONS='halt_on_error=1'))

    def test_create_snapshot_and_bulk_remove_at_least_sixteen(self):
        self.observe('many')

    def test_snapshot_cleanup_and_dispatch_comparisons(self):
        self.observe('comparisons')

    def test_listener_baseline_reentrancy_and_lazy_permissions(self):
        self.observe('events')

    def test_bulk_remove_rechecks_completion_across_beforeunload(self):
        self.observe('remove_beforeunload')

    def test_bulk_remove_preserves_order_and_replies_once_for_500(self):
        self.observe('remove_cursor')

    def test_id_and_reserved_popup_boundaries(self):
        self.observe('ids')

    def test_create_rejects_stale_caller_permissions_and_ids(self):
        self.observe('stale_create')

    def test_remove_rejects_stale_caller_and_permissions(self):
        self.observe('stale_remove')

    def test_beforeunload_cancel_and_destroy_reply_once(self):
        self.observe('cancel')

    def test_invalid_remove_and_initial_caller_fail_without_mutation(self):
        self.observe('invalid_remove')


if __name__ == '__main__':
    unittest.main()
