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
"""Execute the real lifecycle log statements across real file rename rotation."""
import ast
import inspect
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest

from app_log_window import AppLogWindow
from native_renderer_evidence import validate_renderer
import ordinary_lifecycle_trial as trial


def shell(command):
    return subprocess.check_output(['sh','-c',command],text=True)


class RendererWindowTests(unittest.TestCase):
    def statements(self):
        tree=ast.parse(inspect.getsource(trial.main))
        loop=next(node for node in ast.walk(tree) if isinstance(node,ast.For) and
            isinstance(node.target,ast.Name) and node.target.id=='index')
        initial=next((i for i,node in enumerate(loop.body) if isinstance(node,ast.Assign) and
            any(isinstance(target,ast.Name) and target.id=='renderer_window' for target in node.targets)),None)
        self.assertIsNotNone(initial,'Capture a renderer log cursor before the frame start')
        launch=next(i for i,node in enumerate(loop.body) if isinstance(node,ast.Expr) and
            isinstance(node.value,ast.Call) and isinstance(node.value.func,ast.Name) and
            node.value.func.id=='shell' and "' frame'" in ast.unparse(node.value))
        self.assertLess(initial,launch)
        read=next(node for node in ast.walk(loop) if isinstance(node,ast.Assign) and
            any(isinstance(target,ast.Name) and target.id=='host_log' for target in node.targets))
        return [compile(ast.Module(body=[node],type_ignores=[]),'<actual renderer log statement>','exec')
                for node in (loop.body[initial],read)]

    def evidence(self):
        record=dict(session='a'*32,status='cpu-unavailable',generation=1,presentation_epoch=1,sequence='1',
            supervisor_pid=40,supervisor_birth='90',browser_pid=41,browser_birth='91')
        owner=dict(pid='40',starttime='90');scope={'processes':[dict(role='browser',pid=41,birth='91')]}
        event='browser renderer observed session='+'a'*32+' status=cpu-unavailable generation=1 epoch=1 sequence=1\n'
        return record,owner,scope,event

    def test_real_caller_preserves_a_rotated_matching_event(self):
        setup,read=self.statements();record,owner,scope,event=self.evidence()
        with tempfile.TemporaryDirectory() as temporary:
            path=Path(temporary)/'app.log';path.write_text('private-prefix\n')
            context=dict(args=SimpleNamespace(renderer_evidence=True),shell=shell,
                AppLogWindow=lambda peer:AppLogWindow(peer,str(path)))
            exec(setup,context)
            with path.open('a') as output:output.write(event)
            path.rename(str(path)+'.0');path.write_text('new-file-noise\n')
            self.assertNotIn(event,path.read_text())
            exec(read,context)
            result=validate_renderer(record,record['session'],owner,scope,record['status'],context['host_log'])
            self.assertTrue(result['miniapp_jsapi_observed'])
            self.assertNotIn('private-prefix',context['host_log'])
            self.assertEqual(context['renderer_window'].record['maximum_rotation_depth'],1)

    def test_preexisting_matching_event_does_not_count_as_a_new_observation(self):
        setup,read=self.statements();record,owner,scope,event=self.evidence()
        with tempfile.TemporaryDirectory() as temporary:
            path=Path(temporary)/'app.log';path.write_text(event)
            context=dict(args=SimpleNamespace(renderer_evidence=True),shell=shell,
                AppLogWindow=lambda peer:AppLogWindow(peer,str(path)))
            exec(setup,context)
            path.rename(str(path)+'.0');path.write_text('new-file-noise\n')
            exec(read,context)
            with self.assertRaisesRegex(AssertionError,'No matching actual MiniApp'):
                validate_renderer(record,record['session'],owner,scope,record['status'],context['host_log'])

    def test_disabled_observation_does_not_read_the_log(self):
        setup,_=self.statements()
        context=dict(args=SimpleNamespace(renderer_evidence=False),shell=lambda _:self.fail('Unexpected IO'),
            AppLogWindow=lambda _:self.fail('Unexpected cursor'))
        exec(setup,context)
        self.assertIsNone(context['renderer_window'])


if __name__=='__main__':unittest.main()
