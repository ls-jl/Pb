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
"""Exercise the real ephemeral HTTP protocol; no Chrome/device required."""
import json
from pathlib import Path
import tempfile
import unittest
import urllib.error
import urllib.request

from native_media_checks import start_fixture_server
from native_remote_rtc import RTCSignaling


class RemoteSignalingTest(unittest.TestCase):
    def setUp(self):
        self.directory=tempfile.TemporaryDirectory()
        root=Path(self.directory.name)
        for name in ('remote-rtc-seat.html','test-720p30.mp4'):(root/name).write_text('fixture')
        self.signaling=RTCSignaling()
        self.server,self.thread=start_fixture_server(root,'http://127.0.0.1:0/',
            ('remote-rtc-seat.html','test-720p30.mp4'),signaling=self.signaling)
        self.endpoint='http://127.0.0.1:'+str(self.server.server_port)
        self.opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.thread.join(timeout=3)
        self.assertFalse(self.thread.is_alive());self.directory.cleanup()

    def request(self,path,value=None):
        request=urllib.request.Request(self.endpoint+path,data=None if value is None else json.dumps(value).encode(),
            headers={} if value is None else {'Content-Type':'application/json'})
        with self.opener.open(request,timeout=3) as response:
            self.assertEqual(response.headers['Cache-Control'],'no-store')
            return json.load(response)

    def denied(self,path,code,value=None):
        with self.assertRaises(urllib.error.HTTPError) as caught:self.request(path,value)
        self.assertEqual(caught.exception.code,code);caught.exception.close()

    def test_single_session_messages_are_immutable_and_old_navigation_is_invalidated(self):
        session=self.signaling.begin();path='/_rtc/'+session+'/'
        self.assertEqual(self.request(path+'offer'),dict(ready=False,value=None))
        offer=dict(type='offer',sdp='v=0\r\ntest-offer')
        self.assertTrue(self.request(path+'offer',offer)['accepted'])
        self.assertEqual(self.request(path+'offer'),dict(ready=True,value=offer))
        self.assertTrue(self.request(path+'offer',offer)['accepted'])
        self.denied(path+'offer',400,dict(offer,sdp='v=0\r\ndifferent'))
        self.denied(path+'answer',400,offer)
        answer=dict(type='answer',sdp='v=0\r\ntest-answer')
        self.assertTrue(self.request(path+'answer',answer)['accepted'])
        self.signaling.begin()
        self.denied(path+'offer',404)
        self.denied(path+'answer',404,answer)

    def test_sender_summary_is_separate_and_payloads_are_bounded(self):
        session=self.signaling.begin();path='/_rtc/'+session+'/'
        self.denied(path+'sender',400,{'mode':'webrtc','role':'receiver'})
        for frames in (1,2):
            state={'mode':'webrtc','role':'sender','encoded':frames}
            self.assertTrue(self.request(path+'sender',state)['accepted'])
            self.assertEqual(self.request(path+'sender')['value'],state)
        self.denied(path+'offer',400,{'type':'offer','sdp':'x'*98304})
        for name in ('private','offer/extra','../offer'):self.denied(path+name,404)
        self.denied('/_rtc/'+'f'*32+'/offer',404)

    def test_trickle_candidates_are_bounded_append_only_and_session_scoped(self):
        session=self.signaling.begin();path='/_rtc/'+session+'/'
        candidate={'candidate':'candidate:test','sdpMid':'0','sdpMLineIndex':0,'usernameFragment':'test'}
        self.assertEqual(self.request(path+'receiver_ice'),dict(ready=False,value=None))
        for value in ([candidate],[candidate,None]):
            self.assertTrue(self.request(path+'receiver_ice',value)['accepted'])
            self.assertEqual(self.request(path+'receiver_ice')['value'],value)
        self.denied(path+'receiver_ice',400,[candidate])
        self.assertEqual(self.request(path+'sender_ice'),dict(ready=False,value=None))
        for bad in ([False],[dict(candidate,sdpMLineIndex=True)],[dict(candidate,candidate='x'*8193)],[None]*65):
            self.denied(path+'sender_ice',400,bad)
        self.assertTrue(self.request(path+'sender_ice',[candidate])['accepted'])
        self.signaling.begin()
        self.denied(path+'sender_ice',404)


if __name__=='__main__':unittest.main()
