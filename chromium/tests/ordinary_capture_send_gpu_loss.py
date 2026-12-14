# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""One identity-checked GPU child death, with the original independent RTC peer."""
import copy
import re
import shlex
import time
from native_capture_gpu_loss import verify_fault_owner
from native_process_sample import stat_identity
from native_renderer_evidence import observe_renderer
from native_media_resources import sample_media_resources
from ordinary_capture_checks import ordinary_audio_owner,ordinary_camera_owner
from ordinary_capture_send_checks import observe_capture_send_gpu


def validate_live(state,role,hardware=True):
    assert state['role']==role and state['gpuLossTrial'] is True and state['captureSource'] is True
    assert state['trusted'] and state['started'] and not state['finished'] and not state['error']
    assert state['connection']=='connected'
    identity=state['rtcIdentity']
    assert re.fullmatch(r'[0-9a-f-]{36}',identity['document']) and identity['pairs']==identity['offers']==1
    tracks=identity['sourceTracks' if role=='sender' else 'remoteTracks']
    assert len(tracks)==2 and {row['kind'] for row in tracks}=={'audio','video'}
    assert all(type(row['id']) is str and row['id'] for row in tracks)
    if role=='sender':
        assert all(track['state']=='live' for track in state['captureTracks']) and len(state['captureTracks'])==2
        assert state['videoCodec'].lower()=='video/h264' and (state['sentWidth'],state['sentHeight'])==(640,480)
        if hardware:assert 'PenMppVideoEncoder' in state['videoEncoder'] and state['powerEfficientEncoder'] is True
    else:assert state['remoteConnection']=='connected'


def validate_continuity(before,after,remote_before,remote_after):
    for state in (before,after):validate_live(state,'sender')
    for state in (remote_before,remote_after):validate_live(state,'receiver')
    assert before['rtcIdentity']==after['rtcIdentity'] and remote_before['rtcIdentity']==remote_after['rtcIdentity'], \
        'Recovery replaced document, source tracks or PeerConnection'
    assert before['s']==after['s'] and after['encoded']>before['encoded']+15
    assert remote_after['decoded']>remote_before['decoded']+15 and remote_after['advancingFrames']>remote_before['advancingFrames']+8
    assert remote_after['decodedAudioFrames']>remote_before['decodedAudioFrames']+48000
    assert remote_after['audioPackets']>remote_before['audioPackets']
    assert before['received']==before['echoed']==remote_before['received']==remote_before['echoed']==8
    assert after['received']==after['echoed']==remote_after['received']==remote_after['echoed']==9


def run_gpu_loss(shell,work,runtime,session,owner,read,receiver,browser_owner,profile,fd_reader,record,
                 clock=time.monotonic,sleep=time.sleep):
    q=shlex.quote
    record.update(verified=False,trigger='owned GPU SIGKILL',crash_requests=0,peer_rebuilt=False)
    initial=observe_capture_send_gpu(shell,work,runtime,session)
    browser,gpu=verify_fault_owner(shell,runtime,work,session,owner,initial['scope'])
    assert (str(browser['pid']),browser['birth'])==(browser_owner['pid'],browser_owner['birth'])
    camera=ordinary_camera_owner(shell,runtime,browser_owner)
    audio=ordinary_audio_owner(shell,runtime,browser_owner,profile)
    before=copy.deepcopy(read());remote_before=copy.deepcopy(receiver.verify()['state'])
    validate_live(before,'sender');validate_live(remote_before,'receiver')
    native_before=shell('cat '+q(work+'/chromium.log'))
    pid=str(gpu['pid'])
    command=' && '.join((
        'test "$(cat '+q(work+'/browser-session')+')" = '+q(session),
        'test "$(readlink /proc/'+pid+'/exe)" = '+q(runtime+'/pen_browser'),
        'test "$(awk \'{print $4 ":" $5 ":" $22}\' /proc/'+pid+'/stat)" = '+q(str(browser['pid'])+':'+str(browser['pid'])+':'+gpu['birth']),
        'kill -KILL '+pid,'echo PEN_GPU_SIGNALLED'))
    record.update(gpu_before=initial,sender_before=before,receiver_before=remote_before,camera_before=camera,audio_before=audio)
    record['crash_requests']=1
    assert shell(command).strip()=='PEN_GPU_SIGNALLED','GPU identity changed before the one allowed fault'
    deadline=clock()+35;presented=None
    while clock()<deadline:
        value=observe_renderer(shell,work,session,owner,initial['scope'],'gpu')
        record['last_renderer']=value
        assert not value or value['generation']==1 and value['presentation_epoch'] in (1,2),'Session restarted or repeated GPU loss'
        if value and value['presentation_epoch']==2:presented=value;break
        sleep(.1)
    assert presented,'No successfully presented replacement GPU'
    final=observe_capture_send_gpu(shell,work,runtime,session,2)
    record['gpu_after']=final
    new_browser,new_gpu=verify_fault_owner(shell,runtime,work,session,owner,final['scope'])
    assert (new_browser['pid'],new_browser['birth'])==(browser['pid'],browser['birth'])
    assert (new_gpu['pid'],new_gpu['birth'])!=(gpu['pid'],gpu['birth'])
    def cohort(scope):
        return sorted((row['role'],str(row['pid']),row['birth']) for row in scope['scope']['processes']
            if row['role'] in ('browser','renderer','weston','zygote'))
    assert cohort(initial)==cohort(final),'GPU fault replaced another pipeline owner'
    assert receiver.ping()==9
    advanced=None
    while clock()<deadline:
        state=read();remote=receiver.observe()
        record.update(last_sender=state,last_receiver=remote)
        validate_live(state,'sender',hardware=False);validate_live(remote,'receiver')
        assert state['rtcIdentity']==before['rtcIdentity'] and remote['rtcIdentity']==remote_before['rtcIdentity']
        log=shell('cat '+q(work+'/chromium.log'))
        assert log.startswith(native_before),'Recovery replaced its log/session'
        assert 'InitFallbackEncoder' not in log[len(native_before):],'Recovery selected software encoding'
        prefix=r'^\['+str(new_gpu['pid'])+r':[0-9]+:[^\n]*'
        reports=[int(n) for n in re.findall(prefix+r'PenMppVideoEncoder output frames=(\d+)',log,re.M)]
        record['native_reports']=reports
        if (reports and max(reports)>=120 and 'PenMppVideoEncoder' in state['videoEncoder'] and state['powerEfficientEncoder'] is True and state['encoded']>before['encoded']+15 and
                remote['decoded']>remote_before['decoded']+15 and remote['decodedAudioFrames']>remote_before['decodedAudioFrames']+48000 and
                state['received']==state['echoed']==remote['received']==remote['echoed']==9):
            advanced=(state,remote,log,reports);break
        sleep(.2)
    assert advanced,'No continuing native independent sending after the GPU fault'
    state,remote,log,reports=advanced
    validate_continuity(before,state,remote_before,remote)
    assert re.search(prefix+r'PenMppVideoEncoder ready codec=H264',log,re.M)
    assert 'PenMppVideoEncoder failed stage=' not in log and 'rejected rate update' not in log
    assert log.count('Pen capture consent opened')==1,'Recovery silently requested capture again'
    assert camera==ordinary_camera_owner(shell,runtime,browser_owner) and audio==ordinary_audio_owner(shell,runtime,browser_owner,profile)
    resources=sample_media_resources(shell,runtime,fd_reader=fd_reader)
    assert (resources['gpu']['pid'],resources['gpu']['birth'])==(str(new_gpu['pid']),new_gpu['birth'])
    assert resources['gpu']['descriptor_method']=='native-proc-v1' and resources['gpu']['mpp_fds']>0
    old=shell('cat /proc/'+pid+'/stat 2>/dev/null || true').strip()
    assert not old or stat_identity(old)['birth']!=gpu['birth']
    record.update(gpu_after=final,sender_after=state,receiver_after=receiver.verify(9),
        native_reports=reports,resources_after=resources,verified=True,
        limits='One measured-direction independent call; not kernel/module fault, physical media quality, long-call or public broker acceptance')
    return record
