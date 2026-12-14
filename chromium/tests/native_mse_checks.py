# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Bounded actual MediaSource adaptive playback checks; no production JS injection."""
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess
import time
import urllib.request
from urllib.parse import urlparse,parse_qs

MSE_FILES=('mse-seat.html','mse-720.mp4','mse-360.mp4')
MSE_TIMESCALE=90000


def mse_touch_point(rect,profile):
    from miniapp_rotation_trial import raw_point
    assert isinstance(rect,dict) and all(type(rect.get(key)) in (int,float) and math.isfinite(rect[key])
        for key in ('x','y','width','height')),'Missing physical MSE start control'
    assert rect['width']>0 and rect['height']>0
    x=rect['x']+rect['width']/2;y=profile.inset+rect['y']+rect['height']/2
    assert 0<=x<profile.screen[0] and profile.inset<=y<profile.screen[1]
    return raw_point(x,y,*profile.screen,profile.crop)


def describe_mse_samples(directory,codec='h264'):
    assert codec in ('h264','hevc')
    result={}
    for name,size in (('mse-720.mp4',(1280,720)),('mse-360.mp4',(640,360))):
        path=directory/name
        metadata=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0',
            '-show_entries','stream=codec_name,profile,level,width,height,start_time,duration,has_b_frames,time_base',
            '-of','json',str(path)],stdin=subprocess.DEVNULL,text=True,timeout=10))
        assert len(metadata['streams'])==1
        stream=metadata['streams'][0]
        assert (stream['codec_name'],stream['profile'],stream['level'])== \
            (('hevc','Main',93) if codec=='hevc' else ('h264','High',31)) and stream['has_b_frames']>0,stream
        assert (stream['width'],stream['height'])==size and abs(float(stream['duration'])-12)<.001,stream
        assert stream['time_base']=='1/'+str(MSE_TIMESCALE),stream
        assert 0<=float(stream['start_time'])<.1,stream
        with path.open('rb') as source:digest=hashlib.file_digest(source,'sha256').hexdigest()
        result[name]={'sha256':digest,'bytes':path.stat().st_size,'stream':stream}
    assert abs(float(result['mse-720.mp4']['stream']['start_time'])-float(result['mse-360.mp4']['stream']['start_time']))<.000001
    if codec=='hevc':
        record=json.loads((directory/'mse-fixture.json').read_text())
        assert record['kind']=='synthetic-mse-representations' and record['codec']==codec
        assert record['generator_sha256']==hashlib.sha256(Path(__file__).with_name('generate_mse_fixture.py').read_bytes()).hexdigest()
        assert record['fixture_sha256']==hashlib.sha256((directory/'mse-seat.html').read_bytes()).hexdigest()
        assert (directory/'mse-seat.html').read_bytes()==Path(__file__).with_name('fixtures').joinpath('mse-seat.html').read_bytes()
        assert set(record['files'])==set(result)
        for name,row in result.items():
            assert record['files'][name]['sha256']==row['sha256'] and record['files'][name]['bytes']==row['bytes']
    return result


def validate_appends(state, samples):
    expected=[('/mse-720.mp4',0),('/mse-360.mp4',12),('/mse-720.mp4',24)]
    assert [(row['url'],row['offset']) for row in state['appended']]==expected,state
    for row in state['appended']:
        assert row['bytes']==samples[row['url'][1:]]['bytes'] and row['chunks']>1,row
    assert state['bytes']==sum(samples[url[1:]]['bytes'] for url,_ in expected)
    # Chromium timestamps are quantized to microseconds. Bound endpoint rounding
    # by one verified track tick, not an arbitrary missing-frame tolerance.
    assert state['chunks']>3 and any(start<.1 and end>=36-1/MSE_TIMESCALE for start,end in state['buffered']),state


def hevc_presentation_order(state, previous_samples=0):
    order=state.get('presentation')
    assert isinstance(order,dict),'Missing HEVC presentation order'
    assert type(previous_samples) is int and previous_samples>=0
    assert all(type(order.get(key)) is int and order[key]>=0 for key in ('samples','backwards','invalid')), \
        'Malformed HEVC presentation counters'
    assert order['samples']>=previous_samples,'HEVC presentation counter regressed'
    assert order['backwards']==order['invalid']==0 and order.get('examples')==[], \
        ('HEVC presentation order',order)
    return dict(samples=order['samples'],backwards=0,invalid=0,examples=[])


def mse_pixel_phase(name,codec):
    assert codec in ('h264','hevc')
    return name in ('initial_high','paused','resumed','low','high','back','eos','restart') or \
        (codec=='hevc' and re.fullmatch(r'cycle_(?:[1-9]|10|final)',name) is not None)


def run_mse_checks(endpoint,tap,native_sample,evidence,cycles=1,resource_sample=None,*,accelerated=True,frame_verify=None,codec='h264',decoder_log=None):
    from cdp_client import Client,get_json
    browser=Client(get_json(endpoint+'/json/version')['webSocketDebuggerUrl'])
    targets=[row for row in get_json(endpoint+'/json/list') if row['type']=='page']
    assert len(targets)==1
    target=targets[0];parsed=urlparse(target['url'])
    assert cycles in (1,10) and (cycles==1 or resource_sample)
    expected={'mse':['1']}
    if cycles==10:expected['cycles']=['10']
    if codec=='hevc':expected['codec']=['hevc']
    assert codec in ('h264','hevc') and parsed.path=='/mse-seat.html' and parse_qs(parsed.query)==expected
    page=Client(target['webSocketDebuggerUrl'])
    result={'mode':'mse','codec':codec,'samples':[],'phases':{},'media_events':[],'verified':False}
    evidence['media_checks']=result
    presentation_samples=0
    def value():
        nonlocal presentation_samples
        response=page.call('Runtime.evaluate',{'expression':'window.mseResult()','returnByValue':True})
        state=response['result'].get('value')
        assert state and not state['error'] and not state['finished'],state
        if codec=='hevc':presentation_samples=hevc_presentation_order(state,presentation_samples)['samples']
        return state
    def wait(predicate,reason,seconds=12):
        limit=time.monotonic()+seconds
        while time.monotonic()<limit:
            state=value()
            if predicate(state):return state
            time.sleep(.1)
        raise AssertionError(reason+': '+repr(state))
    def action(name):
        response=page.call('Runtime.evaluate',{'expression':'window.mseAction('+repr(name)+')','returnByValue':True})
        assert not response.get('exceptionDetails') and response['result'].get('value') is True,response
    def sample(name,state):
        row={'page':state}
        result['phases'][name]=row;result['samples'].append(row)
        if frame_verify and mse_pixel_phase(name,codec):
            row['decoded_header']=page.call('Runtime.evaluate',{'expression':'window.mseFrameSample()',
                'awaitPromise':True,'returnByValue':True})['result'].get('value')
            assert row['decoded_header'],'No actual decoded MSE frame sample'
            row['pixel_check']=frame_verify(row['decoded_header'])
        row['native']=native_sample()
    try:
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(target['url'],timeout=5) as response:
            body=response.read(131073);assert len(body)<=131072
            result['served_fixture_sha256']=hashlib.sha256(body).hexdigest()
        page.call('Media.enable')
        limit=time.monotonic()+10;state=None
        while time.monotonic()<limit:
            state=page.call('Runtime.evaluate',{'expression':'window.mseResult?.()','returnByValue':True})['result'].get('value')
            if state:break
            time.sleep(.1)
        assert state and state['ready'] and state['supported'] and state['epoch']==0 and state['codec']==codec,state
        tap(state['button'])
        first=wait(lambda row:row['width']==1280 and row['height']==720 and 1<row['time']<10 and row['frames']>=25,'Initial MSE decode stalled')
        sample('initial_high',first)
        if codec=='hevc':
            action('pause');paused=wait(lambda row:row['paused'],'HEVC pause did not settle')
            time.sleep(12)
            retained=value()
            assert retained['paused'] and abs(retained['time']-paused['time'])<=.002,'Paused HEVC clock advanced'
            sample('paused',retained)
            action('resume')
            resumed=wait(lambda row:not row['paused'] and row['time']>paused['time']+.5 and row['frames']>paused['frames']+10,'HEVC resume stalled')
            sample('resumed',resumed)
        appended=wait(lambda row:len(row['appended'])==3 and row['readyState']=='ended','Incremental representations did not append')
        validate_appends(appended,evidence['mse_samples']);result['appends']=appended
        previous=first
        for name,width,height,position in (('low',640,360,13),('high',1280,720,25),('back',1280,720,2)):
            action(name)
            state=wait(lambda row:row['width']==width and row['height']==height and not row['seeking'] and
                position+.5<row['time']<position+4 and row['frames']>previous['frames']+15 and
                row['seekedEvents']>previous['seekedEvents'],'Adaptive MSE seek failed: '+name)
            sample(name,state);previous=state
        action('end')
        ended=wait(lambda row:row['ended'] and row['endedEvents']>0,'MSE EOS did not finish')
        sample('eos',ended)
        if decoder_log:
            prefix=decoder_log()
            result['replacement_native_boundary']={'offset':len(prefix),'prefix_sha256':hashlib.sha256(prefix.encode()).hexdigest()}
        action('restart')
        restarted=wait(lambda row:row['epoch']==2 and row['width']==1280 and row['height']==720 and row['time']>1 and
            row['frames']>ended['frames']+20,'Replacement MediaSource stalled')
        sample('restart',restarted)
        final_appends=wait(lambda row:len(row['appended'])==3 and row['readyState']=='ended','Replacement appends did not finish')
        validate_appends(final_appends,evidence['mse_samples'])
        for _ in range(8):
            time.sleep(1)
            result['samples'].append({'page':value(),'native':native_sample()})
        final=value();assert final['frames']>restarted['frames']+60
        if codec=='hevc':
            order=hevc_presentation_order(final)
            assert order['samples']>=120,('Insufficient HEVC presentation observations',order)
            result['presentation_order']=order
        if cycles>1:
            from native_media_resources import summarize_media_resources
            runs=[];result['resource_cycles']=runs
            action('release');time.sleep(2)
            for cycle in range(1,cycles+1):
                before=value();assert before['readyState']=='none' and before['paused']
                action('restart')
                opened=wait(lambda row:row['epoch']==before['epoch']+1 and row['width']==1280 and
                    row['time']>1 and row['frames']>before['frames']+20,'Repeated MediaSource did not start')
                buffered=wait(lambda row:len(row['appended'])==3 and row['readyState']=='ended','Repeated appends stalled')
                validate_appends(buffered,evidence['mse_samples'])
                action('low')
                low=wait(lambda row:row['width']==640 and row['height']==360 and not row['seeking'] and
                    13.5<row['time']<17 and row['frames']>opened['frames']+15,'Repeated low representation stalled')
                action('high')
                high=wait(lambda row:row['width']==1280 and row['height']==720 and not row['seeking'] and
                    25.5<row['time']<29 and row['frames']>low['frames']+15,'Repeated high representation stalled')
                sample('cycle_'+str(cycle),high)
                if cycle==cycles:
                    time.sleep(8)
                    last=value();assert last['frames']>high['frames']+60,'Final repeated decoder stalled'
                    sample('cycle_final',last)
                playing=resource_sample()
                action('release');time.sleep(2)
                released=value()
                assert released['readyState']=='none' and released['paused'] and released['epoch']==high['epoch']+1
                runs.append({'cycle':cycle,'page':high,'playing':playing,'released_page':released,'released':resource_sample()})
            result['resource_summary']=summarize_media_resources(runs)
            if codec=='hevc':
                result['resource_presentation_order']=hevc_presentation_order(value(),order['samples'])
        result['gpu']=browser.call('SystemInfo.getInfo')['gpu']
        assert result['gpu']['featureStatus']['gpu_compositing']==('enabled' if accelerated else 'disabled_software')
        result['verified']=True
    finally:
        result['media_events']=page.events
        page.close();browser.close()


def validate_mse_decode(log, result,codec='h264'):
    assert codec in ('h264','hevc')
    native_codec='HEVC' if codec=='hevc' else 'H264'
    names=[item['value'] for event in result['media_events'] for item in event.get('params',{}).get('properties',[])
           if item['name']=='kVideoDecoderName']
    assert names and set(names)=={'PenMppVideoDecoder'},'Non-MPP decoder used during MSE: '+repr(names)
    assert 'GPU process exited unexpectedly' not in log,'GPU crashed during adaptive playback'
    init='PenMppVideoDecoder initialized codec='+native_codec
    assert log.count(init)>=4,'Adaptive configurations did not initialize native decoders'
    assert 'PenMppVideoDecoder flushed frames=' in log,'MSE EOS did not flush the native decoder'
    assert 'PenMppVideoDecoder failed stage=' not in log,'Native MSE failure'
    boundary=result.get('replacement_native_boundary')
    if boundary:
        offset=boundary['offset'];assert type(offset) is int and 0<=offset<len(log)
        assert hashlib.sha256(log[:offset].encode()).hexdigest()==boundary['prefix_sha256'],'Replacement decoder log was truncated or replaced'
        tail=log[offset:]
        assert init in tail,'Replacement did not initialize the requested native codec'
    else:tail=log.rsplit(init,1)[-1]
    frames=[int(count) for count in re.findall(r'PenMppVideoDecoder frames=(\d+)',tail)]
    # Counts may continue across an adaptive Initialize(), but never borrow
    # progress from before source replacement or across a counter reset.
    windows=[]
    for count in frames:
        if not windows or count<=windows[-1][-1]:windows.append([])
        windows[-1].append(count)
    assert any(len(row)>=2 and row[-1]-row[0]>=120 for row in windows),'Replacement decoder did not sustain output'
    return {'verified':True,'decoder_names':names,'replacement_frame_reports':frames}

def validate_cpu_mse(log,result,codec='h264'):
    validate_mse_decode(log,result,codec)
    assert result['gpu']['featureStatus']['gpu_compositing']=='disabled_software'
    modes=re.findall(r'PenMppVideoDecoder initialized[^\n]*low_delay=(\d+) output=(\w+)',log)
    assert modes and all(delay in ('0','1') and output=='shm' for delay,output in modes),'MSE requires valid upstream delay requests and CPU shared-memory output'
    names=('initial_high','low','high','back','eos','restart')
    assert all(result['phases'][name].get('decoded_header') for name in names)
    return {'verified':True,'output':'shm','captured_phases':list(names),
        'low_delay_requests':sorted({int(delay) for delay,_ in modes})}

def hevc_frame_number(frame):
    packed=frame['format'] in ('RGBX','BGRX','RGBA','BGRA')
    assert packed or frame['format']=='NV12','Unsupported barcode frame format'
    header=frame['header'];planes=header['planes'];data=bytes(header['bytes'])
    assert header['rect']['x']==header['rect']['y']==0 and header['rect']['width']>=320 and header['rect']['height']==24
    assert len(planes)==(1 if packed else 2)
    plane=planes[0];step=4 if packed else 1
    assert plane['offset']>=0 and plane['stride']>=header['rect']['width']*step
    number=0;levels=[]
    for cell in range(10):
        values=[]
        for y in range(8,16):
            for x in range(cell*32+12,cell*32+20):
                position=plane['offset']+y*plane['stride']+x*step
                channels=3 if packed else 1
                assert position+channels<=len(data),'Incomplete decoded barcode'
                values.extend(data[position:position+channels])
        level=sum(values)/len(values);levels.append(level)
        assert level<80 or level>175,'Unrecognizable HEVC frame barcode'
        if level>175:number|=1<<cell
    return {'frame_number':number,'levels':levels}


def verify_mse_header(directory,frame,samples,codec='h264'):
    from native_cpu_vpu_checks import compare_header
    from mse_timeline import verified_timeline
    assert codec in ('h264','hevc') and frame['width'] in (640,1280)
    assert frame['format']=='NV12' or codec=='hevc' and frame['format'] in ('RGBX','BGRX','RGBA','BGRA')
    width=frame['width'];height=360 if width==640 else 720
    assert frame['height']==height and isinstance(frame['timestamp'],int)
    assert abs(frame['timestamp']/1000000-frame['media_time'])<=.125,'Decoded picture is stale relative to MSE playback'
    name='mse-360.mp4' if width==640 else 'mse-720.mp4'
    assert (samples[name]['stream']['width'],samples[name]['stream']['height'])==(width,height)
    timeline=verified_timeline(str(directory/name),samples[name]['sha256'])
    timestamps=timeline['presentation_us']
    assert timestamps
    options=[(abs(stamp+offset*1000000-frame['timestamp']),index,offset)
        for offset in ((12,) if width==640 else (0,24)) for index,stamp in enumerate(timestamps)]
    delta,index,offset=min(options)
    assert delta<=2,'MSE timestamp is not an independently decoded source frame'
    barcode={}
    if codec=='hevc':
        barcode=hevc_frame_number(frame)
        assert barcode['frame_number']==index,'Decoded HEVC pixels and timestamp refer to different frames'
    if frame['format']!='NV12':
        return {'verified':True,'source':name,'source_frame':index,'offset_seconds':offset,
            'timestamp_us':frame['timestamp'],'format':frame['format'],'barcode':barcode,
            'reference_dts_shift_ticks':timeline['ffmpeg_dts_shift'],'timescale':timeline['timescale']}
    reference=subprocess.check_output(['ffmpeg','-nostdin','-v','error','-i',str(directory/name),
        '-vf',f'select=eq(n\\,{index}),crop={width}:24:0:0,format=nv12','-frames:v','1',
        '-fps_mode','passthrough','-f','rawvideo','-'],stdin=subprocess.DEVNULL,timeout=20)
    return {'verified':True,'source':name,'source_frame':index,'offset_seconds':offset,
        'timestamp_us':frame['timestamp'],'reference_dts_shift_ticks':timeline['ffmpeg_dts_shift'],
        'timescale':timeline['timescale'],'barcode':barcode,**compare_header(frame,reference,width)}
