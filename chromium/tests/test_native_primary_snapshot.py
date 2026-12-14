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
import copy
import json
import unittest
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import Mock, patch
from native_primary_snapshot import primary_binding, result_marker, snapshot


class SnapshotTests(unittest.TestCase):
    def test_busy_snapshot_is_bounded_and_preserves_refusal_reasons(self):
        state='''plane[54]: Esmart0-win0
 crtc=video_port0
 fb=127
 allocated by = miniapp
 format=AR24 little-endian (0x34325241)
 modifier=0x0
 size=568x1210
 pitch[0]=2304
 offset[0]=0
 crtc-pos=568x1210+0+0
 rotation=1
'''
        refusal=json.dumps(dict(primary_snapshot=False,status=75,stage='binding-changed'))+'\nPRIMARY_STATUS:75'
        shell=Mock(side_effect=lambda command,**kwargs:state if command.startswith('cat ') else refusal)
        adb=Mock();verify=Mock()
        with patch.dict(sys.modules,{'PIL':SimpleNamespace(Image=object())}), patch('native_primary_snapshot.time.sleep') as sleep:
            with self.assertRaisesRegex(AssertionError,'binding-changed'):
                snapshot(shell,adb,'/owned/helper','/owned/runtime','/owned/tmp',Path('/owned/out.png'),verify)
            self.assertEqual(sleep.call_count,10)
            self.assertEqual(len({call.args[0] for call in sleep.call_args_list}),10)
        self.assertEqual(verify.call_count,20);adb.assert_not_called()

    def test_owner_geometry_and_format_are_required(self):
        raw = '''plane[54]: Esmart0-win0
 crtc=video_port0
 fb=127
 allocated by = miniapp
 format=AR24 little-endian (0x34325241)
 modifier=0x0
 size=568x1210
 pitch[0]=2304
 offset[0]=0
 crtc-pos=568x1210+0+0
 rotation=1
plane[75]: other
 fb=0
'''
        self.assertEqual(primary_binding(raw), 127)
        for old, new in [('miniapp', 'pen_browser'), ('54', '75'), ('AR24', 'XR24'),
                         ('modifier=0x0', 'modifier=0x1'), ('fb=127', 'fb=0'),
                         ('568x1210+0+0', '568x1210+0+107'), ('pitch[0]=2304','pitch[0]=23040')]:
            with self.assertRaises(AssertionError): primary_binding(raw.replace(old, new))

    def test_remote_exit_code_is_not_adb_exit_code(self):
        row = dict(primary_snapshot=True, plane=54, crtc=68, fb=127, width=568, height=1210,
                   stable_samples=2, read_sync=True, not_a_lease=True)
        def result(value, code=0): return json.dumps(value) + '\nPRIMARY_STATUS:' + str(code)
        self.assertEqual(result_marker(result(row)), row)
        self.assertIsNone(result_marker(result(dict(primary_snapshot=False, status=75), 75)))
        for raw in [result(row, 124), result(row, 1), json.dumps(row), result(row) + '\nnoise',
                    json.dumps(row) + '\n' + result(row), result(dict(primary_snapshot=False), 75)]:
            with self.assertRaises(AssertionError): result_marker(raw)
        for key in row:
            changed = copy.deepcopy(row); changed.pop(key)
            with self.assertRaises(AssertionError): result_marker(result(changed))


if __name__ == '__main__': unittest.main()
