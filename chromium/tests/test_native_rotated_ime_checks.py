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
import unittest
from unittest.mock import patch

from native_rotated_ime_checks import validate_rotated_ime,scene_admits_keyboard_touch,run_rotated_ime_checks


class RotatedImeTest(unittest.TestCase):
    def test_requires_current_clear_scene_and_host_permission(self):
        clear='Pen upper-plane visibility: clear fb=127\nPen diagnostic touch gate: enabled reason=clear\n'
        self.assertTrue(scene_admits_keyboard_touch(clear,'1'))
        for value,permission in (('', '1'),(clear,'0'),(clear+'Pen upper-plane visibility: changed fb=127','1'),
                (clear+'Pen upper-plane visibility: covered fb=125','1'),
                (clear+'Pen diagnostic touch gate: blocked reason=covered','1'),
                (clear.replace('enabled reason=clear','enabled reason=forced'),'1')):
            self.assertFalse(scene_admits_keyboard_touch(value,permission))

    def test_real_runner_waits_before_its_first_touch(self):
        state={'reads':0,'touches':[]}
        class ReachedTap(Exception):pass
        value={'value':'abc','inputs':0,'trusted':True,'width':960,'height':222,
               'rect':{'x':390,'y':171,'width':180,'height':32,'right':570,'bottom':203}}
        def shell(command):
            if 'chromium.log' in command:return ''
            if 'input-enabled' in command:return '1'
            self.assertIn('weston.log',command)
            state['reads']+=1
            return ('Pen upper-plane visibility: covered fb=125\nPen diagnostic touch gate: blocked reason=covered' if state['reads']<=2 else
                    'Pen upper-plane visibility: clear fb=127\nPen diagnostic touch gate: enabled reason=clear')
        def tap(point):
            self.assertGreaterEqual(state['reads'],3)
            state['touches'].append(point)
            raise ReachedTap()
        with patch('native_rotated_ime_checks.time.sleep') as pause,self.assertRaises(ReachedTap):
            run_rotated_ime_checks('native',lambda:{'ime':value},tap,
                lambda *_:self.fail('No system key before activation'),shell,'/owned','session',960,266,44,{})
        self.assertEqual(state['touches'],[(480,231)])
        self.assertEqual(pause.call_count,2)

    def test_real_panel_constraints(self):
        for w,h,toolbar in ((960,266,44),(266,960,80)):
            value={'value':'abcq','inputs':1,'trusted':True,'width':w,'height':h-toolbar,
                'rect':{'x':w/2-90,'y':(h-toolbar)/2+60,'right':w/2+90,'bottom':(h-toolbar)/2+92}}
            validate_rotated_ime(value,w,h,toolbar,'abcq',1)
            for changed in ({'width':h},{'trusted':False},{'value':'abcqq'},{'inputs':2}):
                with self.assertRaises(AssertionError):validate_rotated_ime(dict(value,**changed),w,h,toolbar,'abcq',1)
            outside=dict(value,rect=dict(value['rect'],right=w+1))
            with self.assertRaises(AssertionError):validate_rotated_ime(outside,w,h,toolbar,'abcq',1)


if __name__=='__main__':unittest.main()
