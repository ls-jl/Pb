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

from native_y07_profile_keyboard import enter_profile_name
from test_native_y07_keyboard_layout import Pixels


class ProfileKeyboardTests(unittest.TestCase):
    def exercise(self, unknown_layout=False, foreign_current=False):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);reference=root/'reference';reference.mkdir()
            (reference/'receipt.json').write_text(json.dumps(dict(restored=True,
                language_toggle_probe=dict(original_key_pixels_restored=True))))
            for name in ('owned-keyboard.png','language-toggle.png'):(reference/name).write_bytes(b'fixture only')
            current=dict(id='owned',session='session',kind='new_profile',text='',inputType='ZhCNPreferred')
            evidence={};state=dict(chinese=False);taps=[];images={}

            def image(path):
                path=Path(path)
                value=(path.name=='language-toggle.png') if path.parent==reference else images[path.name]
                pixels=Pixels({(27,778):'Chinese'} if value else {})
                return Image(pixels)

            class Image:
                def __init__(self,pixels):self.pixels=pixels
                def __enter__(self):return self
                def __exit__(self,*unused):pass
                def convert(self,mode):
                    assert mode=='RGB'
                    return self.pixels

            def capture(name):images[name]=state['chinese'] or (unknown_layout and name=='profile-keyboard-initial.png')
            def tap(x,y):
                taps.append((x,y))
                if (x,y)==(67,1150):state['chinese']=not state['chinese']
            def shell(command):
                if command=="cat /work/input-enabled":return '0'
                if command=="cat /work/keyboard/requests/current.json":
                    return json.dumps(dict(current,id='foreign') if foreign_current else current)
                if 'grep -F owned ' in command:return 'keyboard textarea panel observed id=owned'
                self.fail('Unexpected command: '+command)
            def wait(predicate,label):self.assertTrue(predicate(),label)
            with patch.dict(sys.modules,{'PIL':SimpleNamespace(Image=SimpleNamespace(open=image))}):
                if unknown_layout or foreign_current:
                    with self.assertRaisesRegex(AssertionError,'Unknown initial keyboard layout' if unknown_layout else 'Stale Profile editor'):
                        enter_profile_name(current,'session','/work',shell,wait,tap,capture,root,reference,evidence)
                    self.assertEqual(taps,[])
                else:
                    self.assertEqual(enter_profile_name(current,'session','/work',shell,wait,tap,capture,root,reference,evidence),'中')
                    self.assertEqual(taps,[(67,1150),(109,962),(312,868),(485,778),(397,962),(256,868),(280,1050),(67,1150),(426,24)])
                    self.assertTrue(evidence['profile_keyboard']['language_restored'])
                    self.assertTrue(evidence['profile_keyboard']['owned_done'])
                    self.assertFalse(evidence['profile_keyboard']['natural_terminal_accepted'])
                self.assertFalse(state['chinese'])

    def test_public_keys_restore_layout_and_use_owned_done(self):self.exercise()
    def test_unknown_layout_never_receives_a_key(self):self.exercise(unknown_layout=True)
    def test_stale_request_never_receives_a_key(self):self.exercise(foreign_current=True)


if __name__=='__main__':unittest.main()
