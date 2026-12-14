#!/usr/bin/env python3
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
import json
import unittest
import sys
from types import SimpleNamespace
from unittest.mock import patch

from cdp_client import Client


class Socket:
    def __init__(self, messages):
        self.messages = iter(messages)
        self.sent = []

    def send(self, message):
        self.sent.append(json.loads(message))

    def recv(self):
        return json.dumps(next(self.messages))

    def close(self):
        pass


class ClientTests(unittest.TestCase):
    def client(self,socket):
        module=SimpleNamespace(create_connection=lambda *args,**kwargs:socket)
        with patch.dict(sys.modules,{'websocket':module}):return Client('ws://127.0.0.1/test')

    def test_events_and_sensitive_resource_parts(self):
        socket = Socket([
            {'method': 'Media.playerCreated', 'params': {}},
            {'method': 'Network.responseReceived', 'params': {'response': {
                'url': 'https://user:password@example.test/code.wasm?token=secret#fragment',
                'mimeType': 'application/wasm', 'status': 200}}},
            {'method': 'Network.responseReceived', 'params': {'response': {
                'url': 'data:text/plain,private-body', 'mimeType': 'text/plain', 'status': 200}}},
            {'id': 1, 'result': {'ok': True}}])
        client=self.client(socket)
        client.capture_resources = True
        self.assertEqual(client.call('Page.enable'), {'ok': True})
        self.assertEqual(client.resources[0]['url'], 'https://example.test/code.wasm')
        self.assertEqual(client.resources[1]['url'], 'data:')
        self.assertEqual(len(client.events), 1)

    def test_trace_completion_and_stale_response(self):
        socket = Socket([{'id': 99, 'result': {}},
            {'method': 'Tracing.tracingComplete', 'params': {'stream': 'owned'}},
            {'id': 1, 'result': {}}])
        client=self.client(socket)
        client.call('Tracing.end')
        self.assertEqual(client.events[0]['params']['stream'], 'owned')

    def test_failure_capture_is_opt_in_bounded_and_metadata_only(self):
        failure={'method':'Network.loadingFailed','params':{'type':'Document','errorText':'net::ERR_BLOCKED_BY_CLIENT',
            'blockedReason':'inspector','url':'https://private.test/?token=secret','headers':{'Cookie':'secret'}}}
        socket=Socket([failure,{'id':1,'result':{}},*([failure]*130),{'id':2,'result':{}}])
        client=self.client(socket)
        client.call('Page.enable');self.assertEqual(client.failures,[])
        client.capture_failures=True;client.call('Page.getNavigationHistory')
        self.assertEqual(len(client.failures),128)
        self.assertEqual(client.failures[0],{'type':'Document','errorText':'net::ERR_BLOCKED_BY_CLIENT','blockedReason':'inspector'})

    def test_request_pauses_only_retain_explicit_fixture_urls(self):
        def event(url,identifier):return {'method':'Fetch.requestPaused','params':{'requestId':identifier,
            'request':{'url':url,'headers':{'Cookie':'secret'},'postData':'secret'}}}
        socket=Socket([event('https://fixture.test/?q=owned','owned-1'),
            event('https://user:secret@private.test/?token=secret','foreign-2'),{'id':1,'result':{}}])
        client=self.client(socket)
        client.capture_request_pauses=True;client.pause_url_allowlist={'https://fixture.test/?q=owned'}
        client.call('Page.getNavigationHistory')
        self.assertEqual(client.request_pauses,[{'id':'owned-1','url':'https://fixture.test/?q=owned','request_stage':True},
            {'id':'foreign-2','url':None,'request_stage':True}])


    def test_debugger_pause_capture_is_opt_in_and_metadata_only(self):
        pause={'method':'Debugger.paused','params':{'reason':'EventListener',
            'data':{'eventName':'listener:touchstart','url':'https://private.test/?token=secret'},
            'hitBreakpoints':['7:1','https://private.test/?token=secret'],
            'callFrames':[{'callFrameId':'-123.4.0','functionName':'_onTouchStart',
                'url':'https://private.test/?token=secret','scopeChain':[{'secret':'text'}]}]}}
        client=self.client(Socket([pause,{'id':1,'result':{}},pause,{'id':2,'result':{}}]))
        client.call('Page.enable');self.assertEqual(client.debugger_pauses,[])
        client.capture_debugger_pauses=True;client.call('Debugger.resume')
        self.assertEqual(client.debugger_pauses,[dict(reason='EventListener',event='listener:touchstart',
            breakpoints=['7:1'],frames=[dict(callFrameId='-123.4.0',functionName='_onTouchStart')])])
        self.assertNotIn('secret',str(client.debugger_pauses))

    def test_pause_queue_overflow_and_invalid_frame_metadata(self):
        event={'method':'Debugger.paused','params':{'callFrames':[{'callFrameId':'bad\nURL'},
               {'callFrameId':'good','functionName':'https://private.test/?token=secret'}]}}
        client=self.client(Socket([*([event]*34),{'id':1,'result':{}}]))
        client.capture_debugger_pauses=True;client.call('Debugger.resume')
        self.assertEqual(len(client.debugger_pauses),32)
        self.assertTrue(client.debugger_pause_overflow)
        self.assertEqual(client.debugger_pauses[0]['frames'],[dict(callFrameId='good',functionName='')])


if __name__ == '__main__':
    unittest.main()
