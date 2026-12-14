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
"""Execute the real observation gates with a fake capture boundary, never ADB."""
import ast
import hashlib
import json
from pathlib import Path
import re
import shlex
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import Mock

from native_profile_checks import run_profile_checks


class ProfileInputObservationTests(unittest.TestCase):
    def test_missing_measured_actor_never_opens_menu_or_types(self):
        shell,inject,capture=Mock(),Mock(),Mock()
        with self.assertRaisesRegex(AssertionError,'measured system-keyboard actor'):
            run_profile_checks('unused',0,'unused',shell,inject,'/owned',{},'a'*32,{},capture)
        for boundary in (shell,inject,capture):boundary.assert_not_called()

    def test_actual_capture_refuses_stale_nonempty_or_non_keyboard_requests(self):
        source=Path(__file__).with_name('miniapp_session_trial.py');tree=ast.parse(source.read_text())
        function=next(node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name=='first_sku_keyboard_capture')
        code=compile(ast.Module(body=[function],type_ignores=[]),str(source),'exec')
        for change,permission in (({},'0'),({'id':'old'},'0'),({'session':'old'},'0'),
                ({'kind':'address'},'0'),({'text':'private'},'0'),({},'1')):
            with self.subTest(change=change,permission=permission),tempfile.TemporaryDirectory() as directory:
                current=dict(id='owned',session='a'*32,kind='new_profile',text='')
                current.update(change);commands=[];pulls=[]
                name='profile-keyboard-'+hashlib.sha256(b'owned').hexdigest()[:16]+'-ready-0.png'
                def shell(command):
                    commands.append(command)
                    if command=='cat /owned/keyboard/requests/current.json':return json.dumps(current)
                    if command=='cat /owned/input-enabled':return permission
                    self.assertEqual(command,'miniapp_cli capture /remote/'+name);return ''
                def adb(operation,remote,local):
                    self.assertEqual((operation,remote),('pull','/remote/'+name))
                    pulls.append(str(local));Path(local).write_bytes(b'host-only capture boundary')
                scope=dict(args=SimpleNamespace(profile_actions=True,keyboard_chinese=False,output=Path(directory)),
                    json=json,re=re,hashlib=hashlib,shell=shell,adb=adb,q=shlex.quote,WORK='/owned',
                    remote='/remote',session='a'*32)
                exec(code,scope)
                if change or permission!='0':
                    with self.assertRaises(AssertionError):scope['first_sku_keyboard_capture']('ready-0',dict(id='owned',text=''))
                    self.assertFalse(pulls);self.assertFalse(any('capture ' in item for item in commands))
                else:
                    path=scope['first_sku_keyboard_capture']('ready-0',dict(id='owned',text=''))
                    self.assertEqual(len(pulls),1)
                    self.assertEqual(path.read_bytes(),b'host-only capture boundary')

    def test_observation_requires_its_explicit_profile_trial_before_any_device_access(self):
        source=Path(__file__).with_name('miniapp_session_trial.py');tree=ast.parse(source.read_text())
        node=next(node for node in tree.body if isinstance(node,ast.Assert) and
            ast.unparse(node.test).startswith('not args.profile_input_observation'))
        code=compile(ast.Module(body=[node],type_ignores=[]),str(source),'exec')
        good=dict(profile_input_observation=True,profile_actions=True,touch_actions=True,rounds=2,
            gpu_actions=False,capture_device_profile='meb')
        exec(code,dict(args=SimpleNamespace(**good)))
        for change in ({'profile_actions':False},{'touch_actions':False},{'rounds':1},
                {'gpu_actions':True},{'capture_device_profile':'y07'}):
            with self.subTest(change=change),self.assertRaises(AssertionError):
                exec(code,dict(args=SimpleNamespace(**{**good,**change})))


if __name__=='__main__':unittest.main()
