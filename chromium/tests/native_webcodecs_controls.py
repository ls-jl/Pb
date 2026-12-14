# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Owned native WebCodecs reconfiguration, not capture or performance acceptance."""
import hashlib
import json
from pathlib import Path
import re
import shlex
import time
from cdp_client import Client,get_json
from native_fd_snapshot import snapshot_fds
from native_media_resources import sample_media_resources
from native_process_sample import stat_identity
from collect_gpu_scope import checked_mappings,collect_rows,validate as validate_scope
from native_map_snapshot import snapshot_paths

PHASES=((640,480,300000),(640,480,600000),(960,720,800000),(640,480,400000))
SCRIPT=Path(__file__).with_name('fixtures')/'webcodecs-controls.js'


def validate_result(value,mode):
    assert value['kind']=='pen-webcodecs-controls-v1' and value['mode']==mode
    assert type(value['id']) is int and value['id']>0
    assert value['completed'] is True and value['finished'] is True and value['running'] is False
    assert not value['error'] and value['awaitingAdvance'] is False and 0<value['bytes']<=8*1024*1024
    assert type(value['bytes']) is int
    assert len(value['phases'])==4
    for index,(phase,expected) in enumerate(zip(value['phases'],PHASES)):
        assert (phase['index'],phase['width'],phase['height'],phase['bitrate'])==(index,*expected)
        assert all(type(phase[key]) is int for key in ('index','width','height','bitrate','encoded','decoded'))
        assert phase['encoded']==phase['decoded']==6 and len(phase['pixels'])==6
        support=phase['support'];assert support['supported'] is True
        config=support['config']
        assert (config['codec'],config['width'],config['height'],config['bitrate'],config['bitrateMode'])==('avc1.42001f',*expected,mode)
        assert config['hardwareAcceleration']=='prefer-hardware' and config['avc']['format']=='annexb' and config['latencyMode']=='realtime'
        rows=sorted(phase['pixels'],key=lambda row:row['index'])
        for offset,row in enumerate(rows):
            ordinal=index*6+offset
            assert all(type(row[key]) is int for key in ('index','timestamp','width','height'))
            assert (row['index'],row['timestamp'],row['width'],row['height'])==(ordinal,ordinal*33333-10000,*expected[:2])
            packed=row['format'] in ('BGRX','RGBX','BGRA','RGBA')
            assert packed or row['format'] in ('I420','NV12')
            level=32+ordinal*6;reference=(level-16)*255/219 if packed else level
            assert abs(row['expected']-reference)<.00001 and len(row['observed'])==(3 if packed else 1)
            assert all(type(v) in (int,float) and abs(v-reference)<=18 for v in row['observed'])
    return dict(encoded=24,decoded=24,phases=4,bitrate_mode=mode,pixel_tolerance=18,
        limits=['Synthetic I420/gray markers, not camera, chroma quality or throughput.'])


def validate_native(log):
    assert 'PenMppVideoEncoder ready codec=H264' in log
    outputs=[int(n) for n in re.findall(r'PenMppVideoEncoder destroyed frames=(\d+)',log)]
    assert outputs and sum(outputs)==24,('Not all public outputs came from native MPP',outputs)
    frames=[int(n) for n in re.findall(r'PenMppVideoDecoder flushed frames=(\d+)',log)]
    assert frames==[6]*4,('Missing six-frame native decoder flush per phase',frames)
    # Pinned DecoderTemplate::OnFlushDone reinitializes after an explicit flush.
    # Require each same-thread init -> six outputs/flush -> reinit, not a loose count.
    events=[]
    for match in re.finditer(r'^\[(\d+):(\d+):[^\]]+\].*PenMppVideoDecoder (initialized codec=H264[^\n]*|flushed frames=(\d+))$',log,re.M):
        events.append((match[1],match[2],'flush' if match[4] else 'init',match[3]))
    assert len(events)==12,('Missing ordered WebCodecs flush/reinitialization evidence',events)
    for step in range(4):
        group=events[step*3:step*3+3]
        assert [event[2] for event in group]==['init','flush','init']
        assert len({event[:2] for event in group})==1,'Decoder owner changed across flush'
        assert all('low_delay=1 output=dmabuf cacheable_requested=0' in event[3] for event in (group[0],group[2]))
    assert not re.search(r'PenMppVideo(?:Encoder|Decoder) failed|rejected rate update|InitFallbackEncoder',log)
    return dict(native_encoded=24,native_decoded=24,encoder_destruction_counts=outputs,decoder_flush_counts=frames,
        decoder_initializations=8,post_flush_reinitializations=4)


def run_checks(endpoint,fixture_url,shell,runtime,work,current,output,evidence,device_probe):
    assert device_probe and device_probe.startswith('/userdisk/pen-')
    assert device_probe.endswith('/proc-fds')
    map_probe=device_probe.removesuffix('proc-fds')+'proc-maps'
    q=shlex.quote
    targets=[target for target in get_json(endpoint+'/json/list') if target['type']=='page']
    assert len(targets)==1 and targets[0]['url']==fixture_url,'Not the owned fixture document'
    client=Client(targets[0]['webSocketDebuggerUrl'])
    result=evidence.setdefault('webcodecs_controls',dict(cases=[],performance_accepted=False,capture_accepted=False))
    source=SCRIPT.read_bytes();problem=None
    def evaluate(expression):
        reply=client.call('Runtime.evaluate',dict(expression=expression,returnByValue=True))
        assert 'exceptionDetails' not in reply,reply.get('exceptionDetails')
        return reply['result'].get('value')
    def resources():
        return sample_media_resources(shell,runtime,
            lambda pid,birth,executable:snapshot_fds(shell,device_probe,pid,birth,executable))
    try:
        assert evaluate('location.href')==fixture_url
        evaluate(source.decode('utf-8'))
        result['script_sha256']=hashlib.sha256(source).hexdigest()
        initial=resources();identity=(initial['gpu']['pid'],initial['gpu']['birth'])
        result['before']=initial
        for ordinal,mode in enumerate(('constant','variable'),1):
            prefix=shell('cat '+q(work+'/chromium.log'))
            record=dict(mode=mode,observations=[]);result['cases'].append(record)
            assert evaluate('window.penWebCodecsControls.start('+json.dumps(mode)+')') is True
            for step in range(4):
                deadline=time.monotonic()+12
                while True:
                    value=evaluate('window.penWebCodecsControls.snapshot()')
                    record['latest']=value
                    assert value and not value['error'] and not value['finished'],value
                    assert value['id']==ordinal and value['mode']==mode,'Stale codec result'
                    if value['awaitingAdvance'] and value['phases'][-1]['index']==step:break
                    assert time.monotonic()<deadline,'No completed codec phase'
                    time.sleep(.02)
                observed=resources()
                assert (observed['gpu']['pid'],observed['gpu']['birth'])==identity,'GPU identity changed'
                assert observed['gpu']['mpp_fds']>0,'No active MPP context at held phase'
                pid=observed['gpu']['pid']
                maps=checked_mappings(shell('cat /proc/'+pid+'/maps'))
                libraries=sorted({line.split()[-1] for line in maps if any(name in line for name in
                    ('libpen_mpp','librockchip_mpp','libv4l-rkmpp'))})
                assert all(any(name.startswith(runtime+'/lib/'+prefix) for name in libraries)
                    for prefix in ('libpen_mpp_encoder.so','libpen_mpp.so','librockchip_mpp.so'))
                assert not any('libv4l-rkmpp' in name for name in libraries)
                identity_after=stat_identity(shell('cat /proc/'+pid+'/stat'))
                assert identity_after['birth']==identity[1] and identity_after['state'] not in ('T','t','Z')
                observed['codec_libraries']=libraries
                assert shell('cat '+q(work+'/browser-session')).strip()==current['session']
                record['observations'].append(dict(step=step,page=value,resources=observed))
                assert evaluate('window.penWebCodecsControls.advance('+str(step)+')') is True
            deadline=time.monotonic()+5
            while True:
                value=evaluate('window.penWebCodecsControls.snapshot()');record['latest']=value
                if value['finished']:break
                assert time.monotonic()<deadline,'Codec close did not complete';time.sleep(.02)
            record['result']=validate_result(value,mode)
            deadline=time.monotonic()+3
            while True:
                log=shell('cat '+q(work+'/chromium.log'));assert log.startswith(prefix)
                segment=log[len(prefix):]
                if sum(map(int,re.findall(r'PenMppVideoEncoder destroyed frames=(\d+)',segment)))>=24:break
                assert time.monotonic()<deadline,'Native encoder did not release after public close'
                time.sleep(.05)
            name=current['mode']+'-webcodecs-'+mode+'-chromium.log'
            (output/name).write_text(segment)
            record['native']=validate_native(segment);record['native_log']=name
        result['after']=resources()
        assert (result['after']['gpu']['pid'],result['after']['gpu']['birth'])==identity
        observations=[]
        scope=collect_rows(shell,runtime,observations,
            mapping_reader=lambda pid,birth,executable:snapshot_paths(shell,map_probe,pid,birth,executable))
        validate_scope(scope,'scoped')
        result['scope_after']={'processes':scope,'observations':observations,'verified':True}
        assert SCRIPT.read_bytes()==source,'Injected fixture changed during observation'
        result['verified']=True
    except BaseException as error:
        result['error']=str(error);problem=error;raise
    finally:
        try:evaluate('window.penWebCodecsControls?.abort()')
        except Exception as error:
            result['abort_error']=str(error)
            if problem is None:raise
        finally:client.close()
