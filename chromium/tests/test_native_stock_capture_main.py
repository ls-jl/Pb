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
"""Execute production-controller blocks; never perform device or media IO."""
import ast
import json
from pathlib import Path
import shlex
from types import SimpleNamespace
import unittest
from unittest.mock import Mock,patch

import device_privacy_fixture
from capture_trial_profile import capture_trial_profile
from native_capture_av_checks import control_center_command
from native_stock_capture_checks import validate_raw_command

SOURCE=Path(__file__).with_name('miniapp_rotation_trial.py')


class ActualMainCaptureTests(unittest.TestCase):
    def setUp(self):
        self.tree=ast.parse(SOURCE.read_text())

    def test_actual_fixture_branch_preserves_all_four_av_files_after_native_default(self):
        branch=next(n for n in ast.walk(self.tree) if isinstance(n,ast.If) and
            'y07_loopback' in ast.unparse(n.test) and any(isinstance(x,ast.ImportFrom) and
                x.module=='device_privacy_fixture' for x in n.body))
        code=compile(ast.fix_missing_locations(ast.Module(body=[branch],type_ignores=[])),str(SOURCE),'exec')
        for enabled in (False,True):
            args=SimpleNamespace(**{key:False for key in ('stock_gpu_owner','capture_frame_actions',
                'display_power_actions','input_resync_actions','host_scene_actions','performance_actions',
                'performance_webgl','gpu_process_loss_actions','gpu_frame_integrity_actions',
                'gpu_kernel_reset_actions','gpu_fault_actions','browser_pm_mode','stats_iterator_kind')})
            args.system_av_actions=enabled;args.serial='MEA2300009007113'
            args.fixture_directory=Path('/not-read/fixtures');args.output=Path('/not-created/output')
            instance=Mock();instance.start.return_value={'started':True}
            context=dict(args=args,y07_loopback=False,chrome_loopback=False,native_owned=True,
                media_loopback=None,soak=False,adb=Mock(),shell=Mock(),remote='/owned',evidence={})
            with patch.object(device_privacy_fixture,'DevicePrivacyFixture',return_value=instance) as factory:
                exec(code,context)
            expected=('rotation-seat.html','rotation-webgl.js')+(
                ('capture-av.html','capture-encode.js') if enabled else ())
            self.assertEqual(factory.call_args.args[6],expected)
            instance.start.assert_called_once_with()

    def injector(self,opened,*,gate='1',contacts=0,birth='84',session='a'*32,resources=None):
        method=next(n for n in ast.walk(self.tree) if isinstance(n,ast.FunctionDef) and n.name=='av_inject')
        outer=ast.FunctionDef(name='factory',args=ast.arguments(posonlyargs=[],args=[],kwonlyargs=[],
            kw_defaults=[],defaults=[]),body=[ast.Assign(targets=[ast.Name(id='system_open',ctx=ast.Store())],
            value=ast.Constant(opened)),method,ast.Return(value=ast.Name(id='av_inject',ctx=ast.Load()))],decorator_list=[])
        calls=[];profile=capture_trial_profile('y02')
        def shell(command):
            if command=='pidof miniapp':return '216'
            if command=="awk '{print $22}' /proc/216/stat":return birth
            if command=='cat /work/browser-session':return session
            if command=='cat /work/input-enabled':return gate
            if command=='/owned/inject /dev/input/touch info':return json.dumps({'active_contacts':contacts})
            calls.append(command);return ''
        sampler=Mock(side_effect=resources) if isinstance(resources,BaseException) else Mock(return_value=resources or {
            'system':{'MemAvailable':200*1024},'pss_kb':300*1024,'swap_pss_kb':0})
        context=dict(shell=shell,miniapp='216',birth='84',WORK='/work',RUNTIME='/runtime',
            current={'session':'a'*32},q=shlex.quote,validate_raw_command=validate_raw_command,
            capture_profile=profile,json=json,remote='/owned',touch_device='/dev/input/touch',
            sample_processes=sampler,row={'system_av_resources':[]},time=SimpleNamespace(sleep=Mock()))
        # Keep the real controller's injector basename, not a relaxed command matcher.
        actual_shell=context['shell']
        def renamed(command):return actual_shell(command.replace('/owned/touch-injector','/owned/inject'))
        context['shell']=renamed
        exec(compile(ast.fix_missing_locations(ast.Module(body=[outer],type_ignores=[])),str(SOURCE),'exec'),context)
        return context['factory'](),calls,sampler,profile

    def test_exact_owned_close_survives_pressure_or_sampler_failure(self):
        actor,calls,sampler,profile=self.injector(True,gate='0',resources=RuntimeError('Sampler unavailable'))
        command=control_center_command(profile,False);actor(command)
        self.assertEqual(calls,['/owned/inject /dev/input/touch '+command])
        sampler.assert_not_called()

    def test_close_exception_never_bypasses_identity_contacts_or_command(self):
        for change in ({'contacts':1},{'birth':'85'},{'session':'b'*32}):
            actor,calls,sampler,profile=self.injector(True,gate='0',**change)
            with self.assertRaises(AssertionError):actor(control_center_command(profile,False))
            self.assertEqual(calls,[]);sampler.assert_not_called()
        for command in ('tap 100 200','drag 278 467 100 467 12 500; true','drag 1 467 190 467 12 500'):
            actor,calls,sampler,_=self.injector(True,gate='0')
            with self.assertRaises(AssertionError):actor(command)
            self.assertEqual(calls,[]);sampler.assert_not_called()

    def test_normal_tap_and_open_keep_authority_and_memory_limits(self):
        for gate,resources in (('0',None),('1',{'system':{'MemAvailable':79*1024},'pss_kb':1,'swap_pss_kb':0}),
                ('1',{'system':{'MemAvailable':200*1024},'pss_kb':640*1024,'swap_pss_kb':1})):
            for command in ('tap 100 200','drag 1 467 190 467 12 500'):
                actor,calls,_,_=self.injector(False,gate=gate,resources=resources)
                with self.assertRaises(AssertionError):actor(command)
                self.assertEqual(calls,[])


if __name__=='__main__':unittest.main()
