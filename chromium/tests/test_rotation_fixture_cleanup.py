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
"""Exercise actual cleanup with uncertain install and an unclosed owned server."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import miniapp_rotation_trial as trial
from remote_shell_fixture import legacy_transport
from test_ordinary_package_trial import write_preflight_archive


class FixtureCleanupTests(unittest.TestCase):
    def test_live_fixture_directory_is_retained_and_restore_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);archive=write_preflight_archive(root)
            path=root/'package-receipt.json';receipt=json.loads(path.read_text())
            receipt.update(diagnostics=True,diagnostic_capture=True,
                test_url='http://127.0.0.1:49153/rotation-seat.html?performance=1&duration=20000&heavy=1')
            path.write_text(json.dumps(receipt));commands=[]
            @legacy_transport
            def adb(command,**kwargs):
                self.assertEqual(command[:3],['adb','-s','fixture'])
                if command[3]=='push':return ''
                self.assertEqual(command[3],'shell');text=command[4];commands.append(text)
                if text=='uname -m':return 'aarch64'
                if text=='hostname':return 'YoudaoDictionaryPen-fixture'
                if text=='pidof miniapp':return '42'
                if text.startswith('pidof ') or text.startswith('grep -E '):return ''
                if text.endswith('echo free'):return 'free'
                if text.endswith('echo fresh'):return 'fresh'
                if text.endswith('echo absent'):return 'absent'
                if text=='cat /etc/miniapp/resources/cfg.json':
                    return json.dumps(dict(screen=dict(width=568,height=1210,direction=180,
                        tp_direction=180,tp_xoffset=0,tp_yoffset=0),device=dict(tp='/dev/input/by-path/hyn_ts')))
                if text=='cat /etc/miniapp/resources/local_packages.json':
                    return json.dumps(dict(PackageList=[dict(Category='HOME',SystemApp=True,id='8080222437664451')]))
                if text=="awk '{print $22}' /proc/42/stat":return '99'
                if text=='cat /proc/sys/kernel/tainted':return '0'
                if text.startswith('test -d /tmp -a -x /tmp') and 'PEN_CRASH_COUNTER=' in text:return 'PEN_CRASH_COUNTER=0'
                if text.startswith('mkdir -m 700 /userdisk/pen-rotation-'):return ''
                if text.startswith('miniapp_cli install '):raise subprocess.TimeoutExpired(command,kwargs['timeout'])
                if text.startswith('cat ') and ('/capture-endpoint' in text or '/browser.pid' in text):return ''
                if text in ('miniapp_cli start 8080222437664451 index','miniapp_cli uninstall 8001237796221269'):return '{"ret": 0}'
                self.fail('Unexpected device operation: '+text)
            fixture=SimpleNamespace(start=lambda:dict(pid='77',birth='88'),close=lambda:(_ for _ in ()).throw(RuntimeError('fixture still alive')))
            argv=['trial','--serial','fixture','--archive',str(archive),'--output',str(root/'out'),
                '--device-profile','y07','--fixture-directory',str(Path(__file__).with_name('fixtures')),
                '--performance-actions','--performance-heavy']
            with patch.object(sys,'argv',argv),patch('miniapp_rotation_trial.subprocess.check_output',side_effect=adb), \
                    patch('miniapp_rotation_trial.verify_capture_tool',return_value=dict(sha256='0'*64)), \
                    patch('miniapp_rotation_trial.subprocess.run',return_value=subprocess.CompletedProcess([],0)), \
                    patch('device_privacy_fixture.DevicePrivacyFixture',return_value=fixture), \
                    patch.dict(sys.modules,{'PIL':SimpleNamespace(Image=object())}):
                with self.assertRaisesRegex(AssertionError,'Cleanup incomplete'):trial.main()
            value=json.loads((root/'out/receipt.json').read_text())
            progress=json.loads((root/'out/trial-progress.json').read_text())
            self.assertEqual(progress['outcome'],'failed')
            self.assertTrue(progress['cleanup_pending']);self.assertFalse(progress['restored'])
            self.assertFalse(value['restored']);self.assertEqual(value['loopback_fixture_error'],'fixture still alive')
            self.assertEqual(commands.count('miniapp_cli uninstall 8001237796221269'),1)
            self.assertFalse(any(command.startswith('rm ') for command in commands))


if __name__=='__main__':unittest.main()
