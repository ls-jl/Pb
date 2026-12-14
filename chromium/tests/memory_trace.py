# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Explicit, capped MemoryInfra diagnostics; not used in performance samples."""
import base64
import json
import time


def source_dumps(trace, labels):
    events=trace.get('traceEvents',[])
    markers={label:next((e['ts'] for e in events if
        e.get('args',{}).get('sync_id')=='pen-memory-'+label),None) for label in labels}
    if any(value is None for value in markers.values()):
        raise RuntimeError('Memory trace is missing explicit clock markers')
    output={}
    ordered=sorted(markers.items(),key=lambda item:item[1])
    for index,(label,start) in enumerate(ordered):
        end=ordered[index+1][1] if index+1<len(ordered) else float('inf')
        groups={}
        for event in events:
            attrs=event.get('args',{}).get('dumps',{}).get('allocators',{}).get('parkable_strings',{}).get('attrs')
            if event.get('ph')!='v' or not attrs or not start<=event['ts']<end: continue
            group=groups.setdefault(str(event.get('id')),{'at':event['ts'],'rows':{}})
            group['at']=min(group['at'],event['ts'])
            group['rows'][event['pid']]={'pid':event['pid'],**{key:int(attrs[key]['value'],16) for key in
                ('original_size','uncompressed_size','compressed_size') if key in attrs}}
        if not groups: raise RuntimeError('No parkable source dump for '+label)
        output[label]=list(min(groups.values(),key=lambda group:group['at'])['rows'].values())
    return output


class MemoryTrace:
    def __init__(self, browser):
        self.browser = browser
        self.dumps = {}
        browser.call('Tracing.start', {'categories':'-*,disabled-by-default-memory-infra',
                                      'transferMode':'ReturnAsStream'})

    def dump(self, label):
        self.browser.call('Tracing.recordClockSyncMarker',{'syncId':'pen-memory-'+label})
        result = self.browser.call('Tracing.requestMemoryDump', {'levelOfDetail':'detailed',
                                                               'deterministic':False})
        if not result.get('success'):
            raise RuntimeError('MemoryInfra dump failed: '+label)
        self.dumps[label] = result['dumpGuid']

    def finish(self, path):
        data=read_trace_stream(self.browser)
        path.write_bytes(data)
        trace=json.loads(data)
        return source_dumps(trace,self.dumps)


def read_trace_stream(browser, limit=32*1024*1024, expected_format=None, end_issued=False):
    """Stop tracing and close the bounded CDP stream even on loss/decoding errors."""
    assert type(end_issued) is bool
    if not end_issued:browser.call('Tracing.end')
    deadline=time.monotonic()+15
    complete=None
    for index,event in enumerate(browser.events):
        if event.get('method')=='Tracing.tracingComplete':
            complete=browser.events.pop(index)['params'];break
    while complete is None and time.monotonic()<deadline:
        event=json.loads(browser.socket.recv())
        if event.get('method')=='Tracing.tracingComplete':complete=event['params']
    if not complete or not complete.get('stream'):raise RuntimeError('Missing trace stream')
    handle=complete['stream'];data=bytearray()
    read_deadline=time.monotonic()+30
    try:
        if complete.get('dataLossOccurred'):raise RuntimeError('Trace reports lost events')
        if expected_format and complete.get('traceFormat')!=expected_format:raise RuntimeError('Unexpected trace stream format')
        while True:
            if time.monotonic()>=read_deadline:raise TimeoutError('Trace stream did not finish within export deadline')
            block=browser.call('IO.read',{'handle':handle,'size':65536})
            chunk=base64.b64decode(block['data'],validate=True) if block.get('base64Encoded') else block['data'].encode()
            if len(data)+len(chunk)>limit:raise RuntimeError('Trace exceeds bounded stream capacity')
            data.extend(chunk)
            if block.get('eof'):break
    except Exception:
        try:browser.call('IO.close',{'handle':handle})
        except Exception:pass
        raise
    browser.call('IO.close',{'handle':handle})
    return bytes(data)
