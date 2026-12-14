# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Real-source independent sending, normal title observation and native consent."""
import json
import math
import re
import shlex
import time
from collect_gpu_scope import checked_mappings
from native_capture_frame_checks import capture_sources_idle
from native_media_resources import sample_media_resources,owned_fd_listing
from native_mpp_codec_trial import read_encoder_sessions
from native_process_sample import stat_identity
from ordinary_capture_checks import ordinary_browser_owner,ordinary_audio_owner,ordinary_camera_owner
from ordinary_capture_frame_checks import rectangle


def validate_capture_send_profile(profile,geometry,gpu,browser_mode='native'):
    from capture_trial_profile import capture_trial_profile
    assert type(gpu) is bool
    expected=capture_trial_profile('y07' if gpu else 'meb')
    for field in ('serial','screen','crop','inset','card','device','link','camera'):
        assert getattr(profile,field)==getattr(expected,field),'Unmeasured real-source sender hardware'
    assert browser_mode in ('native','rotate90','rotate180','rotate270')
    assert gpu or browser_mode=='native','CPU sender rotations need separate hardware acceptance'
    panel=list(profile.screen[:2])
    if browser_mode in ('rotate90','rotate270'):panel.reverse()
    assert type(geometry['panel']) is list and all(type(v) is int for v in geometry['panel'])
    assert geometry['panel']==panel and type(geometry['toolbar']) is int
    assert geometry['toolbar']==(80 if panel[0]<panel[1] else 44),'Sender geometry differs from the measured layout'
    for key in ('allow','deny'):rectangle(geometry[key],panel)


def validate_capture_send_libraries(libraries,runtime,gpu):
    assert all(name.startswith(runtime+'/') and 'libv4l-rkmpp' not in name for name in libraries), \
        'Foreign or disputed encoder library'
    mali={name for name in libraries if 'libmali' in name}
    assert mali==({runtime+'/gpu/mali/lib/libmali.so.1'} if gpu else set()), \
        'Sender GPU profile differs from actual mapped libraries'
    assert not any('libpen_mpp_encoder.so' in name and name!=runtime+'/lib/libpen_mpp_encoder.so.2' for name in libraries), \
        'Mixed or old encoder ABI'
    return runtime+'/lib/libpen_mpp_encoder.so.2' in libraries and runtime+'/lib/librockchip_mpp.so.1' in libraries


def observe_capture_send_gpu(shell,work,runtime,session,expected_epoch=1):
    from collect_gpu_scope import collect_rows,validate
    from native_renderer_evidence import observe_renderer
    from native_session_readiness import scoped_identity
    owner=scoped_identity(shell('cat '+shlex.quote(work+'/browser.pid')),runtime,work)
    assert owner,'No current sender supervisor identity'
    observations=[]
    scope=dict(scope='scoped',processes=collect_rows(shell,runtime,observations))
    validate(scope['processes'],'scoped',runtime)
    record=observe_renderer(shell,work,session,owner,scope,'gpu')
    assert expected_epoch in (1,2)
    assert record and record['generation']==1 and record['presentation_epoch']==expected_epoch, \
        'No presented ordinary GPU state or unexpected process recovery'
    return dict(scope=scope,renderer=record,scope_observations=observations)


def close_capture_send_peer(receiver,port,adb,result):
    completed=True
    if receiver:
        try:
            receiver.close()
            result['host_receiver_identity']=receiver.identity
            result['host_receiver_closed']=receiver.process is None or receiver.process.poll() is not None
            assert result['host_receiver_closed'],'Owned host receiver is still alive'
        except BaseException as error:
            result['host_receiver_closed']=False
            result['host_receiver_cleanup_error']=str(error)
            completed=False
    if port:
        try:
            assert type(port) is str and port.isdecimal() and 1024<=int(port)<=65535
            adb('forward','--remove','tcp:'+port)
            result['signaling_forward_removed']=True
        except BaseException as error:
            result['signaling_forward_cleanup_error']=str(error)
            completed=False
    return completed


def decode_send_title(title,token,last):
    if not title.startswith('PENSEND1:'):return None
    assert len(title)<=4096,'Unbounded capture sender metadata'
    state=json.loads(title[9:])
    assert type(state['v']) is int and state['v']==1 and state['s']==token
    assert type(state['n']) is int and max(1,last)<=state['n']<=(2048 if state.get('gpuSoakSeconds')==900 else 256)
    assert state['role']=='sender' and state['producer']=='pen' and state['captureSource'] is True and state['secure'] is True
    assert state['error']=='' and state['stopReason'] in ('','native-ended'),state
    assert type(state['started']) is bool and type(state['finished']) is bool
    assert type(state['generatedFrames']) is int and state['generatedFrames']==0,'Real-source trial generated synthetic frames'
    for key in ('frames','encoded','audioPackets','received','echoed','sentWidth','sentHeight'):
        assert type(state[key]) is int and 0<=state[key]<=10000000
    assert len(state['view'])==2 and all(type(v) is int and 0<v<=10000 for v in state['view'])
    if not state['started']:rectangle(state['button'],state['view'])
    if state['captureTracks']:
        assert len(state['captureTracks'])==2
        assert {row['kind'] for row in state['captureTracks']}=={'audio','video'}
        assert all(row['state'] in ('live','ended') for row in state['captureTracks'])
    return state


def validate_capture_encoder(log):
    frames=[int(value) for value in re.findall(r'PenMppVideoEncoder output frames=(\d+)',log)]
    assert frames and max(frames)>=120 and 'PenMppVideoEncoder ready codec=H264' in log,'No sustained native H264 output'
    assert 'PenMppVideoEncoder failed stage=' not in log,'Native encode failed'
    assert log.count('Pen capture consent opened')==1 and 'Pen capture permission result granted=1 mask=3' in log
    assert 'Pen capture started id=' in log,'No actual authorized source session'
    return dict(output_frame_reports=frames,native_encode=True,real_capture=True)


def capture_audio_health(log):
    recovered=len(re.findall(r'Pcm(?:Readi|AvailUpdate) failed with error [^\n]+\. Successfully recovered\.',log))
    failed=len(re.findall(r'Pcm(?:Readi|AvailUpdate) failed with error [^\n]+\. Unsuccessfully recovered\.',log))
    fatal=len(re.findall(r'(?:^|\] )Pcm(?:Recover|Prepare|Start|Readi|AvailUpdate): [^\n]+',log,re.MULTILINE))
    partial=len(re.findall(r'PcmReadi returning less than expected frames:',log))
    return dict(recovered_read_errors=recovered,unrecovered_read_errors=failed,
        fatal_read_errors=fatal,short_reads_dropped=partial,
        audio_input_stability_accepted=not recovered and not failed and not fatal and not partial,
        scope='Log health only; RTP/sample progress is not proof of gap-free or acoustically correct input')


def read_decoder_only_devices(shell):
    """Exact measured no-encoder topology, not missing-state-as-idle fallback."""
    lines=shell('cat /proc/mpp_service/supports-device').strip().splitlines()
    assert lines and lines[0]=='---- SUPPORT DEVICES ----','Unknown MPP device catalogue'
    devices=[]
    for line in lines[1:]:
        match=re.fullmatch(r'DEVICE\[\s*([0-9]+)\]:([A-Z0-9_]+)\s+HW_ID:(0x[0-9a-fA-F]{8})',line)
        assert match,'Malformed MPP device catalogue'
        devices.append((int(match[1]),match[2],int(match[3],16)))
    assert sorted(devices)==[(9,'RKVDEC',0x72bb0f01),(13,'RKJPEGD',0xdb1f0005)], \
        'This explicit software control requires the measured decoder-only driver set'
    return dict(devices=devices,encoder_registered=False,physical_encoder_absent=False,
        scope='Current registered driver set only, not physical SoC capability')


def validate_software_encoder(state,log):
    assert state['softwareEncoderTrial'] is True
    assert 'OpenH264' in state['videoEncoder'] and state['powerEfficientEncoder'] is False, \
        'Software control must observe the real non-hardware H264 encoder'
    assert 'PenMppVideoEncoder ready' not in log and 'PenMppVideoEncoder output frames=' not in log
    assert log.count('Pen capture consent opened')==1 and 'Pen capture permission result granted=1 mask=3' in log
    assert 'Pen capture started id=' in log
    return dict(implementation=state['videoEncoder'],hardware_encode=False,real_capture=True)


def run_ordinary_capture_send(shell,inject,work,runtime,session,token,geometry,trial,receiver,profile=None,gpu=False,browser_mode='native',fd_reader=None,gpu_loss=None,post_fault_soak=None,software_encoder=False):
    from capture_trial_profile import capture_trial_profile
    profile=profile or capture_trial_profile('meb')
    validate_capture_send_profile(profile,geometry,gpu,browser_mode)
    assert gpu_loss is None or gpu and fd_reader,'Isolated GPU recovery requires owned FD observations'
    assert post_fault_soak is None or gpu_loss and fd_reader and browser_mode=='native'
    assert type(software_encoder) is bool and (not software_encoder or not gpu and not gpu_loss and fd_reader), \
        'Software control requires native CPU geometry and a complete descriptor census'
    q=shlex.quote;last=0
    result=dict(accepted=False,no_pen_cdp=True,independent_host_receiver=True,raw_media_saved=False,
        real_sources_transmitted=True,generated_sources=False,samples=[])
    trial['capture_send']=result
    result['software_encoder_requested']=software_encoder
    result.update(gpu_requested=gpu,source_profile=dict(serial=profile.serial,screen=profile.screen,
        card=profile.card,device=profile.device,camera=profile.camera,native_camera_size=profile.size),
        browser_mode=browser_mode,panel=geometry['panel'],viewport=[geometry['panel'][0],geometry['panel'][1]-geometry['toolbar']])
    browser=ordinary_browser_owner(shell,runtime,session)
    def log():return shell('cat '+q(work+'/chromium.log'))
    def read():
        nonlocal last
        title=shell('sqlite3 -readonly -cmd '+q('.timeout 500')+' '+q(work+'/chromium/browser.sqlite3')+' '+
            q('SELECT title FROM tabs WHERE profile_id=1 AND active=1;'))
        state=decode_send_title(title,token,last)
        if state:last=state['n']
        return state
    def wait(test,label,seconds=8):
        deadline=time.monotonic()+seconds
        while time.monotonic()<deadline:
            value=test()
            if value:return value
            time.sleep(.1)
        result['failure_state']=read();raise AssertionError(label)
    ready=wait(lambda:read(),'No trustworthy ordinary source page')
    assert bool(ready.get('gpuLossTrial',False))==bool(gpu_loss),'Wrong explicit source-fault fixture'
    assert ready.get('gpuSoakSeconds',0)==(900 if post_fault_soak else 0),'Wrong explicit post-fault window'
    assert bool(ready.get('softwareEncoderTrial',False))==software_encoder,'Wrong explicit encoder fixture'
    assert not ready['started'] and not ready['finished'] and ready['view']==[geometry['panel'][0],geometry['panel'][1]-geometry['toolbar']]
    assert capture_sources_idle(shell,profile)
    if software_encoder:result['driver_before']=read_decoder_only_devices(shell)
    else:assert not read_encoder_sessions(shell).strip()
    assert 'Pen capture consent opened' not in log()
    if gpu:result['gpu_before']=observe_capture_send_gpu(shell,work,runtime,session)
    receiver.start();assert receiver.prepare()==token
    x,y,w,h=ready['button'];inject(x+w/2,geometry['toolbar']+y+h/2)
    wait(lambda:'Pen capture consent opened' in log(),'No physical-source consent prompt')
    x,y,w,h=geometry['allow'];inject(x+w/2,y+h/2)
    live=wait(lambda:(s:=read()) and len(s['captureTracks'])==2 and not s['finished'] and s,'No native camera/PDM stream')
    assert live['trusted'] is True
    settings=live['captureSettings'];video=settings['video'];audio=settings['audio']
    assert all(type(video[k]) in (int,float) and math.isfinite(video[k]) and video[k]>0 for k in ('width','height','frameRate'))
    assert video['width']*3==video['height']*4 and 640<=video['width']<=960 and audio['sampleRate']==48000
    result['audio_owner']=ordinary_audio_owner(shell,runtime,browser,profile)
    result['audio_pcm_hw_params']=shell('cat '+profile.status.rsplit('/',1)[0]+'/hw_params')
    result['camera_owner']=ordinary_camera_owner(shell,runtime,browser)
    deadline=time.monotonic()+20;passed=False
    while time.monotonic()<deadline:
        time.sleep(.5);state=read();remote=receiver.observe()
        assert state and not state['finished'] and state['trusted'],state
        assert remote and not remote['error'] and not remote['finished'],remote
        resources=sample_media_resources(shell,runtime,fd_reader=fd_reader);gpu_process=resources['gpu'];pid=gpu_process['pid']
        libraries=sorted({line.split()[-1] for line in checked_mappings(shell('cat /proc/'+pid+'/maps'))
            if any(name in line for name in ('libpen_mpp_encoder.so','librockchip_mpp.so','libmali','libv4l-rkmpp'))})
        if fd_reader:
            assert gpu_process['descriptor_method']=='native-proc-v1' and gpu_process['descriptor_census']=='complete'
            native_mpp=gpu_process['mpp_fds']>0;retries=gpu_process['descriptor_snapshot_retries']
        else:
            descriptors,retries=owned_fd_listing(shell,runtime,pid,gpu_process['birth'])
            native_mpp=' -> /dev/mpp_service' in descriptors
        assert stat_identity(shell('cat /proc/'+pid+'/stat'))['birth']==gpu_process['birth']
        native=validate_capture_send_libraries(libraries,runtime,gpu) and native_mpp
        if software_encoder:
            assert not native_mpp,'Software control unexpectedly retained a native codec FD'
        if gpu:
            expected=[row for row in result['gpu_before']['scope']['processes'] if row['role']=='gpu']
            assert len(expected)==1 and (str(expected[0]['pid']),expected[0]['birth'])==(pid,gpu_process['birth'])
        result['samples'].append(dict(sender=state,receiver=remote,resources=resources,
            native=dict(pid=pid,birth=gpu_process['birth'],libraries=libraries,mpp_fd=native,descriptor_snapshot_retries=retries,
                descriptor_method=gpu_process.get('descriptor_method','legacy-text'))))
        reports=[int(value) for value in re.findall(r'PenMppVideoEncoder output frames=(\d+)',log())]
        encoder_ready=(not native_mpp and 'OpenH264' in state.get('videoEncoder','') and state.get('powerEfficientEncoder') is False) if software_encoder else bool(native and reports and max(reports)>=120)
        if (encoder_ready and state['encoded']>=120 and remote['decoded']>=120 and
                remote['decodedAudioFrames']>=4800 and remote['audioPackets']>100 and remote['received']==remote['echoed']==8):
            passed=True;break
    assert passed,'Real-source native send did not reach the independent receiver'
    state=result['samples'][-1]['sender']
    assert state['connection']=='connected' and state['videoCodec'].lower()=='video/h264' and state['audioCodec'].lower()=='audio/opus'
    assert (state['sentWidth'],state['sentHeight'])==(640,480) and state['received']==state['echoed']==8
    result['encoder']=validate_software_encoder(state,log()) if software_encoder else validate_capture_encoder(log())
    result['host_receiver']=receiver.verify()
    if gpu_loss:
        result['gpu_loss']={}
        gpu_loss(read,receiver,browser,result['gpu_loss'])
        assert result['gpu_loss']['verified']
        result['host_receiver']=result['gpu_loss']['receiver_after']
    if post_fault_soak:
        result['soak']={};post_fault_soak.run(read,receiver,result['soak'],result['gpu_loss'])
        result['host_receiver']=result['soak']['receiver_final']
    result['audio_owner_final']=ordinary_audio_owner(shell,runtime,browser,profile)
    result['camera_owner_final']=ordinary_camera_owner(shell,runtime,browser)
    before_stop=read();assert not before_stop['finished'] and all(row['state']=='live' for row in before_stop['captureTracks'])
    offset=len(log());inject(geometry['panel'][0]-24,geometry['panel'][1]-50)
    ended=wait(lambda:(s:=read()) and s['n']>before_stop['n'] and s['finished'] and s['stopReason']=='native-ended' and s,'Native Stop did not end real-source sending')
    assert 'Pen capture revoked removed=1 stops=1' in log()[offset:],'Source failure cannot substitute for the physical Stop action'
    assert all(row['state']=='ended' for row in ended['captureTracks'])
    wait(lambda:capture_sources_idle(shell,profile),'Real-source Stop retained camera/PDM')
    if software_encoder:
        result['driver_after']=read_decoder_only_devices(shell)
        assert result['driver_after']==result['driver_before']
    else:wait(lambda:not read_encoder_sessions(shell).strip(),'Real-source Stop retained native encoder')
    if post_fault_soak:post_fault_soak.release(result['soak'])
    if gpu:
        result['gpu_after']=observe_capture_send_gpu(shell,work,runtime,session,2 if gpu_loss else 1)
        def cohort(record):
            return sorted((row['role'],str(row['pid']),row['birth']) for row in record['scope']['processes']
                if row['role'] in ('browser','renderer','gpu','weston','zygote'))
        expected=result['gpu_loss']['gpu_after'] if gpu_loss else result['gpu_before']
        assert cohort(expected)==cohort(result['gpu_after']),'GPU sender pipeline was replaced'
    result.update(accepted=True,native_stop=ended,encoder_released=True,physical_sources_released=True,
        audio_input_health=capture_audio_health(log()))
