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
"""Run the real media collector with explicit CDP/HTTP/clock boundaries."""
import copy
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import cdp_client
import native_media_checks as collector


class Response:
    headers=SimpleNamespace(get_content_type=lambda:'text/html')
    def __enter__(self):return self
    def __exit__(self,*_):pass
    def read(self,_):return b'<!doctype html><title>controlled media</title>'


class Peer:
    def __init__(self,browser=False,stalled=False,no_echo=False,bad_color=False):
        self.browser=browser;self.stalled=stalled;self.no_echo=no_echo;self.bad_color=bad_color
        self.calls=[];self.events=[];self.closed=False;self.number=0

    def call(self,name,arguments=None):
        self.calls.append((name,arguments))
        if name=='Media.enable':return {}
        if name=='SystemInfo.getInfo':return {'gpu':{'featureStatus':{'gpu_compositing':'enabled'}}}
        expression=arguments['expression'];self.assert_expression(expression)
        if expression=='window.mediaColorSample()':
            if self.stalled or self.no_echo:return {'result':{'value':None}}
            return {'result':{'value':{'source':[33,150,243,255],
                'decoded':[255,255,255,255] if self.bad_color else [33,150,243,255]}}}
        self.number+=1
        state=dict(ready=True,mode='webrtc',trusted=True,started=True,error='',finished=False,
            phase='create_offer' if self.stalled else 'running',frames=0 if self.stalled else self.number*50,
            connection='new' if self.stalled else 'connected',remoteConnection='new' if self.stalled else 'connected',
            received=0 if self.no_echo else 8,echoed=0 if self.no_echo else 8,videoCodec='video/H264',
            decoded=self.number*40,audioCodec='audio/opus',audioPackets=self.number*100,
            audioContext='running',audioRms=.01,width=320,height=180)
        return {'result':{'value':state}}

    @staticmethod
    def assert_expression(value):
        assert value in ('window.mediaResult?.()','window.mediaResult()','window.mediaColorSample()'),value

    def close(self):self.closed=True


class MediaActivityOrderTests(unittest.TestCase):
    def run_case(self,**options):
        browser,page=Peer(browser=True),Peer(**options)
        def get_json(url):
            if url.endswith('/json/version'):return {'webSocketDebuggerUrl':'ws://browser'}
            assert url.endswith('/json/list')
            return [{'type':'page','webSocketDebuggerUrl':'ws://page','url':'http://127.0.0.1:49153/media-seat.html'}]
        def client(url):return browser if url=='ws://browser' else page
        evidence={}
        with patch.object(cdp_client,'get_json',side_effect=get_json), \
                patch.object(cdp_client,'Client',side_effect=client), \
                patch.object(collector.urllib.request,'build_opener',return_value=SimpleNamespace(open=lambda *a,**k:Response())), \
                patch.object(collector.time,'sleep'):
            try:
                collector.run_media_checks('http://127.0.0.1:19381','webrtc',True,lambda:None,
                    lambda:{'alsa':'state: RUNNING'},evidence,color=True)
            except AssertionError as error:
                return page,browser,copy.deepcopy(evidence),str(error)
        return page,browser,evidence,None

    def test_stalled_startup_reports_progress_before_attempting_empty_texture_readback(self):
        page,browser,evidence,error=self.run_case(stalled=True)
        self.assertIn('No sustained presented video frames',error)
        self.assertIn('create_offer',error)
        self.assertEqual(len(evidence['media_checks']['samples']),12)
        self.assertFalse(evidence['media_checks']['verified'])
        self.assertNotIn('window.mediaColorSample()',[args.get('expression') for _,args in page.calls if args])
        self.assertTrue(page.closed and browser.closed)

    def test_incomplete_datachannel_is_not_misreported_as_a_pixel_failure(self):
        page,browser,evidence,error=self.run_case(no_echo=True)
        self.assertIsNotNone(error)
        self.assertNotIn('window.mediaColorSample()',[args.get('expression') for _,args in page.calls if args])
        self.assertFalse(evidence['media_checks']['verified']);self.assertTrue(page.closed and browser.closed)

    def test_real_collector_still_requires_valid_pixels_for_advancing_media(self):
        page,browser,evidence,error=self.run_case()
        self.assertIsNone(error);self.assertTrue(evidence['media_checks']['verified'])
        self.assertTrue(evidence['media_checks']['color']['verified'])
        self.assertTrue(page.closed and browser.closed)

    def test_advancing_media_with_incorrect_pixels_is_still_rejected(self):
        page,browser,evidence,error=self.run_case(bad_color=True)
        self.assertIsNotNone(error);self.assertFalse(evidence['media_checks']['verified'])
        self.assertIn('window.mediaColorSample()',[args.get('expression') for _,args in page.calls if args])
        self.assertTrue(page.closed and browser.closed)


if __name__=='__main__':unittest.main()
