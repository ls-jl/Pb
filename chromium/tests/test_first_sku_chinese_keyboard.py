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
"""Production test actor/state machine; image decoding and touch are mocked."""
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock,patch

import native_first_sku_chinese_keyboard as keyboard


class VisibleKeyboardTests(unittest.TestCase):
    def run_actor(self,root,*,ready_after=2,stale_after=None,authority=True,timeout=False):
        clock=[0.];keys=[];captures=[];progress={}
        request=dict(id='owned',session='a'*32,kind='new_profile',text='',inputType='ZhCNPreferred')
        def current():return {**request,'id':'stale' if stale_after is not None and len(keys)>=stale_after else 'owned'}
        def capture(stage):
            captures.append((stage,len(keys)));path=root/(stage+'.boundary');path.write_bytes(stage.encode());return path
        def hashes(path):
            index=int(path.stem.split('-')[1]) if path.stem.startswith('ready-') else ready_after
            return ('not-painted','not-painted') if timeout or index<ready_after else keyboard.KEY_HASHES
        with patch.object(keyboard,'read_key_hashes',side_effect=hashes):
            try:
                value=keyboard.MeasuredChineseKeyboard(request,request['session'],current,lambda:authority,
                    lambda x,y:keys.append((x,y)),capture,progress,
                    clock=lambda:clock[0],sleep=lambda seconds:clock.__setitem__(0,clock[0]+seconds)).type_nihao()
                return value,keys,captures,progress
            finally:self.last=(keys,captures,progress)

    def test_no_key_is_sent_until_both_public_regions_are_ready(self):
        with tempfile.TemporaryDirectory() as directory:
            value,keys,captures,progress=self.run_actor(Path(directory))
        self.assertEqual(value,'\u4f60\u597d')
        self.assertEqual(keys,[*keyboard.PINYIN_POINTS,(339,195),(339,64)])
        self.assertEqual(captures[:3],[('ready-0',0),('ready-1',0),('ready-2',0)])
        self.assertEqual(captures[-2:],[('pinyin',5),('selected',6)])
        self.assertEqual(progress['ready_capture'],2);self.assertEqual(progress['keys_sent'],7)

    def test_unpainted_or_unknown_layout_never_types_and_stale_target_stops(self):
        for options in (dict(timeout=True),dict(authority=False),dict(stale_after=1)):
            with self.subTest(options=options),tempfile.TemporaryDirectory() as directory:
                with self.assertRaises(AssertionError):self.run_actor(Path(directory),**options)
                keys,_,progress=self.last
                self.assertEqual(len(keys),1 if 'stale_after' in options else 0)
                self.assertEqual(progress['keys_sent'],len(keys))

    def test_wrong_initial_target_is_rejected_before_capture_or_touch(self):
        original=dict(id='owned',session='a'*32,kind='new_profile',text='',inputType='ZhCNPreferred')
        for change in ({'session':'old'},{'kind':'address'},{'text':'not-empty'},{'inputType':'Number'}):
            with self.subTest(change=change):
                current,owns,tap,capture=Mock(),Mock(),Mock(),Mock()
                with self.assertRaises(AssertionError):keyboard.MeasuredChineseKeyboard(
                    {**original,**change},'a'*32,current,owns,tap,capture,{}).type_nihao()
                for boundary in (current,owns,tap,capture):boundary.assert_not_called()

    def test_prefilled_wait_and_actions_still_require_painted_keys(self):
        with tempfile.TemporaryDirectory() as directory:
            request=dict(id='owned',session='a'*32,kind='web_input',text='known-fixture',inputType='ZhCNPreferred')
            keys=[];progress={};path=Path(directory)/'capture';path.write_bytes(b'decoder boundary')
            actor=keyboard.MeasuredChineseKeyboard(request,request['session'],lambda:request,lambda:True,
                lambda x,y:keys.append((x,y)),lambda _:path,progress)
            with self.assertRaisesRegex(AssertionError,'Wait for'):actor.key((225,56))
            with patch.object(keyboard,'read_key_hashes',return_value=keyboard.KEY_HASHES):actor.wait()
            actor.key((225,56));self.assertEqual(keys,[(225,56)])
            with self.assertRaises(AssertionError):actor.type_nihao()

    def test_actual_pixel_reader_hashes_only_measured_regions_and_rejects_wrong_size(self):
        class Image:
            size=(960,266)
            def __enter__(self):return self
            def __exit__(self,*_):pass
            def convert(self,mode):self.mode=mode;return self
            def crop(self,box):
                self.box=box;return self
            def tobytes(self):return repr(self.box).encode()
        image=Image()
        # The decoder is the explicit boundary; real device captures exercise
        # this same reader with Pillow and the pinned default hashes.
        with patch.dict('sys.modules',{'PIL':type('PIL',(),{'Image':type('Decoder',(),{'open':staticmethod(lambda _:image)})})}):
            self.assertEqual(keyboard.read_key_hashes('/fixture'),tuple(
                hashlib.sha256(repr(box).encode()).hexdigest() for box in keyboard.KEY_REGIONS))
            self.assertEqual(image.mode,'RGB');image.size=(266,960)
            with self.assertRaisesRegex(AssertionError,'framework direction'):keyboard.read_key_hashes('/fixture')


if __name__=='__main__':unittest.main()
