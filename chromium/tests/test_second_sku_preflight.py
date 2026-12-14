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
import json
import itertools
from pathlib import Path
import sys
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import second_sku_platform_trial as trial
from remote_shell_fixture import legacy_transport
from test_ordinary_package_trial import write_preflight_archive
from launch_archive_fixture import snapshot_project
import package_launch


class PreflightTests(unittest.TestCase):
    def test_media_fault_is_explicit_and_requires_its_fresh_fixture(self):
        base=['trial','--serial','7G12000010905426','--archive','/unused/test.amr','--injector','/unused/touch','--output','/unused/output']
        for extra in (['--gpu-loss-media','h264'],['--gpu-loss-media-fixture','/unused'],
                ['--gpu-loss-media','h264','--gpu-loss-media-fixture','/unused']):
            with self.subTest(extra=extra),patch.object(sys,'argv',base+extra),patch.object(trial.subprocess,'check_output') as device:
                with self.assertRaises(AssertionError):trial.main()
                device.assert_not_called()

    def test_gpu_loss_is_one_isolated_measured_gpu_trial(self):
        base=['trial','--serial','fixture','--archive','/unused/test.amr','--injector','/unused/touch',
              '--output','/unused/output','--gpu-loss-actions']
        for extra in ([],['--gpu-actions'],['--gpu-actions','--gpu-restart-actions'],
                ['--gpu-actions','--settings-actions'],['--gpu-actions','--textarea-actions']):
            with self.subTest(extra=extra),patch.object(sys,'argv',base+extra),patch.object(trial.subprocess,'check_output') as device:
                with self.assertRaises(AssertionError):trial.main()
                device.assert_not_called()

    def test_wake_and_renderer_collection_cannot_expand_the_trial_scope(self):
        base=['trial','--serial','fixture','--archive','/unused/test.amr','--injector','/unused/touch',
              '--output','/unused/output']
        for extra in (['--renderer-evidence'],['--wake-display'],
                ['--gpu-actions','--gpu-restart-actions','--wake-display']):
            with self.subTest(extra=extra),patch.object(sys,'argv',base+extra), \
                    patch.object(trial.subprocess,'check_output') as device:
                with self.assertRaises(AssertionError):trial.main()
                device.assert_not_called()

    def test_first_party_cookie_refuses_without_profile_before_device_access(self):
        base=['trial','--serial','fixture','--archive','/unused/test.amr','--injector','/unused/touch',
              '--output','/unused/output','--profile-first-party-cookie-actions']
        with patch.object(sys,'argv',base), \
                patch.dict(sys.modules,{'PIL':SimpleNamespace(Image=SimpleNamespace(__name__='PIL.Image'))}), \
                patch.object(trial.subprocess,'check_output') as device:
            with self.assertRaises(AssertionError):trial.main()
            device.assert_not_called()

    def test_gpu_restart_refuses_mixed_or_non_gpu_actions_before_device_access(self):
        base=['trial','--serial','fixture','--archive','/unused/test.amr','--injector','/unused/touch',
              '--output','/unused/output','--gpu-restart-actions']
        for extra in ([],['--gpu-actions','--settings-actions'],['--gpu-actions','--profile-actions'],
                      ['--gpu-actions','--textarea-actions'],['--gpu-actions','--host-scene-checks']):
            with self.subTest(extra=extra),patch.object(sys,'argv',base+extra), \
                    patch.dict(sys.modules,{'PIL':SimpleNamespace(Image=SimpleNamespace(__name__='PIL.Image'))}), \
                    patch.object(trial.subprocess,'check_output') as device:
                with self.assertRaises(AssertionError):trial.main()
                device.assert_not_called()

    def test_counter_absence_is_an_observation_but_errors_refuse_before_mutation(self):
        class Ready(Exception):pass
        cases=['PEN_CRASH_COUNTER_ABSENT','PEN_CRASH_COUNTER=0','PEN_CRASH_COUNTER=7','',
            'PEN_CRASH_COUNTER=not-an-integer','io-error']
        for gpu,counter in itertools.product((False,True),cases):
            with self.subTest(counter=counter,gpu=gpu),tempfile.TemporaryDirectory() as directory, \
                    patch.object(package_launch, 'PROJECT', snapshot_project(Path(directory)/'project')):
                root=Path(directory);archive=write_preflight_archive(root,gpu=gpu)
                path=root/'package-receipt.json';receipt=json.loads(path.read_text())
                receipt.update(diagnostics=True,diagnostic_capture=True,diagnostic_timeout_seconds=120,mpp_backend='direct',
                    test_url='http://127.0.0.1:49153/rotation-seat.html'+('?gpu=1' if gpu else ''))
                path.write_text(json.dumps(receipt));injector=root/'touch';injector.write_bytes(b'not executed')
                commands=[]
                @legacy_transport
                def device(command,**kwargs):
                    if command[3]=='forward':return ''
                    text=command[4];commands.append(text)
                    if text=='uname -m':return 'aarch64'
                    if text=='hostname':return 'YoudaoDictionaryPen-fixture'
                    if text=='pidof miniapp':return '273'
                    if text.startswith('pidof '):return ''
                    if text.endswith('echo free'):return 'free'
                    if text=='cat /etc/miniapp/resources/cfg.json':
                        return json.dumps(dict(screen=dict(width=568,height=1210,direction=180,
                            tp_direction=180,tp_xoffset=0,tp_yoffset=0),device=dict(tp='/dev/input/by-path/hyn_ts')))
                    if text=='cat /etc/miniapp/resources/local_packages.json':
                        return json.dumps(dict(PackageList=[dict(Category='HOME',SystemApp=True,id='8080222437664451')]))
                    if text.startswith('awk ') and text.endswith('/proc/273/stat'):return '89'
                    if 'PEN_CRASH_COUNTER' in text:
                        if counter=='io-error':raise subprocess.CalledProcessError(70,command)
                        return counter
                    if text=='cat /proc/sys/kernel/tainted':return '0'
                    if text.startswith("grep -E '^(bifrost_kbase|x7_gpu_dt_enable) '"):raise Ready()
                    self.fail('Unexpected device operation: '+text)
                argv=['trial','--serial','fixture','--archive',str(archive),'--injector',str(injector),'--output',str(root/'out')]
                if gpu:argv+=['--gpu-actions','--host-scene-checks']
                expected=Ready if counter in ('PEN_CRASH_COUNTER_ABSENT','PEN_CRASH_COUNTER=0','PEN_CRASH_COUNTER=7') else \
                    subprocess.CalledProcessError if counter=='io-error' else AssertionError
                with patch.object(sys,'argv',argv),patch.dict(sys.modules,{'PIL':SimpleNamespace(Image=SimpleNamespace(__name__='PIL.Image'))}), \
                        patch.object(trial.subprocess,'check_output',side_effect=device),patch.object(trial.subprocess,'run') as run:
                    with self.assertRaises(expected):trial.main()
                    run.assert_not_called()
                self.assertFalse((root/'out').exists())
                self.assertFalse(any(word in text for text in commands for word in ('install ','start ','push ','kill ','rm ')))

    def test_unverified_geometry_never_starts_an_editor_or_fixture(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);archive=write_preflight_archive(root)
            receipt_path=root/'package-receipt.json';receipt=json.loads(receipt_path.read_text())
            receipt.update(diagnostics=True,diagnostic_capture=True,diagnostic_timeout_seconds=120,
                test_url='http://127.0.0.1:49153/rotation-seat.html?ime=1&latin=1&iframe=1')
            receipt_path.write_text(json.dumps(receipt));injector=root/'touch';injector.write_bytes(b'not executed')
            commands=[]
            @legacy_transport
            def device(command,**kwargs):
                self.assertEqual(command[:3],['adb','-s','fixture'])
                self.assertEqual(command[3],'shell');text=command[4];commands.append(text)
                if text=='uname -m':return 'aarch64'
                if text=='hostname':return 'YoudaoDictionaryPen-fixture'
                if text.startswith('pidof '):return ''
                if text.endswith('echo free'):return 'free'
                if text=='cat /etc/miniapp/resources/cfg.json':
                    return json.dumps(dict(screen=dict(width=960,height=266,direction=270,
                        tp_direction=270,tp_xoffset=113,tp_yoffset=0)))
                if text=='cat /etc/miniapp/resources/local_packages.json':
                    return json.dumps(dict(PackageList=[dict(Category='HOME',SystemApp=True,id='8080222437664451')]))
                self.fail('Unexpected device operation: '+text)
            argv=['trial','--serial','fixture','--archive',str(archive),'--injector',str(injector),
                '--output',str(root/'out'),'--textarea-actions','--textarea-iframe']
            with patch.object(sys,'argv',argv),patch.dict(sys.modules,{'PIL':SimpleNamespace(Image=SimpleNamespace(__name__='PIL.Image'))}), \
                    patch.object(trial.subprocess,'check_output',side_effect=device),patch.object(trial.subprocess,'run') as run:
                with self.assertRaises(AssertionError):trial.main()
                run.assert_not_called()
            self.assertFalse((root/'out').exists())
            self.assertFalse(any(word in text for text in commands for word in ('install ','start ','capture ','push ','kill ','rm ')))

            # The new data path must retain the same early SKU guard, not
            # merely check geometry after installation or the first tap.
            reference=root/'reference';reference.mkdir()
            (reference/'receipt.json').write_text(json.dumps(dict(restored=True,
                language_toggle_probe=dict(original_key_pixels_restored=True))))
            for name in ('owned-keyboard.png','language-toggle.png'):(reference/name).write_bytes(b'not rendered')
            receipt.update(diagnostic_timeout_seconds=600,
                test_url='http://127.0.0.1:49153/data-seat.html?marker=base&extended=1')
            receipt_path.write_text(json.dumps(receipt));commands.clear()
            argv=['trial','--serial','fixture','--archive',str(archive),'--injector',str(injector),
                '--output',str(root/'profile-out'),'--profile-actions','--profile-language-reference',str(reference)]
            with patch.object(sys,'argv',argv),patch.dict(sys.modules,{'PIL':SimpleNamespace(Image=SimpleNamespace(__name__='PIL.Image'))}), \
                    patch.object(trial.subprocess,'check_output',side_effect=device),patch.object(trial.subprocess,'run') as run:
                with self.assertRaises(AssertionError):trial.main()
                run.assert_not_called()
            self.assertFalse((root/'profile-out').exists())
            self.assertFalse(any(word in text for text in commands for word in ('install ','start ','capture ','push ','kill ','rm ')))

            # The explicit network subtrial still must reject this non-Y07
            # geometry before creating a fixture or touching the application.
            receipt['test_url']+='&networkCookies=1';receipt_path.write_text(json.dumps(receipt));commands.clear()
            argv+=['--profile-first-party-cookie-actions']
            with patch.object(sys,'argv',argv),patch.dict(sys.modules,{'PIL':SimpleNamespace(Image=SimpleNamespace(__name__='PIL.Image'))}), \
                    patch.object(trial.subprocess,'check_output',side_effect=device),patch.object(trial.subprocess,'run') as run:
                with self.assertRaises(AssertionError):trial.main()
                run.assert_not_called()
            self.assertTrue(commands,'Valid network subtrial should reach the read-only SKU guard')
            self.assertFalse((root/'profile-out').exists())
            self.assertFalse(any(word in text for text in commands for word in ('install ','start ','capture ','push ','kill ','rm ')))

            for flag,query in ((False,True),(True,False)):
                receipt['test_url']='http://127.0.0.1:49153/data-seat.html?marker=base&extended=1'+('&networkCookies=1' if query else '')
                receipt_path.write_text(json.dumps(receipt));commands.clear()
                checked=argv[:-1]+(['--profile-first-party-cookie-actions'] if flag else [])
                with patch.object(sys,'argv',checked),patch.dict(sys.modules,{'PIL':SimpleNamespace(Image=SimpleNamespace(__name__='PIL.Image'))}), \
                        patch.object(trial.subprocess,'check_output') as early_device:
                    with self.assertRaises(AssertionError):trial.main()
                    early_device.assert_not_called()

    def test_mismatched_native_bridge_refused_before_device_access(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);archive=write_preflight_archive(root)
            receipt_path=root/'package-receipt.json';receipt=json.loads(receipt_path.read_text())
            receipt.update(diagnostics=True,diagnostic_capture=True,diagnostic_timeout_seconds=120,
                test_url='http://127.0.0.1:49153/rotation-seat.html?ime=1&latin=1&iframe=1',jsapi_sha256='f'*64)
            receipt_path.write_text(json.dumps(receipt))
            argv=['trial','--serial','fixture','--archive',str(archive),'--injector',str(root/'touch'),
                '--output',str(root/'out'),'--textarea-actions','--textarea-iframe']
            with patch.object(sys,'argv',argv),patch.dict(sys.modules,{'PIL':SimpleNamespace(Image=SimpleNamespace(__name__='PIL.Image'))}), \
                    patch.object(trial.subprocess,'check_output') as device:
                with self.assertRaisesRegex(ValueError,'unbound archived payload'):trial.main()
                device.assert_not_called()
            self.assertFalse((root/'out').exists())


if __name__=='__main__':unittest.main()
