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
"""Explicit capped allocator counters, not heap contents or a performance trial."""
import hashlib
import json
import math
import os
import re
import time
from memory_trace import read_trace_stream


LABELS=('idle','warm','end','released')


def allocator_summaries(data,dumps,renderer_pid):
    trace=json.loads(data)
    assert isinstance(trace,dict) and isinstance(trace.get('traceEvents'),list)
    assert isinstance(renderer_pid,str) and renderer_pid.isdecimal() and int(renderer_pid)>1
    assert dumps and set(dumps)<=set(LABELS)
    assert all(isinstance(value,str) and re.fullmatch(r'0x[0-9a-f]+',value) for value in dumps.values())
    assert len(set(dumps.values()))==len(dumps),'Repeated allocator dump identity'
    result={};exported_ids={};previous_end=-1
    for label in dumps:
        def marker(edge):
            values=[event.get('ts') for event in trace['traceEvents']
                if event.get('args',{}).get('sync_id')==f'pen-capture-memory-{label}-{edge}']
            assert len(values)==1 and type(values[0]) in (int,float) and math.isfinite(values[0]) and values[0]>=0, \
                'Missing/duplicate allocator clock marker'
            return values[0]
        begin,end=marker('begin'),marker('end')
        assert previous_end<=begin<=end,'Overlapping allocator windows'
        previous_end=end;groups={}
        for event in trace['traceEvents']:
            if event.get('ph')!='v' or type(event.get('pid')) is not int or event['pid']!=int(renderer_pid):continue
            at=event.get('ts')
            assert type(at) in (int,float) and math.isfinite(at),'Missing allocator timestamp'
            if not begin<=at<=end:continue
            uid=event.get('id')
            assert isinstance(uid,str) and re.fullmatch(r'0x[0-9a-f]+',uid),'Invalid exported allocator identity'
            allocators=event.get('args',{}).get('dumps',{}).get('allocators',{})
            assert isinstance(allocators,dict)
            rows=groups.setdefault(uid,{})
            for name,allocator in allocators.items():
                attrs=allocator.get('attrs',{});counters={}
                for key,value in attrs.items():
                    if value.get('type')!='scalar' or value.get('units') not in ('bytes','objects'):continue
                    raw=value.get('value')
                    assert isinstance(raw,str) and re.fullmatch(r'[0-9a-f]+',raw) and len(raw)<=16, 'Malformed allocator scalar'
                    counters[key]=dict(value=int(raw,16),units=value['units'])
                if not counters:continue
                assert name not in rows or rows[name]==counters,'Conflicting allocator dump fragments'
                rows[name]=counters
        assert len(groups)==1,'Missing or ambiguous allocator dump in clock window'
        uid,rows=next(iter(groups.items()))
        assert 'malloc' in rows and 'malloc/allocated_objects' in rows,'Missing Renderer malloc evidence: '+label
        result[label]=rows;exported_ids[label]=uid
    return dict(renderer_pid=renderer_pid,dumps=result,exported_dump_ids=exported_ids,complete=set(dumps)==set(LABELS),
        limits=['Allocator hierarchy, aliases and process counters overlap; never sum them.',
            'Allocation classes/retention are not allocation stacks, reachability or proof of a leak.',
            'Tracing/dumps add overhead; this is not a performance or ordinary-package sample.'])


class CaptureAllocatorTrace:
    def __init__(self,browser,path,renderer_pid):
        self.browser,self.path,self.renderer_pid=browser,path,renderer_pid
        self.active=False;self.dumps={};self.durations={};self.failure=None
        try:
            assert path.parent.is_dir() and not path.exists() and not path.is_symlink()
            assert isinstance(renderer_pid,str) and renderer_pid.isdecimal() and int(renderer_pid)>1
            browser.call('Tracing.start',{'transferMode':'ReturnAsStream','streamFormat':'json',
                'traceConfig':{'recordMode':'recordUntilFull','traceBufferSizeInKb':4096,
                    'enableSampling':False,'enableSystrace':False,
                    'includedCategories':['disabled-by-default-memory-infra'],'excludedCategories':['*'],
                    'memoryDumpConfig':{'triggers':[]}}})
            self.active=True
        except BaseException:
            browser.close();raise

    def dump(self,label):
        assert self.active and label in LABELS and label not in self.dumps and len(self.dumps)<4
        began=time.monotonic()
        self.browser.call('Tracing.recordClockSyncMarker',{'syncId':f'pen-capture-memory-{label}-begin'})
        value=self.browser.call('Tracing.requestMemoryDump',{'levelOfDetail':'light','deterministic':False})
        assert value.get('success') is True and isinstance(value.get('dumpGuid'),str) and \
            re.fullmatch(r'0x[0-9a-f]+',value['dumpGuid']),'Allocator dump failed'
        assert value['dumpGuid'] not in self.dumps.values(),'Repeated allocator dump identity'
        self.dumps[label]=value['dumpGuid']
        self.browser.call('Tracing.recordClockSyncMarker',{'syncId':f'pen-capture-memory-{label}-end'})
        self.durations[label]=time.monotonic()-began

    def finish(self):
        assert self.active
        stage='export'
        try:
            data=read_trace_stream(self.browser,limit=16*1024*1024)
            fd=os.open(self.path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            with os.fdopen(fd,'wb') as stream:stream.write(data)
            stage='parse'
            return dict(allocator_summaries(data,self.dumps,self.renderer_pid),
                file=self.path.name,bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),
                requested_dumps=dict(self.dumps),dump_seconds=dict(self.durations),detail='light',
                trace_buffer_kib=4096,no_forced_gc=True,performance_accepted=False)
        except Exception as error:
            known={'Trace reports lost events','Trace exceeds bounded stream capacity','Missing trace stream',
                'Trace stream did not finish within export deadline',
                'Unexpected trace stream format'}
            message=str(error)
            self.failure=dict(stage=stage,kind=type(error).__name__,
                reason=message if message in known else 'unclassified diagnostic failure')
            raise
        finally:
            self.active=False;self.browser.close()
