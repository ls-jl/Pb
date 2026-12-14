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
import ast
import copy
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from native_y02_scene_checks import run_checks,validate_scene

SESSION='a'*32


def scene(covered):
    return dict(session=SESSION,fresh=1,supported=1,complete=1,foreground=1,
        keyboard=0,controlCenter=int(covered),scene=0 if covered else 1,
        focusRendered=1,visible=1)


class HostScene(unittest.TestCase):
    def test_positive_fresh_scene_and_explicit_coverage_are_required(self):
        for covered in (False,True):
            good=scene(covered);validate_scene(good,SESSION,covered)
            for key in ('session','fresh','supported','complete','keyboard','controlCenter','scene','focusRendered'):
                bad=dict(good);bad[key]='foreign' if key=='session' else 1-bad[key]
                with self.subTest(key=key,covered=covered),self.assertRaises(AssertionError):validate_scene(bad,SESSION,covered)

    def test_actual_roundtrip_checks_no_leak_and_restores_before_failure(self):
        for leak in (False,True):
            covered=False;motions=[];captures=[]
            page=dict(result=dict(clicks=['tl'],downs=2,trusted=True),targets=[dict(id='tl',x=12,y=12,width=64,height=52)])
            def shell(command):
                if command.endswith('/browser-session'):return SESSION
                if 'host-scene-diagnostics.json' in command:return json.dumps(scene(covered))
                if command.endswith('/input-enabled'):return '0' if covered else '1'
                if command.endswith('/weston.log'):
                    return 'Pen diagnostic touch gate: '+('blocked reason=covered' if covered else 'enabled reason=clear')
                raise AssertionError(command)
            def drag(a,b):
                nonlocal covered
                motions.append((a,b));covered=a==(468,1)
                if covered and leak:page['result']['clicks'].append('tr')
            def inject(kind,point):
                self.assertEqual(kind,'tap');self.assertEqual(point,(44,82));page['result']['clicks'].append('tl')
            evidence={}
            action=lambda:run_checks(shell,'/owned',dict(mode='native',width=936,height=280,rotation=270,toolbar=44,session=SESSION),
                lambda:copy.deepcopy(page),inject,drag,captures.append,evidence)
            if leak:
                with self.assertRaisesRegex(AssertionError,'leaked'):action()
            else:
                action();self.assertTrue(evidence['system_scene']['verified']);self.assertEqual(captures,['native-after-control-center'])
            self.assertFalse(covered);self.assertTrue(evidence['system_scene']['restored'])
            self.assertEqual(motions,[((468,1),(468,190)),((468,278),(468,100))])

    def test_actual_cli_scope_cannot_mix_with_other_actors_or_gpu(self):
        module=ast.parse(Path(__file__).with_name('miniapp_rotation_trial.py').read_text())
        main=next(n for n in module.body if isinstance(n,ast.FunctionDef) and n.name=='main')
        guard=next(n for n in main.body if isinstance(n,ast.Assert) and ast.unparse(n.test).startswith('not args.host_scene_actions'))
        fields={n.attr for n in ast.walk(guard) if isinstance(n,ast.Attribute) and isinstance(n.value,ast.Name) and n.value.id=='args'}
        good={name:False for name in fields};good.update(host_scene_actions=True,device_profile='y02',fixture_directory='/owned')
        code=compile(ast.Module(body=[guard],type_ignores=[]),'<actual-host-scene-scope>','exec')
        exec(code,dict(args=SimpleNamespace(**good)))
        for key in fields-{'host_scene_actions'}:
            bad={**good,key:False if good[key] else True}
            if key=='device_profile':bad[key]='y07'
            with self.subTest(key=key),self.assertRaises(AssertionError):exec(code,dict(args=SimpleNamespace(**bad)))


if __name__=='__main__':unittest.main()
