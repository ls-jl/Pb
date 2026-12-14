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
"""Actual collector numeric checks; synthetic observations are not decoding."""
import copy
import unittest
from native_hevc_checks import validate_chroma,validate_webcodecs


class ChromaTests(unittest.TestCase):
    def fixture(self,format='BGRX'):
        expected=[dict(x=x,y=72,rgb=[220,60,20],yuv=[100,90,200]) for x in (72,136,200)]
        observed=[dict(x=p['x'],y=p['y'],observed=list(p['rgb' if format=='BGRX' else 'yuv']),error=0) for p in expected]
        return dict(format=format,chroma=observed),expected

    def test_real_comparison_uses_host_oracle_and_output_representation(self):
        for format in ('BGRX','NV12','I420'):
            frame,expected=self.fixture(format)
            result=validate_chroma(frame,expected)
            self.assertTrue(result['verified']);self.assertEqual(result['max_error'],0)

    def test_claimed_success_cannot_hide_color_or_uv_swap(self):
        for format in ('BGRX','NV12','I420'):
            frame,expected=self.fixture(format)
            for sample in frame['chroma']:
                sample['observed']=sample['observed'][::-1] if format=='BGRX' else [100,200,90]
            with self.subTest(format=format),self.assertRaisesRegex(AssertionError,'chroma differs'):
                validate_chroma(frame,expected)

    def test_missing_position_nonfinite_and_incomplete_samples_are_refused(self):
        for change in ('missing','position','nan','short','format','oracle'):
            frame,expected=self.fixture()
            if change=='missing':frame['chroma'].pop()
            elif change=='position':frame['chroma'][0]['x']+=1
            elif change=='nan':frame['chroma'][0]['observed'][0]=float('nan')
            elif change=='short':frame['chroma'][0]['observed'].pop()
            elif change=='format':frame['format']='P010'
            else:expected[0]['rgb'][0]=float('inf')
            with self.subTest(change=change),self.assertRaises(AssertionError):validate_chroma(frame,expected)


class WebCodecsIdentityTests(unittest.TestCase):
    def fixture(self,format='BGRX'):
        packed=format=='BGRX';frames=[];expected=[]
        for index in range(12):
            frame,colors=ChromaTests().fixture(format)
            luma=32+index*12;timestamp=index*100000
            frame.update(index=index,timestamp=timestamp,width=320,height=240,
                observed=[(luma-16)*255/219]*3 if packed else [luma])
            frames.append(frame);expected.append(dict(timestamp=timestamp,luma=luma,colors=colors))
        return dict(completed=True,error='',supported=True,main10=False,hevcEncoderSupported=False,
            decoded=12,frames=frames),dict(width=320,height=240,frames=expected)

    def test_complete_native_identity_set_and_async_pixel_completion(self):
        for format in ('BGRX','NV12','I420'):
            probe,fixture=self.fixture(format);probe['frames'].reverse()
            result=validate_webcodecs(probe,fixture)
            self.assertEqual(result['frames'],12);self.assertEqual(result['max_marker_error'],0)
            self.assertEqual(result['formats'],[format])

    def test_claimed_completion_cannot_hide_missing_stale_or_bad_pixels(self):
        mutations={
            'count':lambda p:p.update(decoded=11),
            'bool_count':lambda p:p.update(decoded=True),
            'missing':lambda p:p['frames'].pop(),
            'duplicate':lambda p:p['frames'].__setitem__(11,copy.deepcopy(p['frames'][10])),
            'index_bool':lambda p:p['frames'][0].update(index=False),
            'timestamp':lambda p:p['frames'][3].update(timestamp=200000),
            'timestamp_bool':lambda p:p['frames'][0].update(timestamp=False),
            'geometry':lambda p:p['frames'][0].update(width=240,height=320),
            'gray':lambda p:p['frames'][0].update(observed=[200]*3),
            'nan':lambda p:p['frames'][0].update(observed=[float('nan')]*3),
            'bool_pixel':lambda p:p['frames'][0].update(observed=[False]*3),
            'main10':lambda p:p.update(main10=True),
            'encoder':lambda p:p.update(hevcEncoderSupported=True),
            'error':lambda p:p.update(error='DecoderError'),
            'completed':lambda p:p.update(completed=False),
        }
        for name,change in mutations.items():
            probe,fixture=self.fixture();change(probe)
            with self.subTest(name=name),self.assertRaises(AssertionError):validate_webcodecs(probe,fixture)


if __name__=='__main__':unittest.main()
