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
"""Actual first-SKU collector through an unconfirmed install; no real ADB."""
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from remote_shell_fixture import legacy_transport
from launch_archive_fixture import seal_launch_fixture


class InstallCleanupTests(unittest.TestCase):
    def test_timeout_still_uninstalls_but_does_not_claim_restoration(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);archive=root/'fixture.amr';archive.write_bytes(b'not installed')
            (root/'package-receipt.json').write_text(json.dumps(dict(appid='8001237796221269',
                archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),gpu_mode='off',
                diagnostic_capture=True,test_url='')))
            seal_launch_fixture(archive,json.loads((root/'package-receipt.json').read_text()))
            commands=[]
            def device(command,**kwargs):
                self.assertEqual(command[:3],['adb','-s','fixture'])
                self.assertEqual(command[3],'shell')
                text=command[4];commands.append(text)
                if text.startswith('miniapp_cli install '):
                    self.assertEqual(kwargs['timeout'],180)
                    raise subprocess.TimeoutExpired(command,kwargs['timeout'])
                if text=='uname -m':return 'aarch64'
                if text=='hostname':return 'YoudaoDictionaryPen-fixture'
                if text=='pidof miniapp':return '42'
                if text.startswith('pidof ') or text.startswith('grep -E '):return ''
                if text.startswith('if [ -e '):return 'free'
                if text.endswith('echo fresh'):return 'fresh'
                if text.endswith('echo absent'):return 'absent'
                if text=="awk '{print $22}' /proc/42/stat":return '99'
                if text=='cat /etc/miniapp/resources/cfg.json':
                    return json.dumps(dict(screen=dict(width=960,height=266,direction=270),
                        device=dict(tp='/dev/input/by-path/hyn_ts')))
                if text=='cat /etc/miniapp/resources/local_packages.json':
                    return json.dumps(dict(PackageList=[dict(id='8080222437664451',Category='HOME',SystemApp=True)]))
                if text.startswith(('mkdir -m 700 /userdisk/pen-native-session-',
                                    'rm -rf /userdisk/pen-native-session-')):return ''
                if text in ('miniapp_cli start 8080222437664451 index','miniapp_cli uninstall 8001237796221269'):return '{"ret": 0}'
                if text=='cat /sys/kernel/debug/dri/0/state':return 'fixture state'
                if text=='cat /proc/sys/kernel/tainted':return '0'
                self.fail('Unexpected device command: '+text)
            @legacy_transport
            def adb(command,**kwargs):
                self.assertEqual(command[:3],['adb','-s','fixture'])
                if command[3]=='push':return ''
                return device(command,**kwargs)
            argv=['trial','--serial','fixture','--archive',str(archive),'--output',str(root/'out'),'--rounds','1']
            with patch.object(sys,'argv',argv),patch('subprocess.check_output',side_effect=adb), \
                    patch('subprocess.run',return_value=subprocess.CompletedProcess([],0)), \
                    patch('miniapp_rotation_trial.verify_capture_tool',return_value={'sha256':'fixture'}):
                with self.assertRaisesRegex(AssertionError,'Resource cleanup incomplete'):
                    runpy.run_path(str(Path(__file__).with_name('miniapp_session_trial.py')),run_name='__main__')
            result=json.loads((root/'out/receipt.json').read_text())
            self.assertEqual(result['outcome'],'failed');self.assertFalse(result['restored'])
            self.assertEqual(result['device'],dict(serial='fixture',architecture='aarch64',
                hostname='YoudaoDictionaryPen-fixture',screen=dict(width=960,height=266,direction=270),
                touch_device='/dev/input/by-path/hyn_ts'))
            self.assertTrue(result['test_package_absent']);self.assertIn('timed out',result['error'])
            self.assertNotIn('install_response_confirmed',result)
            self.assertEqual(commands.count('miniapp_cli uninstall 8001237796221269'),1)
            self.assertEqual(result['kernel_taint_before'],'0')
            self.assertTrue(result['kernel_health_unchanged'])
            self.assertEqual(commands.count('cat /proc/sys/kernel/tainted'),2)
            self.assertGreater(commands.index('cat /proc/sys/kernel/tainted'),commands.index('cat /etc/miniapp/resources/local_packages.json'))

    def test_capture_build_mismatch_is_rejected_before_device_mutation(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);archive=root/'fixture.amr';archive.write_bytes(b'preflight only')
            (root/'package-receipt.json').write_text(json.dumps(dict(appid='8001237796221269',
                archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),gpu_mode='off',
                diagnostic_capture=True,test_url='')))
            seal_launch_fixture(archive,json.loads((root/'package-receipt.json').read_text()))
            reads=[]
            @legacy_transport
            def adb(command,**_):
                self.assertEqual(command[:4],['adb','-s','fixture','shell']);text=command[4];reads.append(text)
                if text=='uname -m':return 'aarch64'
                if text=='hostname':return 'YoudaoDictionaryPen-fixture'
                if text.startswith('pidof pen_browser '):return ''
                if text.startswith('if [ -e '):return 'free'
                if text.endswith('echo fresh'):return 'fresh'
                if text=='pidof miniapp':return '42'
                if text=="awk '{print $22}' /proc/42/stat":return '99'
                if text=='cat /etc/miniapp/resources/cfg.json':
                    return json.dumps(dict(screen=dict(width=960,height=266,direction=270),device=dict(tp='/dev/input/by-path/hyn_ts')))
                if text=='cat /etc/miniapp/resources/local_packages.json':
                    return json.dumps(dict(PackageList=[dict(id='8080222437664451',Category='HOME',SystemApp=True)]))
                if text=='cat /proc/sys/kernel/tainted':return '0'
                self.fail('Unexpected device operation: '+text)
            argv=['trial','--serial','fixture','--archive',str(archive),'--output',str(root/'out'),
                '--rounds','1','--capture-tool',str(root/'wrong-capture')]
            with patch.object(sys,'argv',argv),patch('subprocess.check_output',side_effect=adb), \
                    patch('subprocess.run') as run,patch('miniapp_rotation_trial.verify_capture_tool',side_effect=AssertionError('Bound capture mismatch')) as gate:
                with self.assertRaisesRegex(AssertionError,'Bound capture mismatch'):
                    runpy.run_path(str(Path(__file__).with_name('miniapp_session_trial.py')),run_name='__main__')
            gate.assert_called_once();run.assert_not_called()
            self.assertEqual(gate.call_args.args[2],root/'wrong-capture')
            self.assertFalse(any(word in text for text in reads for word in ('install ','start ','mkdir ','chmod ','rm ','kill ')))

    def test_other_sku_is_rejected_before_installation(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);archive=root/'fixture.amr';archive.write_bytes(b'not installed')
            (root/'package-receipt.json').write_text(json.dumps(dict(appid='8001237796221269',
                archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),gpu_mode='off',
                diagnostic_capture=True,test_url='')))
            seal_launch_fixture(archive,json.loads((root/'package-receipt.json').read_text()))
            commands=[]
            @legacy_transport
            def adb(command,**kwargs):
                self.assertEqual(command[:4],['adb','-s','other-sku','shell'])
                text=command[4];commands.append(text)
                if text=='uname -m':return 'aarch64'
                if text=='hostname':return 'YoudaoDictionaryPen-other'
                if text.startswith('pidof pen_browser '):return ''
                if text.startswith('if [ -e '):return 'free'
                if text.endswith('echo fresh'):return 'fresh'
                if text=='pidof miniapp':return '42'
                if text=="awk '{print $22}' /proc/42/stat":return '99'
                if text=='cat /etc/miniapp/resources/cfg.json':
                    return json.dumps(dict(screen=dict(width=568,height=1210,direction=180),
                        device=dict(tp='/dev/input/by-path/hyn_ts')))
                self.fail('Unexpected device command: '+text)
            argv=['trial','--serial','other-sku','--archive',str(archive),
                  '--output',str(root/'out'),'--rounds','1']
            with patch.object(sys,'argv',argv),patch('subprocess.check_output',side_effect=adb), \
                    patch('subprocess.run',return_value=subprocess.CompletedProcess([],0)):
                with self.assertRaisesRegex(AssertionError,'Other SKU needs separate geometry acceptance'):
                    runpy.run_path(str(Path(__file__).with_name('miniapp_session_trial.py')),run_name='__main__')
            self.assertFalse((root/'out/receipt.json').exists())
            self.assertFalse(any(operation in text for text in commands
                for operation in ('install ','start ','rm ','kill ','mkdir ')))

    def test_registered_id_without_package_or_database_cannot_be_replaced(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);archive=root/'fixture.amr';archive.write_bytes(b'not installed')
            (root/'package-receipt.json').write_text(json.dumps(dict(appid='8001237796221269',
                archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),gpu_mode='off',
                diagnostic_capture=True,test_url='')))
            seal_launch_fixture(archive,json.loads((root/'package-receipt.json').read_text()))
            commands=[]
            @legacy_transport
            def device(command,**kwargs):
                self.assertEqual(command[:4],['adb','-s','fixture','shell'])
                text=command[4];commands.append(text)
                if text=='uname -m':return 'aarch64'
                if text=='hostname':return 'YoudaoDictionaryPen-fixture'
                if text.startswith('pidof pen_browser '):return ''
                if text.startswith('if [ -e '):return 'free'
                if text.endswith('echo fresh'):return 'fresh'
                if text=='pidof miniapp':return '42'
                if text=="awk '{print $22}' /proc/42/stat":return '99'
                if text=='cat /etc/miniapp/resources/cfg.json':
                    return json.dumps(dict(screen=dict(width=960,height=266,direction=270),
                        device=dict(tp='/dev/input/by-path/hyn_ts')))
                if text=='cat /etc/miniapp/resources/local_packages.json':
                    return json.dumps(dict(PackageList=[dict(id='8080222437664451',Category='HOME',SystemApp=True),
                        dict(id=8001237796221269,Category='APP')]))
                self.fail('Unexpected device command: '+text)
            argv=['trial','--serial','fixture','--archive',str(archive),'--output',str(root/'out'),'--rounds','1']
            with patch.object(sys,'argv',argv),patch('subprocess.check_output',side_effect=device), \
                    patch('subprocess.run') as run:
                with self.assertRaisesRegex(AssertionError,'Test app ID already registered'):
                    runpy.run_path(str(Path(__file__).with_name('miniapp_session_trial.py')),run_name='__main__')
                run.assert_not_called()
            self.assertFalse(any(word in text for text in commands
                for word in ('install ','start ','rm ','kill ','mkdir ','chmod ','push ')))


if __name__=='__main__':unittest.main()
