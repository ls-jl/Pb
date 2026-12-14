# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Opt-in live native allocation samples; never a heap snapshot or policy."""
import hashlib
import json
import math
import os
import re


def profile_summary(profile):
    assert isinstance(profile,dict) and set(profile)=={'samples','modules'}
    samples,modules=profile['samples'],profile['modules']
    assert isinstance(samples,list) and len(samples)<=16384
    assert isinstance(modules,list) and len(modules)<=512
    native=[];synthetic=[]
    for sample in samples:
        assert set(sample)=={'size','total','stack'}
        assert all(type(sample[key]) in (int,float) and math.isfinite(sample[key]) and
            0<=sample[key]<=2**53 for key in ('size','total'))
        stack=sample['stack']
        assert isinstance(stack,list) and 0<len(stack)<=256
        assert all(isinstance(frame,str) and 0<len(frame)<=8192 for frame in stack)
        (synthetic if stack==['<V8 Heap>'] else native).append(sample)
    for module in modules:
        assert set(module)=={'name','uuid','baseAddress','size'}
        assert all(isinstance(module[key],str) and len(module[key])<=4096 for key in ('name','uuid','baseAddress'))
        assert re.fullmatch(r'(?:0x[0-9a-fA-F]+|[0-9]+)',module['baseAddress'])
        assert type(module['size']) in (int,float) and math.isfinite(module['size']) and 0<module['size']<=2**53
    return dict(native_samples=len(native),weighted_native_bytes=sum(sample['total'] for sample in native),
        synthetic_samples=len(synthetic),modules=len(modules),
        limits=['Weighted live allocation samples are estimates, not a census or exact RSS.',
            'Do not sum the same sample at every stack frame or add synthetic V8 heap to native totals.',
            'Unsymbolized stacks need matching ELF/module evidence; no owner inference from an address alone.',
            'Sampling/symbolization adds overhead; not a performance or ordinary-package result.'])


class CaptureNativeSamples:
    def __init__(self,client,output,pid,birth):
        assert output.is_dir() and pid.isdecimal() and int(pid)>1 and birth.isdecimal() and int(birth)>0
        self.client,self.output=client,output
        self.active=False
        self.receipt=dict(pid=pid,birth=birth,sampling_interval_bytes=65536,started=False,stopped=False,
            points={},performance_accepted=False,no_forced_gc=True)
        baseline=profile_summary(client.call('Memory.getAllTimeSamplingProfile')['profile'])
        assert baseline['native_samples']==0,'Do not reconfigure pre-existing native sampling'
        self.receipt['baseline_native_samples']=baseline['native_samples']
        self.receipt['baseline_synthetic_samples']=baseline['synthetic_samples']
        client.call('Memory.startSampling',{'samplingInterval':65536,'suppressRandomness':False})
        self.active=True;self.receipt['started']=True

    def snapshot(self,label):
        assert self.active and label in ('warm','high-heap','end','released','collected') and label not in self.receipt['points']
        path=self.output/('capture-native-'+label+'.json')
        assert not path.exists() and not path.is_symlink()
        profile=self.client.call('Memory.getSamplingProfile')['profile']
        data=json.dumps(profile,separators=(',',':')).encode()
        assert len(data)<=16*1024*1024,'Native allocation profile exceeds capacity'
        fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,'wb') as stream:stream.write(data)
        summary=profile_summary(profile)
        self.receipt['points'][label]=dict(summary,file=path.name,bytes=len(data),
            sha256=hashlib.sha256(data).hexdigest())

    def observe_heap(self,sample,read_memory):
        """Capture one diagnostic high-water checkpoint, never trigger collection."""
        assert self.active
        memory=sample['resources']['renderer_memory']
        assert memory['pid']==self.receipt['pid'] and memory['birth']==self.receipt['birth'], \
            'Native allocation checkpoint changed Renderer identity'
        at=sample['at'];before=memory['heap_bytes']['embedderHeapUsedSize']
        assert all(type(value) in (int,float) and math.isfinite(value) and value>=0
            for value in (at,before)),'Invalid high-heap observation'
        threshold=6*1024*1024
        if 'high-heap' in self.receipt['points'] or before<threshold:return False
        self.snapshot('high-heap')
        after=read_memory()['heap_bytes']['embedderHeapUsedSize']
        assert type(after) in (int,float) and math.isfinite(after) and after>=0
        self.receipt['high_heap_observation']=dict(threshold_bytes=threshold,observed_at=at,
            before_bytes=before,after_bytes=after,counter_decreased_after_capture=after<before/2,
            atomic=False,limits=['Diagnostic trigger only, not a memory budget or acceptance threshold.',
                'Sequential counters may straddle reclamation; allocation stacks are not retaining roots.'])
        return True

    def collect_stopped(self,read_memory,sources_idle):
        """One explicit post-stop control; never part of the ordinary sampler."""
        assert self.active and 'released' in self.receipt['points']
        assert 'collection_diagnostic' not in self.receipt,'Never repeat a requested diagnostic collection'
        assert sources_idle() is True,'Collection diagnostic requires stopped physical sources'
        before=read_memory()
        value=before['heap_bytes']['embedderHeapUsedSize']
        assert type(value) in (int,float) and math.isfinite(value) and value>=0
        record=dict(requested=True,completed=False,production_accepted=False,atomic=False,
            before=before,limits=['Explicit one-shot collection after Native Stop and before page reload.',
                'Reclaimability control only; not natural lifetime, retaining-root or performance acceptance.'])
        self.receipt['collection_diagnostic']=record
        # A failed RPC may already have queued collection. Record the attempt
        # before dispatch and never retry it or claim that no GC was requested.
        self.receipt['no_forced_gc']=False
        self.client.call('HeapProfiler.collectGarbage')
        after=read_memory()
        value=after['heap_bytes']['embedderHeapUsedSize']
        assert type(value) in (int,float) and math.isfinite(value) and value>=0
        record['after']=after
        self.snapshot('collected')
        assert sources_idle() is True,'Physical source restarted during diagnostic collection'
        record['completed']=True

    def close(self):
        if not self.active:return
        self.client.call('Memory.stopSampling')
        self.active=False;self.receipt['stopped']=True
