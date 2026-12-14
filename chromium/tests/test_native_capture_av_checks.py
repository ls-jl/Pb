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
"""Exercise the actual AV actor's framework-gesture boundary without device IO."""
import ast
from dataclasses import replace
from pathlib import Path
import unittest
from capture_trial_profile import capture_trial_profile
from miniapp_rotation_trial import raw_point
from native_capture_av_checks import control_center_command


class CaptureCenterChecks(unittest.TestCase):
    def test_y02_uses_measured_framework_handle_not_portrait_or_audio_card(self):
        profile=capture_trial_profile('y02')
        self.assertEqual(control_center_command(profile,True),'drag 1 467 190 467 12 500')
        self.assertEqual(control_center_command(profile,False),'drag 278 467 100 467 12 500')
        for opened in (True,False):
            self.assertEqual(control_center_command(profile,opened),control_center_command(replace(profile,card=0),opened))

    def test_y07_keeps_existing_measured_swipe_when_audio_card_changes(self):
        profile=capture_trial_profile('y07')
        for opened,points in ((True,((284,5),(284,430))),(False,((284,1208),(284,400)))):
            numbers=[n for point in points for n in raw_point(*point,*profile.screen,profile.crop)]
            expected='swipe '+' '.join(map(str,numbers))+' 32 500'
            self.assertEqual(control_center_command(profile,opened),expected)
            self.assertEqual(control_center_command(replace(profile,card=0),opened),expected)

    def test_unmeasured_or_changed_geometry_is_refused(self):
        profile=capture_trial_profile('y02')
        for value in (replace(profile,serial='phone'),replace(profile,screen=(280,936,0)),
                replace(profile,crop=(0,280,0,935)),replace(profile,touch_offsets=(113,0))):
            with self.subTest(value=value),self.assertRaises(AssertionError):control_center_command(value,True)

    def test_real_nested_actor_routes_by_measured_identity(self):
        tree=ast.parse(Path(__file__).with_name('native_capture_av_checks.py').read_text())
        method=next(node for node in ast.walk(tree) if isinstance(node,ast.FunctionDef) and node.name=='center')
        code=compile(ast.Module(body=[method],type_ignores=[]),'<actual AV center>','exec')
        for name in ('y02','y07'):
            for card in (0,1):
                profile=replace(capture_trial_profile(name),card=card);calls=[]
                context=dict(profile=profile,inject=calls.append,control_center_command=control_center_command,
                    system_inject=None,shell=lambda _:self.fail('Other device firmware command must not be used'))
                exec(code,context)
                context['center'](True);context['center'](False)
                self.assertEqual(calls,[control_center_command(profile,opened) for opened in (True,False)])

    def test_stock_capture_callback_keeps_all_framework_gestures_inside_the_owner_gate(self):
        tree=ast.parse(Path(__file__).with_name('native_capture_av_checks.py').read_text())
        method=next(node for node in ast.walk(tree) if isinstance(node,ast.FunctionDef) and node.name=='center')
        code=compile(ast.Module(body=[method],type_ignores=[]),'<actual AV center>','exec')
        for name in ('meb','y02'):
            calls=[];profile=capture_trial_profile(name)
            context=dict(profile=profile,system_inject=calls.append,control_center_command=control_center_command,
                inject=lambda _:self.fail('Legacy raw injector used'),shell=lambda _:self.fail('Ungated firmware command used'))
            exec(code,context);context['center'](True);context['center'](False)
            self.assertEqual(calls,[control_center_command(profile,opened) for opened in (True,False)])
        self.assertEqual(control_center_command(capture_trial_profile('meb'),True),'drag 114 480 304 480 12 500')
        self.assertEqual(control_center_command(capture_trial_profile('meb'),False),'drag 376 480 114 480 12 500')


if __name__=='__main__':unittest.main()
