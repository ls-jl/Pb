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
from pathlib import Path
from types import SimpleNamespace
import unittest
from native_display_power import summarize,OffStartControl,POWER


def samples():
    result=[]
    for i,phase in enumerate(('awake-start','awake-end','off-start','off-end','wake-end')):
        result.append(dict(phase=phase,power='4' if i in (2,3) else '0',stopped=False,session='owned',
            page=dict(frames=i*20,contextLost=False),stats=dict(commits=i*20)))
    return result


class DisplayPower(unittest.TestCase):
    def test_failed_sleep_reply_still_restores_the_display(self):
        import json
        state={'power':'0'}
        def shell(command):
            if command=='cat '+POWER:return state['power']
            if '--sleep' in command:
                state['power']='4'
                raise RuntimeError('reply lost after the key')
            state['power']='0'
            return json.dumps({'key_events':2,'released':True})
        control=OffStartControl(shell,'/userdisk/pen-owned/display-key',lambda:True)
        with self.assertRaisesRegex(RuntimeError,'reply lost'):control.start()
        self.assertEqual(state['power'],'0');self.assertIsNone(control.thread)

    def test_off_start_is_before_initial_frame_not_a_rotation_action(self):
        tree=ast.parse(Path(__file__).with_name('miniapp_rotation_trial.py').read_text())
        main=next(node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name=='main')
        rotate=next(node for node in ast.walk(main) if isinstance(node,ast.FunctionDef) and node.name=='rotate')
        self.assertNotIn('OffStartControl',ast.unparse(rotate))
        scope=next(node for node in main.body if isinstance(node,ast.Try) and
            any(isinstance(child,ast.If) and ast.unparse(child.test)=='args.display_off_start' for child in node.body))
        off_index=next(i for i,node in enumerate(scope.body) if isinstance(node,ast.If) and ast.unparse(node.test)=='args.display_off_start')
        frame_index=next(i for i,node in enumerate(scope.body) if isinstance(node,ast.Expr) and
            "miniapp_cli start {APP} frame" in ast.unparse(node))
        self.assertLess(off_index,frame_index)

    def test_off_start_restores_power_after_observation_failure(self):
        import json
        for fails in (False,True):
            state={'power':'0'}
            def shell(command):
                if 'display-key' in command:
                    state['power']='4' if '--sleep' in command else '0'
                    return json.dumps({'key_events':2,'released':True})
                if command=='cat '+POWER:return state['power']
                if fails:raise RuntimeError('observation unavailable')
                return 'suspended'
            control=OffStartControl(shell,'/userdisk/pen-owned/display-key',lambda:True,wait=lambda _:None)
            control.key(True);control.observe()
            self.assertEqual(state['power'],'0');self.assertEqual(control.record['completed'],not fails)
            self.assertTrue(control.record['awake'])
    def test_observation_does_not_turn_missing_or_stopped_processes_into_zero_frames(self):
        value=samples();self.assertEqual(summarize(value)['off_outcome'],'continued-rendering')
        stopped=copy.deepcopy(value);stopped[3]=dict(phase='off-end',power='4',stopped=True)
        self.assertEqual(summarize(stopped)['off_outcome'],'owned-browser-stopped')
        quiet=copy.deepcopy(value);quiet[3]['page']['frames']=quiet[2]['page']['frames'];quiet[3]['stats']['commits']=quiet[2]['stats']['commits']
        self.assertEqual(summarize(quiet)['off_outcome'],'retained-without-frame-progress')
        lost=copy.deepcopy(value);lost[3]['page']['contextLost']=True
        self.assertEqual(summarize(lost)['off_outcome'],'context-lost')
        for mutate in (lambda v:v[3].update(power='0'),lambda v:v[3].update(session='stale'),
            lambda v:v[3].update(page=None),lambda v:v[3]['stats'].update(commits=0)):
            bad=copy.deepcopy(value);mutate(bad)
            with self.assertRaises(AssertionError):summarize(bad)

    def test_actual_guard_is_y07_gpu_native_and_excludes_other_workloads(self):
        path=Path(__file__).with_name('miniapp_rotation_trial.py')
        main=next(n for n in ast.parse(path.read_text()).body if isinstance(n,ast.FunctionDef) and n.name=='main')
        guard=next(n for n in main.body if isinstance(n,ast.Assert) and ast.unparse(n.test).startswith('not args.display_power_actions'))
        fields={n.attr for n in ast.walk(guard) if isinstance(n,ast.Attribute) and isinstance(n.value,ast.Name) and n.value.id=='args'}
        good={key:False for key in fields};good.update(display_power_actions=True,device_profile='y07',gpu_actions=True,fixture_directory='/owned')
        code=compile(ast.Module(body=[guard],type_ignores=[]),str(path),'exec');exec(code,{'args':SimpleNamespace(**good)})
        for key in fields-{'display_power_actions'}:
            bad={**good,key:False if good[key] else True}
            if key=='device_profile':bad[key]='x7-landscape'
            with self.assertRaises(AssertionError):exec(code,{'args':SimpleNamespace(**bad)})


if __name__=='__main__':unittest.main()
