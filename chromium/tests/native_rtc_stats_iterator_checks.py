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
"""Bounded held-iterator control, not a production GC/memory policy."""
import hashlib
import json
import math
import shlex
import time
import zipfile

ENGINES = {
    'd0872365bfb8d0272693f688bba5ff64d1a7ef5829dd81871a907322533e77a5': ('baseline','af59dea5aadcdd1001500521339e54d60900498c01e14bcd720e328013ab813e'),
    'e2efb4d556acc20f7ec87c7079a65ed226cdde0d96de9787ae088803ede5eca8': ('candidate','13e97e494f21d370a93bdd28b91ca3bee8dd08805b87c1df067937e619365431'),
}


def verify_archive(archive, receipt):
    assert receipt['test_url']=='http://127.0.0.1:49153/rotation-seat.html?gpu=1'
    assert receipt.get('diagnostic_timeout_seconds')==600
    with zipfile.ZipFile(archive) as package:
        raw=package.read('assets/browser-runtime/runtime-manifest.json')
        assert hashlib.sha256(raw).hexdigest()==receipt['runtime_manifest_sha256']
        manifest=json.loads(raw);engine=manifest['unstripped_content_sha256'];role,expected=ENGINES[engine]
        entries=[f for f in manifest['files'] if f['path']=='pen_browser'];assert len(entries)==1 and entries[0]['sha256']==expected
        with package.open('assets/browser-runtime/pen_browser') as stream:assert hashlib.file_digest(stream,'sha256').hexdigest()==expected
    return dict(role=role,engine_sha256=engine,stripped_sha256=expected,kind='held-stats-iterator-v1')


def validate_held(value, kind, size):
    assert value and type(value['version']) is int and value['version']==1 and value['kind']==kind and value['count']==400
    assert value['phase']=='held' and value['trusted'] is True and value['error']==''
    assert value['reports']==value['held']==800 and value['uniqueStamps']==[400,400]
    assert value['peersClosed'] is True and value['mediaCaptureUsed'] is False
    assert value['sent']==value['echoed']==8 and 2<=value['visibleMin']<=value['visibleMax']<=2000
    assert (value['width'],value['height'])==tuple(size)


def run_checks(endpoint, kind, shell, runtime, work, current, inject, output, evidence):
    from cdp_client import Client,get_json
    from capture_native_samples import CaptureNativeSamples
    from capture_trial_profile import capture_trial_profile
    from native_capture_frame_checks import capture_sources_idle
    from native_process_sample import stat_identity
    result=dict(kind=kind,natural_release_accepted=False,memory_reduction_accepted=False,performance_accepted=False,
        released_point_means='Native peers closed; JS iterators intentionally retained, not all backing released')
    evidence['rtc_stats_iterator']=result
    profile=capture_trial_profile('y07');q=shlex.quote
    def owned():
        assert shell('cat '+q(work+'/browser-session')).strip()==current['session'],'Stats session changed'
        assert shell('cat '+q(work+'/gpu-profile')).strip()=='gpu','GPU became a CPU control'
    page=next(item for item in get_json(endpoint+'/json/list') if item['type']=='page')
    client=Client(page['webSocketDebuggerUrl']);sampler=None
    try:
        owned();url='http://127.0.0.1:49153/rtc-stats-seat.html?kind='+kind
        client.call('Page.navigate',{'url':url})
        def read():return client.call('Runtime.evaluate',{'expression':'window.statsIteratorProbe?.()','returnByValue':True})['result'].get('value')
        def wait(predicate,label,seconds=15):
            deadline=time.monotonic()+seconds
            while time.monotonic()<deadline:
                owned();value=predicate()
                if value:return value
                time.sleep(.2)
            raise AssertionError(label)
        wait(lambda:(v:=read()) and v['phase']=='ready','Stats fixture did not become ready')
        browser=Client(get_json(endpoint+'/json/version')['webSocketDebuggerUrl'])
        try:renderers=[str(p['id']) for p in browser.call('SystemInfo.getProcessInfo')['processInfo'] if p['type']=='renderer']
        finally:browser.close()
        assert len(renderers)==1,'Stats control requires one real Renderer'
        pid=renderers[0];assert shell('readlink /proc/'+pid+'/exe').strip()==runtime+'/pen_browser'
        identity=stat_identity(shell('cat /proc/'+pid+'/stat'));birth=identity['birth']
        result.update(pid=pid,birth=birth)
        def memory():
            owned();before=stat_identity(shell('cat /proc/'+pid+'/stat'))
            assert before['birth']==birth and before['state'] not in ('Z','T','t')
            value=client.call('Runtime.getHeapUsage')
            fields={k:value[k] for k in ('usedSize','totalSize','embedderHeapUsedSize','backingStorageSize')}
            assert all(type(v) in (int,float) and math.isfinite(v) and v>=0 for v in fields.values())
            assert stat_identity(shell('cat /proc/'+pid+'/stat'))['birth']==birth
            return dict(pid=pid,birth=birth,heap_bytes=fields)
        def sources_idle():
            v=read();validate_held(v,kind,(current['width'],current['height']-current['toolbar']))
            return capture_sources_idle(shell,profile)
        assert capture_sources_idle(shell,profile),'Do not start over pre-existing physical capture'
        sampler=CaptureNativeSamples(client,output,pid,birth);result['native_samples']=sampler.receipt
        result['warm_memory']=memory();sampler.snapshot('warm')
        inject('tap',(min(200,current['width']-20),current['toolbar']+106))
        def complete():
            value=read();assert not value.get('error'),'Stats fixture failed: '+value.get('error','')
            return value if value.get('phase')=='held' else None
        held=wait(complete,'Stats fixture did not finish',90)
        validate_held(held,kind,(current['width'],current['height']-current['toolbar']))
        result['held']=held;time.sleep(1)
        assert sources_idle(),'Native peers/source state did not settle'
        sampler.snapshot('released')
        sampler.collect_stopped(memory,sources_idle)
        assert client.call('Runtime.evaluate',{'expression':'window.verifyStatsIterators()','returnByValue':True})['result']['value'] is True
        result['after_gc']=read();validate_held(result['after_gc'],kind,(current['width'],current['height']-current['toolbar']))
        assert result['after_gc']['verified'] is True
        assert client.call('Runtime.evaluate',{'expression':'window.releaseStatsIterators()','returnByValue':True})['result']['value'] is True
        result['released']=read();assert result['released']['phase']=='released' and result['released']['held']==0
        result['accepted']='component-behavior-only'
    finally:
        try:
            if sampler:sampler.close()
        finally:client.close()
