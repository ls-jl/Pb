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
"""Fault-inject the actual ordinary long-field actor, not a second acceptance model."""
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import ordinary_y07_long_ime as actor


class LongTextareaActorTests(unittest.TestCase):
    def exercise(self,fault=None):
        token='a'*32;session='b'*32;clock=[0.0];active=[None];requests=[];taps=[];native=[]
        gates=['Pen diagnostic touch gate: enabled reason=clear']
        value=dict(v=1,s=token,n=1,units=5000,initial=True,appended=False,inputs=0,trusted=True,
            selection=[5000,5000],maxlength=8192,view=[568,1130],rect=[32,160,220,64])
        def edit(units):
            value.update(n=value['n']+1,units=units,initial=units==5000,appended=units==5001,
                inputs=value['inputs']+1,selection=[units,units])
        def shell(command):
            if command.startswith('sqlite3 '):return 'PENLONG1:'+json.dumps(value)
            if command.endswith('/chromium.log'):return '\n'.join(native)
            if command.endswith('/weston.log'):return '\n'.join(gates)
            if command.endswith('/input-enabled'):return '0' if active[0] else '1'
            if 'requests/current.json' in command:return json.dumps(active[0]) if active[0] else ''
            self.fail(command)
        def tap(x,y):
            point=(x,y);taps.append(point)
            if not active[0]:
                active[0]=dict(id='request'+str(len(requests)),session='foreign' if fault=='foreign' else session,
                    kind='web_input',text='x'*value['units'],maxlength=8192,htmlMaxlength=8192,
                    inputType='EnUSPreferred',selectionUnit='utf16',selectionStart=value['units'],selectionEnd=value['units'])
                requests.append(active[0]['id']);native.append('Pen keyboard request id='+active[0]['id'])
                gates.append('Pen diagnostic touch gate: blocked reason=keyboard')
            elif point in ((27,778),(27,696)):
                if fault!='candidate' or point==(27,696):edit(5001)
            elif point==(530,962):edit(5000)
            elif point in ((426,24),(142,24)):
                native.append('Pen keyboard completion id='+active[0]['id']+' status='+('confirmed' if x==426 else 'cancelled'))
                if fault=='truncated':edit(4096)
                active[0]=None;gates.append('Pen diagnostic touch gate: enabled reason=clear')
            else:self.fail(point)
        frame=SimpleNamespace(__enter__=lambda:None)
        class Image:
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def convert(self,mode):return frame
        row={}
        with patch.object(actor,'validate_reference',return_value={}), \
                patch.object(actor,'AppLogWindow',side_effect=lambda _:SimpleNamespace(record={},
                    read=lambda:'keyboard textarea panel observed id='+active[0]['id'] if active[0] else '')), \
                patch.object(actor,'same_keys',return_value=fault!='layout'), \
                patch.object(actor,'literal_q_candidate_matches',return_value=True), \
                patch.dict('sys.modules',{'PIL':SimpleNamespace(Image=SimpleNamespace(open=lambda _:Image()))}), \
                patch.object(actor.time,'monotonic',side_effect=lambda:clock[0]), \
                patch.object(actor.time,'sleep',side_effect=lambda seconds:clock.__setitem__(0,clock[0]+seconds)):
            if fault in ('foreign','layout','truncated'):
                with self.assertRaisesRegex(AssertionError,{'foreign':'','layout':'Unknown long-field','truncated':'truncated or changed'}[fault]):
                    actor.run_y07_long_ime(shell,tap,lambda _:None,Path('/output'),Path('/reference'),'/work',session,token,row,lambda _:None)
                if fault in ('foreign','layout'):self.assertEqual(len(taps),1,'No character or terminal may follow rejected evidence')
            else:
                actor.run_y07_long_ime(shell,tap,lambda _:None,Path('/output'),Path('/reference'),'/work',session,token,row,lambda _:None)
                result=row['ime_long'];self.assertTrue(result['completed']);self.assertFalse(result['natural_terminal_accepted'])
                self.assertEqual([step['after']['units'] for step in result['steps']],[5000,5001,5000])
                self.assertEqual(result['steps'][-1]['preview'],result['steps'][-1]['after'])
                self.assertEqual(len(requests),3);self.assertFalse(active[0])
                self.assertEqual(result['literal_key_delivered_directly'],fault!='candidate')

    def test_real_actor_checks_direct_native_edit_and_preview_cancel(self):self.exercise()
    def test_real_actor_requires_verified_literal_candidate_when_not_direct(self):self.exercise('candidate')
    def test_foreign_session_never_receives_a_character(self):self.exercise('foreign')
    def test_unknown_layout_never_receives_a_character(self):self.exercise('layout')
    def test_truncated_natural_return_cannot_pass(self):self.exercise('truncated')


if __name__=='__main__':unittest.main()
