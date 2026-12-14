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
"""Exercise the collector's actual persisted-title reader at its SQL boundary."""
import ast
import copy
import json
import math
from pathlib import Path
import shlex
import unittest
from ordinary_capture_checks import ordinary_audio_owner
from native_capture_frame_checks import capture_sources_idle
from capture_trial_profile import capture_trial_profile


class OrdinaryCaptureObservationTests(unittest.TestCase):
    def test_audio_owner_and_idle_use_the_measured_card_not_the_other_sku(self):
        def stat(pid,birth):
            fields=['S']+['0']*20;fields[2]='40';fields[19]=birth
            return pid+' (worker) '+' '.join(fields)
        for name in ('meb','y07'):
            profile=capture_trial_profile(name);mixer=f'amixer -c {profile.card} sget "Capture MIC Path"'
            command='/owned/pen_browser --utility-sub-type=audio.mojom.AudioService --alsa-input-device='+profile.endpoint
            commands={mixer:"Item0: 'Main Mic'",'cat '+profile.status:'RUNNING\nowner_pid : 123',
                'cat /proc/123/stat':stat('123','9'),'cat /proc/10/stat':stat('10','8'),
                'readlink /proc/123/exe':'/owned/pen_browser',"tr '\\000' ' ' < /proc/123/cmdline":command}
            self.assertEqual(ordinary_audio_owner(commands.__getitem__,'/owned',dict(pid='10',birth='8',group='40'),profile),dict(pid='123',birth='9'))
            for wrong in (command+'0',command.replace(profile.endpoint,'plughw:9,9')):
                commands["tr '\\000' ' ' < /proc/123/cmdline"]=wrong
                with self.assertRaises(AssertionError):ordinary_audio_owner(commands.__getitem__,'/owned',dict(pid='10',birth='8',group='40'),profile)
            seen=[]
            def idle(command):
                seen.append(command)
                if command=='cat '+profile.status:return 'closed'
                if command==mixer:return "Item0: 'MIC OFF'"
                self.assertIn('pidof pen_browser',command);return ''
            self.assertTrue(capture_sources_idle(idle,profile))
            self.assertEqual(len(seen),3)

    def reader(self,rows):
        path=Path(__file__).with_name('ordinary_capture_checks.py')
        tree=ast.parse(path.read_text())
        read=next(node for node in ast.walk(tree) if isinstance(node,ast.FunctionDef) and node.name=='read')
        outer=ast.parse('def construct():\n last_sequence=0\n return read\n').body[0]
        outer.body.insert(1,read)
        module=ast.fix_missing_locations(ast.Module(body=[outer],type_ignores=[]))
        def shell(command):
            self.assertIn('sqlite3 -readonly',command)
            self.assertIn('SELECT title FROM tabs WHERE profile_id=1 AND active=1;',command)
            return rows.pop(0)
        scope={'json':json,'math':math,'shell':shell,'q':shlex.quote,'work':'/owned','token':'a'*32}
        exec(compile(module,str(path),'exec'),scope)
        return scope['construct']()

    def state(self,sequence=1):
        return dict(v=1,s='a'*32,n=sequence,p='ready',a=0,f=0,w=0,h=0,t=False,g=False,e='',r=False,
            view=[960,222],button=[12,20,240,48])

    def test_pending_title_and_duplicate_snapshot_are_not_new_events(self):
        title='PENCAP1:'+json.dumps(self.state())
        read=self.reader(['', 'not yet loaded',title,title])
        self.assertIsNone(read());self.assertIsNone(read())
        self.assertEqual(read()['n'],1);self.assertEqual(read()['n'],1)

    def test_foreign_failed_malformed_or_out_of_order_observations_fail(self):
        for field,value in (('s','b'*32),('v',2),('v',True),('n','1'),('n',True),('n',0),('n',33),
                ('p','error'),('p','other'),('a',-1),('f',True),('w','960'),('h',10000001),
                ('view',[0,222]),('view',[266]),('button',[12,20,1000,48]),('button',[0,0,float('nan'),1]),
                ('button',[0,0,1,float('inf')]),('button',[True,0,1,1])):
            state=copy.deepcopy(self.state());state[field]=value
            with self.subTest(field=field,value=value),self.assertRaises((AssertionError,TypeError)):
                self.reader(['PENCAP1:'+json.dumps(state)])()
        read=self.reader(['PENCAP1:'+json.dumps(self.state(3)),'PENCAP1:'+json.dumps(self.state(2))])
        self.assertEqual(read()['n'],3)
        with self.assertRaises(AssertionError):read()
        with self.assertRaises(json.JSONDecodeError):self.reader(['PENCAP1:{'])()


if __name__=='__main__':unittest.main()
