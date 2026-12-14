# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Actual browser Main8 decode, never inferred from native init or MIME alone."""
import hashlib
import json
import math
from pathlib import Path
import re
import shlex
import subprocess
import sys
import time
from miniapp_rotation_trial import raw_point
from native_process_sample import device_fd_present, stat_identity
from native_mse_checks import hevc_presentation_order


def validate_chroma(frame, expected):
    packed=frame['format'] in ('RGBX','BGRX','RGBA','BGRA')
    assert packed or frame['format'] in ('NV12','I420'),'Unknown chroma output format'
    samples=frame.get('chroma')
    assert isinstance(samples,list) and len(samples)==len(expected)==3,'Missing video chroma samples'
    errors=[]
    for sample,reference,point in zip(samples,expected,((72,72),(136,72),(200,72))):
        assert (sample['x'],sample['y'])==(reference['x'],reference['y'])==point,'Wrong video chroma sample position'
        observed=sample['observed'];oracle=reference['rgb' if packed else 'yuv']
        assert len(observed)==len(oracle)==3 and all(type(v) in (int,float) and math.isfinite(v)
            for v in observed+oracle),'Malformed video chroma values'
        error=max(abs(a-b) for a,b in zip(observed,oracle))
        assert error<=8,'Decoded video chroma differs from host reference'
        errors.append(error)
    return dict(verified=True,patches=3,max_error=max(errors),representation='rgb' if packed else 'yuv')


def validate_webcodecs(probe,fixture):
    assert isinstance(probe,dict) and probe.get('completed') is True and probe.get('error')=='','Incomplete WebCodecs result'
    assert probe.get('supported') is True and probe.get('main10') is False and probe.get('hevcEncoderSupported') is False, \
        'Unsupported codec capability changed'
    expected=fixture['frames'];count=len(expected)
    assert type(probe.get('decoded')) is int and probe['decoded']==count
    frames=probe.get('frames');assert isinstance(frames,list) and len(frames)==count
    assert all(type(row.get('index')) is int for row in frames)
    assert sorted(row['index'] for row in frames)==list(range(count)),'Repeated or missing decoded identity'
    errors=[];chroma=[]
    # Pixel copies may resolve out of order. The index was assigned at the
    # decoder output callback, before copyTo; validate that entire identity set.
    for frame in sorted(frames,key=lambda row:row['index']):
        reference=expected[frame['index']]
        assert type(frame.get('timestamp')) is int and frame['timestamp']==reference['timestamp'],'Wrong decoded timestamp'
        assert (frame.get('width'),frame.get('height'))==(fixture['width'],fixture['height']),'Wrong decoded geometry'
        packed=frame.get('format') in ('RGBX','BGRX','RGBA','BGRA')
        assert packed or frame.get('format') in ('NV12','I420'),'Unknown decoded representation'
        marker=(reference['luma']-16)*255/219 if packed else reference['luma']
        values=frame.get('observed')
        assert isinstance(values,list) and len(values)==(3 if packed else 1)
        assert all(type(value) in (int,float) and math.isfinite(value) and 0<=value<=255 for value in values)
        error=max(abs(value-marker) for value in values)
        assert error<=18,'Decoded grayscale marker differs from host reference'
        errors.append(error);chroma.append(validate_chroma(frame,reference['colors']))
    return dict(verified=True,frames=count,max_marker_error=max(errors),chroma=chroma,
        formats=sorted({frame['format'] for frame in frames}))


def verify_fixture(directory):
    directory=Path(directory).resolve(strict=True)
    record=json.loads((directory/'fixture-manifest.json').read_text())
    assert record['kind']=='synthetic-hevc-browser-fixture' and record['host_encoding_only'] is True
    assert record['generator_sha256']==hashlib.sha256(Path(__file__).with_name('generate_hevc_browser_fixture.py').read_bytes()).hexdigest()
    assert record['frames']==60 and record['packets']==12
    assert record['metadata']['streams']==[{'codec_name':'hevc','profile':'Main','codec_tag_string':'hev1',
        'width':320,'height':240,'pix_fmt':'yuv420p','level':63,'nb_read_frames':'60'}]
    assert set(record['files'])=={'hevc-seat.html','hevc-main8.mp4','hevc-fragmented.mp4','hevc-packets.json'}
    for name,value in record['files'].items():
        path=directory/name
        assert path.resolve().is_relative_to(directory) and 0<path.stat().st_size<65536
        assert hashlib.sha256(path.read_bytes()).hexdigest()==value
    assert (directory/'hevc-seat.html').read_bytes()==Path(__file__).with_name('fixtures').joinpath('hevc-seat.html').read_bytes()
    return record


def run_hevc_checks(endpoint,shell,inject,work,runtime,serial,evidence,profile,accelerated,rtc_tools=None,fixture_directory=None,output=None,audio_graph='element',audio_trace=False,audio_close=False,audio_cycle=False):
    from cdp_client import Client,get_json
    from native_capture_encode_checks import check_capture_gpu
    q=shlex.quote
    result={'cases':[],'completed':False,'synthetic_host_fixture':True,'hardware_encoding':False}
    evidence['hevc_checks']=result
    packets=json.loads((Path(fixture_directory)/'hevc-packets.json').read_text())
    def scope():
        return json.loads(subprocess.check_output([sys.executable,str(Path(__file__).with_name('collect_gpu_scope.py')),
            '--serial',serial,'--runtime',runtime,'--scope','scoped' if accelerated else 'cpu-vpu'],
            text=True,stdin=subprocess.DEVNULL,timeout=45))
    def connect():
        page=next(page for page in get_json(endpoint+'/json/list') if page['type']=='page')
        return Client(page['webSocketDebuggerUrl'])
    client=connect()
    def read():return client.call('Runtime.evaluate',{'expression':'window.hevcProbe?.()','returnByValue':True})['result'].get('value')
    observed_samples=0
    def wait(check,label,seconds=15):
        nonlocal observed_samples
        deadline=time.monotonic()+seconds
        while time.monotonic()<deadline:
            state=read();result['last_state']=state
            assert not state or not state['error'],state
            if state and state['phase'] in ('playing','completed'):
                observed_samples=hevc_presentation_order(state,observed_samples)['samples']
            value=check(state)
            if value:return value
            time.sleep(.1)
        raise AssertionError((label,read()))
    def log():return shell('cat '+q(work+'/chromium.log'))
    try:
        if accelerated:
            assert shell('cat '+q(work+'/gpu-profile')).strip()=='gpu'
            result['gpu']=check_capture_gpu(endpoint,scope())
        # Container playback must work before any WebCodecs query warms the
        # renderer's optional-codec cache.
        for mode in ('local','mse'):
            client.call('Page.reload',{})
            wait(lambda state:state and state['phase']=='idle' and state,'No fresh HEVC fixture')
            observed_samples=0
            client.call('Media.enable',{});client.events.clear()
            assert client.call('Runtime.evaluate',{'expression':f'window.configureHEVC("{mode}")',
                'returnByValue':True})['result'].get('value') is True
            def admitted(state):
                rows=re.findall(r'Pen diagnostic touch gate: (enabled|blocked) reason=([^\s]+)',shell('cat '+q(work+'/weston.log')))
                return rows and rows[-1]==('enabled','clear')
            wait(admitted,'No clear native input gate')
            before=read()['button'];x,y=raw_point(before['x']+before['width']/2,
                profile.inset+before['y']+before['height']/2,*profile.screen,profile.crop)
            offset=len(log());inject(f'tap {x} {y}')
            wait(lambda state:state and state['phase']=='playing' and state['frames']>=1,'No trusted HEVC playback')
            mappings=scope()
            gpu=next(row for row in mappings['processes'] if row['role']=='gpu')
            assert all(any('/'+name in path for path in gpu['private_video_maps']) for name in ('libpen_mpp.so','librockchip_mpp.so')),gpu
            before_id=stat_identity(shell('cat /proc/'+str(gpu['pid'])+'/stat'))
            assert device_fd_present(shell,gpu['pid'],before_id['birth'],'/dev/mpp_service'), 'No owned MPP device during HEVC playback'
            assert stat_identity(shell('cat /proc/'+str(gpu['pid'])+'/stat'))['birth']==before_id['birth']
            final=wait(lambda state:state and state['phase']=='completed' and state,'HEVC playback never completed')
            assert final['trusted'] and final['width']==320 and final['height']==240 and final['total']==60,final
            assert final['frames']>=5 and abs(final['duration']-6)<.02,final
            order=hevc_presentation_order(final,observed_samples)
            assert order['samples']==final['frames'],'Unobserved local presentation callback'
            if mode=='mse':assert final['mseSupported'] and final['mseEos'],final
            properties={item['name']:item['value'] for event in client.events for item in event.get('params',{}).get('properties',[])}
            assert properties.get('kVideoDecoderName')=='PenMppVideoDecoder' and properties.get('kIsPlatformVideoDecoder')=='true',properties
            segment=log()[offset:]
            expected='dmabuf' if accelerated else 'shm'
            assert re.search(r'PenMppVideoDecoder initialized codec=HEVC[^\n]*output='+expected+r'\b',segment),segment
            assert 'PenMppVideoDecoder failed' not in segment,segment
            chroma=validate_chroma(final['last'],packets['frames'][11]['colors'])
            result['cases'].append({'mode':mode,'final':final,'scope':mappings,'decoder':properties,
                'native_log':segment,'mpp_device':True,'chroma':chroma,'presentation':order})
        offset=len(log())
        probe=client.call('Runtime.evaluate',{'expression':'window.runHEVCWebCodecs()',
            'awaitPromise':True,'returnByValue':True})['result'].get('value')
        result['webcodecs']=probe
        result['webcodecs_validation']=validate_webcodecs(probe,packets)
        result['webcodecs_chroma']=result['webcodecs_validation']['chroma']
        segment=log()[offset:]
        assert 'PenMppVideoDecoder initialized codec=HEVC' in segment and 'PenMppVideoDecoder flushed frames=12' in segment,segment
        assert 'PenMppVideoDecoder failed' not in segment,segment
        assert re.search(r'PenMppVideoDecoder initialized codec=HEVC[^\n]*output='+('dmabuf' if accelerated else 'shm')+r'\b',segment),segment
        result['webcodecs_native_log']=segment
        result['completed']=True
        if rtc_tools:
            from native_hevc_rtc import run_hevc_rtc
            return run_hevc_rtc(endpoint,shell,inject,work,runtime,serial,evidence,profile,
                accelerated,rtc_tools,fixture_directory,output,audio_graph,audio_trace,audio_close,audio_cycle)
    finally:
        result['media_events']=client.events
        client.close()
