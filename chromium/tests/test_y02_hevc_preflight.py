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
"""Execute the actual collector's Y02 refusal rules before artifacts/device IO."""
from pathlib import Path
import ast
import json
import runpy
import shlex
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from native_process_sample import stat_identity
from capture_trial_profile import capture_trial_profile

SCRIPT=Path(__file__).with_name('miniapp_session_trial.py')


class Y02PlaybackPreflight(unittest.TestCase):
    def invoke(self,serial='MEA2300009007113',omit=(),extra=(),expected='ARTIFACT_SENTINEL'):
        flags=['--hevc-actions','--touch-actions','--require-orderly-stop']
        argv=[str(SCRIPT),'--serial',serial,'--archive','never-read.amr','--output','never-created',
            '--device-profile','y02','--rounds','1','--media-fixture-directory','unused']
        argv += [flag for flag in flags if flag not in omit]+list(extra)
        with patch.object(sys,'argv',argv),patch.object(Path,'read_text',side_effect=AssertionError('ARTIFACT_SENTINEL')) as artifact,\
                patch('subprocess.check_output') as device,patch.object(Path,'mkdir') as mutation:
            with self.assertRaisesRegex(AssertionError,expected):runpy.run_path(str(SCRIPT),run_name='__main__')
            device.assert_not_called();mutation.assert_not_called()
            self.assertEqual(artifact.call_count,int(expected=='ARTIFACT_SENTINEL'))

    def test_exact_measured_decode_case_reaches_artifact_validation(self):self.invoke()

    def test_phone_and_other_pen_are_refused_before_reading_artifacts(self):
        for serial in ('phone','MEB0400008900794','7G12000010905426'):
            with self.subTest(serial=serial):self.invoke(serial=serial,expected='recorded physical serial')

    def test_other_actions_modes_and_missing_guards_are_not_promoted(self):
        for flag in ('--hevc-actions','--touch-actions','--require-orderly-stop'):
            with self.subTest(omit=flag):self.invoke(omit=(flag,),expected='isolated CPU/VPU')
        for extra in (('--rounds','2'),('--gpu-actions',),('--hevc-rtc-host-tools','unused')):
            with self.subTest(extra=extra):self.invoke(extra=extra,expected='isolated CPU/VPU')

    def test_only_measured_system_av_is_admitted_beside_playback(self):
        extra=('--capture-av-actions','--capture-source','system')
        self.invoke(omit=('--hevc-actions',),extra=extra)
        for additional in (('--capture-source','diagnostic'),('--capture-encode-actions',),
                ('--capture-frame-actions',),('--capture-gpu-actions',),('--capture-host-diagnostics',),
                ('--capture-native-tests-dir','unused')):
            with self.subTest(additional=additional):
                self.invoke(omit=('--hevc-actions',),extra=extra+additional,expected='isolated CPU/VPU')

    def test_real_tap_guard_rejects_wrong_owner_device_or_another_contact(self):
        tree=ast.parse(SCRIPT.read_text())
        method=next(node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name=='inject')
        code=compile(ast.Module(body=[method],type_ignores=[]),'<actual playback input>','exec')
        for fault in (None,'session','exe','birth','paused','name','range','contact','drag'):
            calls=[];writes=[]
            def shell(command):
                calls.append(command)
                if command=='cat /work/browser-session':return ('b' if fault=='session' else 'a')*32
                if command=='readlink /proc/42/exe':return '/foreign' if fault=='exe' else '/pkg/a/assets/browser-runtime/browser-supervisor'
                if command=='cat /proc/42/stat':
                    fields=['T' if fault=='paused' else 'S']+['0']*19;fields[19]='100' if fault=='birth' else '99'
                    return '42 (browser-supervisor) '+' '.join(fields)
                if command.endswith(' info'):
                    return json.dumps(dict(name='hyn_ts' if fault=='name' else 'sitronix_ts_spi',
                        x_min=0,x_max=280 if fault=='range' else 279,y_min=0,y_max=935,slots=2,active_contacts=int(fault=='contact')))
                writes.append(command);return ''
            context=dict(args=SimpleNamespace(capture_device_profile='y02',capture_av_actions=False),shell=shell,q=shlex.quote,
                WORK='/work',PKG='/pkg',session='a'*32,identity=dict(pid='42',starttime='99'),
                stat_identity=stat_identity,json=json,remote='/owned',touch_device='/dev/input/by-path/sitronix_ts_spi',
                evidence={},time=SimpleNamespace(sleep=lambda _:None))
            exec(code,context)
            with self.subTest(fault=fault):
                if fault:
                    with self.assertRaises(AssertionError):context['inject']('drag 1 2 3 4' if fault=='drag' else 'tap 100 200')
                    self.assertEqual(writes,[])
                else:
                    context['inject']('tap 100 200')
                    self.assertEqual(writes,['/owned/touch-injector /dev/input/by-path/sitronix_ts_spi tap 100 200'])
                    writes.clear()
                    context['args'].capture_av_actions=True
                    context['capture_profile']=capture_trial_profile('y02')
                    for command in ('drag 1 467 190 467 12 500','drag 278 467 100 467 12 500'):
                        context['inject'](command)
                    self.assertEqual(len(writes),2)
                    for command in ('swipe 1 467 190 467 12 500','drag 1 467 190 467 32 500',
                            'drag 1 467 190 467 12 500; reboot','drag 0 0 100 100 12 500'):
                        with self.assertRaises(AssertionError):context['inject'](command)
                    self.assertEqual(len(writes),2)


if __name__=='__main__':unittest.main()
