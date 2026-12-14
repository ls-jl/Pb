# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Real capture -> bounded recording or local RTP -> actual decode, no saved media."""
import re
import shlex
import time
import math
import sys
from miniapp_rotation_trial import raw_point
from native_capture_audio_checks import mic_path


def validate_encoder_colors(probe):
    from native_hevc_checks import validate_chroma
    reference=[dict(x=72,y=72,yuv=[100,90,200],rgb=[226,66,16]),
        dict(x=136,y=72,yuv=[145,80,60],rgb=[28,196,48]),
        dict(x=200,y=72,yuv=[80,200,100],rgb=[23,72,226])]
    samples=probe.get('colorSamples')
    assert isinstance(samples,list) and len(samples)==24,'Missing H264 encoded color frames'
    assert all(type(s.get('index')) is int for s in samples)
    assert sorted(s['index'] for s in samples)==list(range(24)),'Repeated or missing encoded color frame'
    checks=[validate_chroma(sample,reference) for sample in samples]
    return dict(verified=True,frames=24,patches_per_frame=3,max_error=max(c['max_error'] for c in checks))


def check_capture_gpu(endpoint,scope):
    """Check real GPU state and pixels; mappings alone do not prove composition."""
    from cdp_client import Client,get_json
    from collect_gpu_scope import validate
    validate(scope['processes'],'scoped')
    browser=Client(get_json(endpoint+'/json/version')['webSocketDebuggerUrl'])
    try:gpu=browser.call('SystemInfo.getInfo')['gpu']
    finally:browser.close()
    assert gpu['featureStatus']['gpu_compositing']=='enabled',gpu
    page=next(page for page in get_json(endpoint+'/json/list') if page['type']=='page')
    client=Client(page['webSocketDebuggerUrl'])
    try:
        probe=client.call('Runtime.evaluate',{'expression':'''(()=>{
          const canvas=document.createElement('canvas');canvas.width=canvas.height=16;
          const gl=canvas.getContext('webgl');if(!gl)return {error:'no-webgl'};
          const debug=gl.getExtension('WEBGL_debug_renderer_info');
          const renderer=debug?gl.getParameter(debug.UNMASKED_RENDERER_WEBGL):'';
          gl.clearColor(0.25,0.5,0.75,1);gl.clear(gl.COLOR_BUFFER_BIT);
          const pixels=new Uint8Array(4);gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,pixels);
          const error=gl.getError();gl.getExtension('WEBGL_lose_context')?.loseContext();
          return {renderer,pixels:Array.from(pixels),error};
        })()''','returnByValue':True})['result'].get('value')
    finally:client.close()
    assert probe and 'Mali' in probe.get('renderer','') and probe['error']==0,probe
    assert all(abs(a-b)<=1 for a,b in zip(probe['pixels'],[64,128,191,255])) and len(probe['pixels'])==4,probe
    return {'gpu':gpu,'webgl':probe,'scope':scope}


def capture_renderer_memory(client):
    """Read counters only: no heap snapshot, forced GC or retained remote objects."""
    heap=client.call('Runtime.getHeapUsage')
    dom=client.call('Memory.getDOMCounters')
    fields=('usedSize','totalSize','embedderHeapUsedSize','backingStorageSize')
    assert all(type(heap.get(key)) in (int,float) and math.isfinite(heap[key]) and heap[key]>=0
        for key in fields),'Incomplete Renderer heap counters'
    assert heap['usedSize']<=heap['totalSize'],'Invalid Renderer heap capacity'
    assert all(type(dom.get(key)) is int and dom[key]>=0 for key in ('documents','nodes','jsEventListeners')), \
        'Incomplete Renderer DOM counters'
    return dict(heap_bytes={key:heap[key] for key in fields},
        dom={key:dom[key] for key in ('documents','nodes','jsEventListeners')},
        limits=['Target/isolate counters are not whole-process allocator ownership.',
            'Heap, embedder and backing-storage fields may overlap; do not sum them.',
            'Counters and proc memory are sequential non-atomic observations; no GC requested.'])


def capture_soak_metrics(samples,seconds,complete=True,steady_release=False):
    assert type(seconds) is int and seconds in (60,900) and samples,'Explicit bounded soak required'
    previous=None;identities=None
    for sample in samples:
        at=sample['at'];state=sample['state'];resources=sample['resources']
        assert type(at) in (int,float) and math.isfinite(at) and at>=0
        assert state['phase']=='live' and not state['error'] and not state['guardFired'] and not state['sourceEnded']
        assert state['trusted'] is True and state['liveTracks']==2
        assert state['configuration']['rtcSoakSeconds']==seconds
        assert state['connection']==state['remoteConnection']=='connected'
        assert state['outbound']['codec'].lower()==state['inbound']['codec'].lower()=='video/h264'
        assert 'PenMppVideoEncoder' in state['outbound']['encoder'] and state['outbound']['powerEfficient'] is True
        assert 'PenMppVideoDecoder' in state['inbound']['decoder'] and state['audioInbound']['codec'].lower()=='audio/opus'
        for value in (state['outbound'],state['inbound'],state['frame']):
            assert type(value['width']) is int and type(value['height']) is int
            assert 0<value['width']<=640 and 0<value['height']<=480
        counters=[state['outbound']['frames'],state['inbound']['frames'],state['decodedFrames'],
            state['decodedAudioFrames'],state['audioInbound']['packets']]
        assert all(type(value) is int and value>0 for value in counters)
        assert type(state['sent']) is int and 8<state['sent']==state['received']==state['echoed']
        gpu=resources['gpu']
        assert gpu['descriptor_census']=='complete' and gpu['descriptor_method']=='native-proc-v1'
        for field in ('fd_count','named_dma_buf_fds','mpp_fds'):
            assert type(gpu[field]) is int and 0<=gpu[field]<=gpu['fd_count']
        assert gpu['mpp_fds']>0
        assert all(type(resources[field]) is int and resources[field]>=0 for field in ('pss_kb','swap_pss_kb'))
        assert resources['pss_kb']+resources['swap_pss_kb']<=640*1024
        assert type(resources['system']['MemAvailable']) is int and resources['system']['MemAvailable']>=80*1024
        cohort={role:sorted((pid,row['birth']) for pid,row in resources['processes'].items() if row['role']==role)
            for role in ('browser','renderer','weston','supervisor','gpu')}
        assert all(cohort.values())
        assert cohort['gpu']==[(gpu['pid'],gpu['birth'])]
        if identities is None:identities=cohort
        else:assert cohort==identities,'Media pipeline process identity changed during soak'
        if previous:
            assert 0<at-previous['at']<=10,'Missing bounded soak observation interval'
            old=previous['state']
            assert all(new>before for new,before in zip(counters,[old['outbound']['frames'],old['inbound']['frames'],
                old['decodedFrames'],old['decodedAudioFrames'],old['audioInbound']['packets']])), 'Media stopped progressing'
            assert state['sent']>old['sent'],'No new round-trip heartbeat'
        previous=sample
    elapsed=samples[-1]['at']-samples[0]['at']
    warm=[row for row in samples if row['at']>=samples[0]['at']+10]
    growth=None
    floor_growth=None
    if warm:
        first=warm[0]
        growth=dict(gpu_fds=max(s['resources']['gpu']['fd_count'] for s in warm)-first['resources']['gpu']['fd_count'],
            named_dma_buf_fds=max(s['resources']['gpu']['named_dma_buf_fds'] for s in warm)-first['resources']['gpu']['named_dma_buf_fds'],
            pss_swap_kib=max(s['resources']['pss_kb']+s['resources']['swap_pss_kb'] for s in warm)-
                first['resources']['pss_kb']-first['resources']['swap_pss_kb'])
        if steady_release and len(warm)>=3:
            def floor(group):
                return dict(gpu_fds=min(s['resources']['gpu']['fd_count'] for s in group),
                    named_dma_buf_fds=min(s['resources']['gpu']['named_dma_buf_fds'] for s in group),
                    pss_swap_kib=min(s['resources']['pss_kb']+s['resources']['swap_pss_kb'] for s in group))
            baseline=floor(warm[:3]);windows=[floor(warm[i:i+3]) for i in range(len(warm)-2)]
            floor_growth={key:max(row[key] for row in windows)-baseline[key] for key in baseline}
            assert floor_growth['gpu_fds']<=8 and floor_growth['named_dma_buf_fds']<=4 and floor_growth['pss_swap_kib']<=32*1024, 'Sustained active resource floor exceeded'
        elif not steady_release:
            assert growth['gpu_fds']<=8 and growth['named_dma_buf_fds']<=4 and growth['pss_swap_kib']<=32*1024,'Soak resource plateau exceeded'
    if complete:
        assert seconds<=elapsed<=seconds+10 and len(samples)>=seconds//10+1 and growth is not None
        assert not steady_release or floor_growth is not None
    first_state=samples[0]['state'];last_state=samples[-1]['state']
    return dict(requested_seconds=seconds,observed_seconds=elapsed,samples=len(samples),growth=growth,
        resource_policy='steady-active-plus-required-release-v2' if steady_release else 'strict-active-v1',floor_growth=floor_growth,
        encoded_fps=(last_state['outbound']['frames']-first_state['outbound']['frames'])/elapsed if elapsed else None,
        decoded_fps=(last_state['inbound']['frames']-first_state['inbound']['frames'])/elapsed if elapsed else None,
        video_sizes=sorted({(s['state']['outbound']['width'],s['state']['outbound']['height']) for s in samples}),
        pss_swap_kib_range=[min(s['resources']['pss_kb']+s['resources']['swap_pss_kb'] for s in samples),
            max(s['resources']['pss_kb']+s['resources']['swap_pss_kb'] for s in samples)],
        complete=complete,limits=['Diagnostic same-browser loopback, not independent transport or physical video quality.',
            'Complete non-atomic FD census counts descriptors, not unique DMA-BUF allocations.',
            'Fixed ten-second warm-up and bounded plateau are not universal leak or performance proof.'])


def run_capture_rtc_soak(read,ping,resources,seconds,result,clock=time.monotonic,sleep=time.sleep,require_release=False,on_observation=None):
    assert seconds in (60,900)
    samples=[];result.update(samples=samples,completed=False)
    began=clock();next_due=began
    while True:
        sleep(max(0,next_due-clock()))
        ordinal=ping();assert type(ordinal) is int and ordinal>8,'No live DataChannel heartbeat'
        deadline=clock()+4
        while True:
            state=read()
            assert state and not state['error'] and not state['guardFired'] and state['phase']=='live'
            if state['sent']==state['received']==state['echoed']==ordinal:break
            assert clock()<deadline,'Soak heartbeat did not complete'
            sleep(.1)
        observed=resources();state=read()
        samples.append(dict(at=clock()-began,state=state,resources=observed))
        result['summary']=capture_soak_metrics(samples,seconds,complete=False,steady_release=require_release)
        if on_observation:on_observation(samples[-1])
        if samples[-1]['at']-samples[0]['at']>=seconds:break
        next_due=max(next_due+5,clock()+.1)
    result['summary']=capture_soak_metrics(samples,seconds,steady_release=require_release)
    result['continuous_window_complete']=True
    result['completed']=not require_release


def capture_release_evidence(sampler,idle,sleep=time.sleep):
    result=[]
    for index in range(3):
        assert idle(),'Physical source is still active; not released-phase evidence'
        sample=sampler();gpu=sample['gpu']
        from native_fd_snapshot import validate_dma_snapshot
        validate_dma_snapshot(gpu['dma_object_snapshot'],gpu['pid'],gpu['birth'])
        result.append(sample)
        if index<2:sleep(.2)
    return result


def validate_capture_release(before,after):
    from native_fd_snapshot import validate_dma_snapshot
    assert len(before)==len(after)==3,'Need three comparable idle-source observations per phase'
    ids=None;keys=set();before_memory=[];after_memory=[]
    for phase,rows in (('before',before),('after',after)):
        for row in rows:
            gpu=row['gpu'];detail=validate_dma_snapshot(gpu['dma_object_snapshot'],gpu['pid'],gpu['birth'])
            assert gpu['descriptor_census']=='complete' and gpu['descriptor_method']=='native-proc-v1'
            identity={role:sorted((pid,value['birth']) for pid,value in row['processes'].items() if value['role']==role)
                for role in ('browser','renderer','weston','supervisor','gpu')}
            assert all(identity.values())
            assert identity['gpu']==[(gpu['pid'],gpu['birth'])]
            if ids is None:ids=identity
            else:assert identity==ids,'Released-phase process replacement'
            objects={(value['device'],value['inode'],value['bytes']) for value in detail['dma_objects']}
            if phase=='before':keys.update(objects)
            else:assert objects<=keys,'New DMA-BUF export remains after source release'
            memory=row['pss_kb']+row['swap_pss_kb']
            assert memory<=640*1024 and row['system']['MemAvailable']>=80*1024
            (before_memory if phase=='before' else after_memory).append(memory)
    growth={key:max(row['gpu'][key] for row in after)-min(row['gpu'][key] for row in before)
        for key in ('fd_count','named_dma_buf_fds')}
    growth['pss_swap_kib']=max(after_memory)-min(before_memory)
    assert growth['fd_count']<=8 and growth['named_dma_buf_fds']<=4 and growth['pss_swap_kib']<=32*1024,'Released resource plateau exceeded'
    assert max(row['gpu']['mpp_fds'] for row in after)<=max(row['gpu']['mpp_fds'] for row in before),'MPP device ownership retained'
    return dict(verified=True,growth=growth,no_new_named_exports=True,
        limits=['Physical sources checked idle around collection; snapshots are not atomic.',
            'No additional recognized exports; not a census of every GEM handle or physical GPU allocation.'])


def run_capture_encode_checks(endpoint,shell,inject,work,evidence,profile,require_hardware=False,automatic_finalization=False,paused_finalization=False,rtc_soak_seconds=0,resource_sampler=None,object_checks=False,release_checks=False,heap_checks=False,allocator_trace_path=None,native_samples_output=None,gpu_loss_check=None,native_gc_diagnostic=False):
    assert type(rtc_soak_seconds) is int and rtc_soak_seconds in (0,60,900)
    assert not rtc_soak_seconds or require_hardware and resource_sampler
    assert not object_checks or rtc_soak_seconds and resource_sampler
    assert not release_checks or object_checks
    assert not heap_checks or object_checks
    assert allocator_trace_path is None or heap_checks
    assert native_samples_output is None or heap_checks and allocator_trace_path is None
    assert not native_gc_diagnostic or (rtc_soak_seconds==60 and native_samples_output is not None and release_checks), \
        'One-shot collection requires the explicit short, stopped-source native diagnostic'
    assert gpu_loss_check is None or require_hardware and not rtc_soak_seconds,'GPU loss needs isolated native encoding'
    from cdp_client import Client,get_json
    target=next(page for page in get_json(endpoint+'/json/list') if page['type']=='page')
    client=Client(target['webSocketDebuggerUrl'])
    result={'cases':[],'hardware_encoder_accepted':False,'raw_media_saved':False,
        'encoded_media_saved':False,'media_network_scope':'same-browser loopback ICE only','completed':False,
        'automatic_finalization':automatic_finalization,'paused_finalization':paused_finalization}
    assert not paused_finalization or automatic_finalization
    evidence['capture_encoding']=result
    if native_gc_diagnostic:result['explicit_stopped_gc_diagnostic']=True
    allocator_trace=None;native_samples=None
    if heap_checks:
        original_sampler=resource_sampler
        def resource_sampler():
            value=original_sampler()
            renderers=[(pid,row['birth']) for pid,row in value['processes'].items() if row['role']=='renderer']
            assert len(renderers)==1,'Heap attribution requires the isolated single-renderer fixture'
            value['renderer_memory']=dict(pid=renderers[0][0],birth=renderers[0][1],
                **capture_renderer_memory(client))
            return value
        result['heap_diagnostics']=True
    start_offset=0
    def read():return client.call('Runtime.evaluate',{'expression':'window.captureEncodingProbe?.()','returnByValue':True})['result'].get('value')
    def log():return shell('cat '+shlex.quote(work+'/chromium.log'))
    def wait(check,label,seconds=10):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            value=check()
            state=read()
            assert not state or (not state['error'] and not state['guardFired']),state
            if value:return value
            time.sleep(.1)
        result['failure_state']=read()
        raise AssertionError(label)
    def tap(x,y):
        x,y=raw_point(x,y,*profile.screen,profile.crop);inject(f'tap {x} {y}')
    def start(mode,codec):
        nonlocal start_offset
        def admitted():
            rows=re.findall(r'Pen diagnostic touch gate: (enabled|blocked) reason=([^\s]+)',
                shell('cat '+shlex.quote(work+'/weston.log')))
            return rows and rows[-1]==('enabled','clear')
        wait(admitted,'Native input admission not ready before capture tap',seconds=15)
        wait(lambda:(state:=read()) and state['phase']=='idle' and state,'No fresh encoder fixture')
        finalization='automatic' if automatic_finalization else 'explicit'
        duration=rtc_soak_seconds if mode=='rtc' and codec=='h264' else 0
        fault='true' if gpu_loss_check is not None and mode=='rtc' and codec=='h264' else 'false'
        expression=f'window.configureCaptureEncoding("{mode}","{codec}",{profile.size[0]},{profile.size[1]},"{finalization}",{duration},{fault})'
        assert client.call('Runtime.evaluate',{'expression':expression,'returnByValue':True})['result'].get('value') is True
        state=read();support=state['support']
        supported=bool(support['record'][codec]) if mode=='record' else 'video/'+codec in support['rtc']
        if not supported:
            assert not (require_hardware and codec=='h264'),support
            return {'mode':mode,'codec':codec,'outcome':'unsupported','support':support}
        offset=len(log());r=state['control'];tap(r['x']+r['width']/2,profile.inset+r['y']+r['height']/2)
        start_offset=offset
        def geometry():
            rows=re.findall(r'Pen capture consent layout id=\d+ allow=([\d,]+) deny=[\d,]+',log()[offset:])
            return rows[-1] if rows else None
        row=wait(geometry,'No fresh native encoding consent');x,y,w,h=map(int,row.split(','));tap(x+w/2,y+h/2)
        state=wait(lambda:(s:=read()) and s['phase']=='live' and s,'Encoder did not start')
        assert state['trusted'] and state['liveTracks']==2 and not state['sourceEnded'],state
        assert (state['nativeSettings']['width'],state['nativeSettings']['height'])==profile.size,state
        video=state['settings']['video']
        assert 0<video['width']<=640 and 0<video['height']<=480 and 0<video['frameRate']<=10,state
        assert 'Pen capture permission result granted=1 mask=3' in log()[offset:]
        assert mic_path(shell,profile.card)=='Main Mic'
        return None
    def stop():
        rows=re.findall(r'Pen capture indicator started=1 bounds=([\d,]+) mask=3',log());assert rows
        x,y,w,h=map(int,rows[-1].split(','));tap(x+w/2,y+h/2)
        wait(lambda:(s:=read()) and s['sourceEnded'] and s['phase']=='completed' and s,'Native Stop did not finish encoder ownership')
        wait(lambda:shell('cat '+profile.status).strip()=='closed','Encoder left PCM open')
        wait(lambda:mic_path(shell,profile.card)=='MIC OFF','Encoder left microphone route active')
        return read()
    def released():
        from native_capture_frame_checks import capture_sources_idle
        if native_samples:native_samples.close()
        client.call('Page.reload',{})
        wait(lambda:(s:=read()) and s['phase']=='idle' and s,'No fresh idle document for resource release')
        wait(lambda:capture_sources_idle(shell,profile),'Native source release did not complete')
        return capture_release_evidence(resource_sampler,lambda:capture_sources_idle(shell,profile))
    def sample_native_end():
        if native_samples and 'end' not in native_samples.receipt['points']:native_samples.snapshot('end')
    def sample_native_released(allow_collection=False):
        if native_samples:
            try:
                native_samples.snapshot('released')
                if allow_collection:
                    from native_capture_frame_checks import capture_sources_idle
                    def idle():
                        state=read()
                        return bool(state and state['phase']=='completed' and state['sourceEnded'] and
                            state['liveTracks']==0 and capture_sources_idle(shell,profile))
                    native_samples.collect_stopped(lambda:capture_renderer_memory(client),idle)
            finally:native_samples.close()
    try:
        if automatic_finalization:
            restarted=client.call('Runtime.evaluate',{'expression':'window.runRecorderRestartProbe()',
                'awaitPromise':True,'returnByValue':True})['result'].get('value')
            result['recorder_restart']=restarted
            assert restarted and restarted['completed'] and restarted['stops']==2 and not restarted['error'],restarted
        if require_hardware:
            offset=len(log())
            probe=client.call('Runtime.evaluate',{'expression':'window.runWebCodecsEncoderProbe()',
                'awaitPromise':True,'returnByValue':True})['result'].get('value')
            result['webcodecs']=probe
            assert probe and probe['completed'] and probe['encoded']==probe['decoded']==24 and probe['reopened']==1,probe
            result['webcodecs_color']=validate_encoder_colors(probe)
            segment=log()[offset:]
            assert 'PenMppVideoEncoder ready' in segment and 'PenMppVideoEncoder output frames=' in segment,segment[-2000:]
            assert re.search(r'PenMppVideoEncoder flushed frames=24\b',segment),segment[-2000:]
            assert 'PenMppVideoEncoder failed' not in segment and 'PenMppVideoEncoder unsupported' not in segment,segment[-2000:]
        for mode in ('record','rtc'):
            for codec in ('vp8','h264'):
                if result['cases']:
                    client.call('Page.reload',{})
                if mode=='rtc' and codec=='h264' and object_checks:
                    result['rtc_ownership']={'before':released(),'after':None,'release_error':None,
                        'scope':'Three idle-source observations per phase; non-atomic named DMA-BUF identities, not allocator ownership'}
                    if allocator_trace_path is not None:
                        from capture_allocator_trace import CaptureAllocatorTrace
                        processes=result['rtc_ownership']['before'][0]['processes']
                        renderers=[pid for pid,row in processes.items() if row['role']=='renderer']
                        assert len(renderers)==1,'Allocator diagnostic requires one bound Renderer'
                        browser=Client(get_json(endpoint+'/json/version')['webSocketDebuggerUrl'])
                        allocator_trace=CaptureAllocatorTrace(browser,allocator_trace_path,renderers[0])
                        result['allocator_trace_requested']=True
                        allocator_trace.dump('idle')
                    if native_samples_output is not None:
                        from capture_native_samples import CaptureNativeSamples
                        owner=result['rtc_ownership']['before'][0]['renderer_memory']
                        native_samples=CaptureNativeSamples(client,native_samples_output,owner['pid'],owner['birth'])
                        result['native_allocation_samples']=native_samples.receipt
                unsupported=start(mode,codec)
                if unsupported:
                    result['cases'].append(unsupported);continue
                if mode=='record':
                    started=time.monotonic()
                    if codec=='vp8':
                        wait(lambda:(s:=read()) and s['chunks']>=2 and s['encodedBytes']>1024 and s,'No encoded WebM chunks')
                    # MP4 may emit only its initialization segment until a
                    # keyframe/stop flush. The final decode, not chunk count,
                    # proves actual H264/Opus recording.
                    time.sleep(max(0,3-(time.monotonic()-started)))
                    if paused_finalization:
                        assert client.call('Runtime.evaluate',{'expression':'window.pauseCaptureRecording()',
                            'returnByValue':True})['result'].get('value') is True
                        wait(lambda:(s:=read()) and s['recorderState']=='paused' and s['pauseEvents']==1,
                            'Recorder never entered the paused state before native Stop')
                    final=stop()
                    if automatic_finalization:
                        assert final['configuration']['finalization']=='automatic' and final['stopEvents']==1 and final['recorderStopped'],final
                        assert not final.get('recorderStopReason'), 'Page must not explicitly finalize this recording'
                    assert final['blobBytes']>1024 and final['decodedFrames']>=5 and final['decodedAudioFrames']>=2048,final
                    assert final['recordedAudioTracks']==1 and not final['liveTracks'],final
                    assert 0<final['playbackSize']['width']<=640 and 0<final['playbackSize']['height']<=480,final
                else:
                    state=wait(lambda:(s:=read()) and s.get('outbound',{}).get('frames',0)>=10 and
                        s.get('inbound',{}).get('frames',0)>=8 and s['decodedFrames']>=8 and
                        s['decodedAudioFrames']>=4800 and s.get('audioInbound',{}).get('packets',0)>20 and
                        s['received']==s['echoed']==8 and s,'No real encoded/decoded AV RTP')
                    assert state['connection']==state['remoteConnection']=='connected',state
                    assert state['outbound']['codec'].lower()==state['inbound']['codec'].lower()=='video/'+codec,state
                    assert state['audioInbound']['codec'].lower()=='audio/opus',state
                    for geometry in (state['outbound'],state['inbound'],state['frame']):
                        assert 0<geometry['width']<=640 and 0<geometry['height']<=480,state
                    if codec=='h264' and gpu_loss_check is not None:
                        gpu_loss_check(client,read,state,result)
                    if codec=='h264' and rtc_soak_seconds:
                        result['rtc_soak']={}
                        def allocator_observation(sample):
                            if allocator_trace and sample['at']>=10 and 'warm' not in allocator_trace.dumps:
                                allocator_trace.dump('warm')
                            if native_samples and sample['at']>=10 and 'warm' not in native_samples.receipt['points']:
                                native_samples.snapshot('warm')
                                point=native_samples.receipt['points']['warm']
                                assert point['native_samples']>0 and point['weighted_native_bytes']>0,'No live native allocation evidence at warm-up'
                            if native_samples and 'warm' in native_samples.receipt['points']:
                                native_samples.observe_heap(sample,lambda:capture_renderer_memory(client))
                        try:
                            run_capture_rtc_soak(read,lambda:client.call('Runtime.evaluate',
                                {'expression':'window.pingCaptureChannel()','returnByValue':True})['result'].get('value'),
                                resource_sampler,rtc_soak_seconds,result['rtc_soak'],require_release=release_checks,
                                on_observation=allocator_observation if allocator_trace or native_samples else None)
                        except BaseException:
                            try:sample_native_end()
                            except Exception as error:result['native_samples_end_error']=type(error).__name__
                            if allocator_trace:
                                try:allocator_trace.dump('end')
                                except Exception as error:result['allocator_end_error']=type(error).__name__
                            if object_checks:
                                try:
                                    current=read()
                                    if not current['sourceEnded']:stop()
                                    sample_native_released()
                                    result['rtc_ownership']['after']=released()
                                    if allocator_trace:allocator_trace.dump('released')
                                except Exception as error:result['rtc_ownership']['release_error']=type(error).__name__
                            raise
                        sample_native_end()
                        if native_samples:
                            point=native_samples.receipt['points']['end']
                            assert point['native_samples']>0 and point['weighted_native_bytes']>0,'No actual native allocation samples'
                        if allocator_trace:allocator_trace.dump('end')
                    final=stop()
                    if codec=='h264' and object_checks:
                        sample_native_released(allow_collection=native_gc_diagnostic)
                        result['rtc_ownership']['after']=released()
                        if allocator_trace:allocator_trace.dump('released')
                        if release_checks:
                            result['rtc_ownership']['verification']=validate_capture_release(result['rtc_ownership']['before'],result['rtc_ownership']['after'])
                            result['rtc_soak']['completed']=True
                native_h264=require_hardware and codec=='h264'
                if native_h264:
                    segment=log()[start_offset:]
                    assert 'PenMppVideoEncoder ready' in segment and 'PenMppVideoEncoder output frames=' in segment,segment[-2000:]
                    assert 'PenMppVideoEncoder failed' not in segment and 'PenMppVideoEncoder unsupported' not in segment,segment[-2000:]
                    if mode=='record':
                        # Stop need not flush the upstream encoder. Navigation
                        # closes its owner and yields an exact final count.
                        client.call('Page.reload',{})
                        def retired():
                            counts=re.findall(r'PenMppVideoEncoder destroyed frames=(\d+)',log()[start_offset:])
                            return counts and max(map(int,counts))>=5
                        wait(retired,'Native recorder encoder did not retire with real output')
                        segment=log()[start_offset:]
                        assert 'PenMppVideoEncoder failed' not in segment and 'PenMppVideoEncoder unsupported' not in segment,segment[-2000:]
                    if mode=='rtc':
                        assert 'PenMppVideoEncoder' in final['outbound']['encoder'] and final['outbound']['powerEfficient'] is True,final
                result['cases'].append({'mode':mode,'codec':codec,'outcome':'verified-native-capture',
                    'final':final,'hardware_claim':native_h264})
        assert all(any(case['mode']==mode and case['codec']=='vp8' and case['outcome']=='verified-native-capture'
            for case in result['cases']) for mode in ('record','rtc')),'Baseline recorder/RTC did not pass'
        if require_hardware:
            assert sum(bool(case['hardware_claim']) for case in result['cases'])==2
            result['hardware_encoder_accepted']=True
        # Leave one real source live for the parent's normal Home/cleanup path.
        client.call('Page.reload',{});assert start('rtc','vp8') is None
        wait(lambda:(s:=read()) and s['decodedFrames']>=5 and s,'Final Home capture did not produce frames')
        result['pending_home']=True;result['completed']=True
    finally:
        failing=sys.exc_info()[0] is not None
        try:
            if native_samples:
                try:native_samples.close()
                except Exception as error:
                    result['native_samples_stop_error']=type(error).__name__
                    if not failing:raise
            if allocator_trace:
                try:
                    result['allocator_trace']=allocator_trace.finish()
                    if not failing:assert result['allocator_trace']['complete'],'Incomplete allocator diagnostic'
                except Exception as error:
                    result['allocator_trace_error']=allocator_trace.failure or dict(kind=type(error).__name__)
                    if not failing:raise
        finally:client.close()
