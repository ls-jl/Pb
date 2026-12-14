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
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from native_y07_rotated_ime import iframe_url, run_y07_rotated_ime, validate_parent
from test_native_y07_keyboard_layout import Pixels


class RotatedTextareaTests(unittest.TestCase):
    def test_url_and_parent_oracles_refuse_wrong_targets(self):
        original='http://127.0.0.1:49153/rotation-seat.html?ime=1&latin=1&limit=32&gpu=1'
        self.assertEqual(iframe_url(original),original+'&iframe=1')
        for changed in (original.replace('127.0.0.1','localhost'),original.replace('32','4'),original+'&iframe=1'):
            with self.assertRaises(AssertionError):iframe_url(changed)
        for state in (None,dict(value='parent',inputs=1),dict(value='child',inputs=0)):
            with self.assertRaises(AssertionError):validate_parent(state)

    def exercise(self,width,height,toolbar,foreign=False,oopif=True,literal=True):
        with tempfile.TemporaryDirectory() as directory:
            output=Path(directory);reference=output/'reference';reference.mkdir()
            (reference/'receipt.json').write_text(json.dumps(dict(restored=True,
                language_toggle_probe=dict(original_key_pixels_restored=True))))
            for name in ('owned-keyboard.png','language-toggle.png'):(reference/name).write_bytes(b'not hardware evidence')
            original='http://127.0.0.1:49153/rotation-seat.html?ime=1&latin=1&limit=32'
            state=dict(url=original,value='abc',inputs=0,request=None,log='',gates=1,chinese=False,opens=0)
            snapshots={};keys=[];evidence={}
            def read():
                return dict(url=state['url'],imeParent=dict(value='parent',inputs=0),
                    ime=dict(value=state['value'],inputs=state['inputs'],trusted=True,isolatedChild=True,
                        selection=[len(state['value'])]*2,width=width,height=height-toolbar,
                        rect=dict(x=width/2-90,y=100,width=180,height=32,right=width/2+90,bottom=132)))
            class Connection:
                def __init__(self,*unused):pass
                def close(self):pass
                def call(self,method,params=None):
                    if method=='Page.navigate':state.update(url=params['url'],value='abc',inputs=0)
                    elif method=='Target.getTargets':return dict(targetInfos=[dict(type='iframe',targetId='child',
                        url='http://localhost:49153/rotation-seat.html?ime=1&latin=1&child=1&limit=32')] if oopif else [])
                    else:raise AssertionError(method)
            def get_json(url):
                return dict(webSocketDebuggerUrl='fixture') if url.endswith('/version') else [dict(type='page',webSocketDebuggerUrl='fixture')]
            def tap(point):
                state['opens']+=1
                state['request']=dict(id='owned'+str(state['opens']),session='foreign' if foreign else 'session',
                    kind='web_input',text=state['value'],inputType='EnUSPreferred',maxlength=32,htmlMaxlength=32,
                    selectionStart=len(state['value']),selectionEnd=len(state['value']),selectionUnit='utf16')
                state['log']+='Pen keyboard request id='+state['request']['id']+'\n'
            def system_key(x,y):
                keys.append((x,y));self.assertIsNotNone(state['request'])
                if (x,y)==(67,1150):state['chinese']=not state['chinese']
                elif (x,y) in ((426,24),(142,24)):
                    status='confirmed' if x==426 else 'cancelled'
                    state['log']+='Pen keyboard completion id='+state['request']['id']+' status='+status+'\n'
                    state['request']=None;state['gates']+=1
                elif (x,y)==(280,1050):
                    self.assertTrue(state['chinese'],'Do not use Space to accept an English prediction')
                    state['value']+='中';state['inputs']+=1
                elif (x,y)==(27,696):state['value']+='q';state['inputs']+=1
                elif (x,y)==(530,962):state['value']=state['value'][:-1];state['inputs']+=1
            def shell(command):
                if command.endswith('/input-enabled'):return '0' if state['request'] else '1'
                if '/requests/current.json' in command:return json.dumps(state['request']) if state['request'] else ''
                if command.endswith('/chromium.log'):return state['log']
                if command.endswith('/weston.log'):
                    return 'Pen upper-plane visibility: clear fb=127\n'+'Pen diagnostic touch gate: enabled reason=clear\n'*state['gates']
                if 'grep -F ' in command:return 'keyboard textarea panel observed id='+state['request']['id'] if state['request'] else ''
                self.fail('Unexpected operation: '+command)
            def capture(name):snapshots[name]=state['chinese']
            class Image:
                def __init__(self,chinese):self.chinese=chinese
                def __enter__(self):return self
                def __exit__(self,*unused):pass
                def convert(self,mode):return Pixels({(27,778):'Chinese'} if self.chinese else {})
            def image(path):
                path=Path(path)
                return Image(path.name=='language-toggle.png' if path.parent==reference else snapshots[path.name])
            with patch('native_y07_rotated_ime.Client',Connection),patch('native_y07_rotated_ime.get_json',get_json), \
                    patch('native_y07_rotated_ime.literal_q_candidate_matches',return_value=literal,create=True), \
                    patch.dict(sys.modules,{'PIL':SimpleNamespace(Image=SimpleNamespace(open=image))}):
                if foreign or not oopif or not literal:
                    with self.assertRaises(AssertionError):run_y07_rotated_ime('test',original,read,tap,system_key,
                        capture,shell,'/owned','session',width,height,toolbar,output,reference,evidence)
                    if foreign or not oopif:self.assertEqual(keys,[])
                    else:self.assertNotIn((27,696),keys)
                else:
                    run_y07_rotated_ime('test',original,read,tap,system_key,capture,shell,'/owned','session',
                        width,height,toolbar,output,reference,evidence)
                    result=evidence['y07_rotated_ime']
                    self.assertEqual([value['value']['value'] for value in result['terminals']],['abc中','','q'])
                    self.assertEqual([value['status'] for value in result['terminals']],['confirmed','confirmed','cancelled'])
                    self.assertEqual(state['opens'],3);self.assertEqual(state['url'],original)
                    self.assertIsNone(state['request']);self.assertFalse(state['chinese'])
                    self.assertFalse(result['natural_terminal_accepted'])
                    self.assertTrue(result['chinese_keyboard']['language_restored'])
                    self.assertTrue(result['literal_q_candidate_verified'])

    def test_actual_controller_through_portrait_and_landscape(self):
        for values in ((568,1210,80),(1210,568,44)):
            with self.subTest(values=values):self.exercise(*values)
    def test_foreign_session_never_receives_a_system_key(self):self.exercise(568,1210,80,foreign=True)
    def test_missing_real_oopif_never_receives_a_touch(self):self.exercise(568,1210,80,oopif=False)
    def test_unknown_literal_candidate_never_receives_a_commit(self):self.exercise(568,1210,80,literal=False)


if __name__=='__main__':unittest.main()
