#!/usr/bin/env python3
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Small bounded CDP client shared by private device probes."""
import json
import re
import time
import urllib.parse
import urllib.request

def get_json(url):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(url, timeout=5) as response:
        return json.load(response)


class Client:
    def __init__(self, url):
        import websocket
        self.socket = websocket.create_connection(url, timeout=10, suppress_origin=True,
                                                   http_proxy_host=None)
        self.sequence = 0
        self.events = []
        self.resources = []
        self.capture_resources = False
        self.capture_failures = False
        self.failures = []
        self.capture_request_pauses = False
        self.pause_url_allowlist = set()
        self.request_pauses = []
        self.capture_debugger_pauses = False
        self.debugger_pauses = []
        self.debugger_pause_overflow = False

    def record_debugger_pause(self, reply):
        """Opt-in control metadata only: no URLs, scopes, values or source text."""
        if not self.capture_debugger_pauses or reply.get('method')!='Debugger.paused':
            return False
        if len(self.debugger_pauses)>=32:
            self.debugger_pause_overflow=True
            return True
        params=reply.get('params',{})
        token=lambda value: value if isinstance(value,str) and re.fullmatch(r'[A-Za-z0-9_.:-]{1,128}',value) else None
        frames=[]
        for frame in params.get('callFrames',[])[:8]:
            identifier=token(frame.get('callFrameId'))
            if identifier:
                name=frame.get('functionName','')
                frames.append(dict(callFrameId=identifier,functionName=name if isinstance(name,str) and
                    re.fullmatch(r'[A-Za-z0-9_.$ :<>-]{0,96}',name) else ''))
        self.debugger_pauses.append(dict(frames=frames,reason=token(params.get('reason')),
            event=token(params.get('data',{}).get('eventName')),
            breakpoints=[value for item in params.get('hitBreakpoints',[])[:16] if (value:=token(item))]))
        return True

    def call(self, method, params=None):
        self.sequence += 1
        sequence = self.sequence
        self.socket.send(json.dumps({'id': sequence, 'method': method, 'params': params or {}}))
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            reply = json.loads(self.socket.recv())
            if reply.get('id') == sequence:
                if 'error' in reply:
                    raise RuntimeError(reply['error'])
                return reply.get('result', {})
            self.record_debugger_pause(reply)
            if reply.get('method', '').startswith('Media.') or reply.get('method') == 'Tracing.tracingComplete':
                self.events.append(reply)
            if self.capture_resources and reply.get('method') == 'Network.responseReceived':
                response = reply['params']['response']
                url = urllib.parse.urlsplit(response['url'])
                if len(self.resources) < 2000:
                    safe_url = (f'{url.scheme}://{url.hostname}{url.path[:1024]}'
                                if url.scheme in ('https', 'http') else f'{url.scheme}:')
                    self.resources.append({'url': safe_url,
                                           'mime': response['mimeType'],
                                           'status': response['status']})
            if self.capture_failures and reply.get('method') == 'Network.loadingFailed' and len(self.failures) < 128:
                params=reply.get('params',{})
                safe={}
                for key,pattern in (('errorText',r'net::ERR_[A-Z0-9_]{1,96}'),
                                    ('blockedReason',r'[A-Za-z_-]{1,64}'),('type',r'[A-Za-z]{1,32}')):
                    value=params.get(key)
                    if isinstance(value,str) and re.fullmatch(pattern,value):safe[key]=value
                self.failures.append(safe)
            if self.capture_request_pauses and reply.get('method') == 'Fetch.requestPaused' and len(self.request_pauses) < 32:
                params=reply.get('params',{})
                request=params.get('request',{})
                request_id=params.get('requestId','')
                self.request_pauses.append({
                    'id':request_id if isinstance(request_id,str) and re.fullmatch(r'[A-Za-z0-9_.:-]{1,128}',request_id) else None,
                    'url':request.get('url') if request.get('url') in self.pause_url_allowlist else None,
                    'request_stage':'responseStatusCode' not in params and 'responseErrorReason' not in params})
        raise TimeoutError(method)

    def close(self):
        self.socket.close()
