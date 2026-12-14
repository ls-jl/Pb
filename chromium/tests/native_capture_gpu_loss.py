# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""One owned GPU-service fault during live H264 capture; never kernel/module IO."""
import copy
import re
import shlex
import time
from cdp_client import Client,get_json
from collect_gpu_scope import validate
from native_media_resources import sample_media_memory
from native_process_sample import stat_identity,device_fd_present
from native_renderer_evidence import observe_renderer


def validate_capture_progress(before,after):
    for state in (before,after):
        assert state['phase']=='live' and not state['error'] and not state['guardFired'] and not state['sourceEnded']
        assert state['trusted'] and state['liveTracks']==2 and state['configuration']['gpuLossTrial'] is True
        assert state['connection']==state['remoteConnection']=='connected'
        assert state['outbound']['codec'].lower()==state['inbound']['codec'].lower()=='video/h264'
        assert state['outbound']['encoder']=='PenMppVideoEncoder' and state['outbound']['powerEfficient'] is True
        assert 'PenMppVideoDecoder' in state['inbound']['decoder']
        identity=state['rtcIdentity']
        assert identity['pairs']==identity['offers']==1 and re.fullmatch('[0-9a-f-]{36}',identity['document'])
        for key in ('sourceTracks','remoteTracks'):
            assert len(identity[key])==2 and {row['kind'] for row in identity[key]}=={'audio','video'}
            assert all(type(row['id']) is str and row['id'] for row in identity[key])
    assert before['rtcIdentity']==after['rtcIdentity'],'Capture peers/document/tracks were replaced'
    for field in ('decodedFrames','decodedAudioFrames'):
        assert after[field]>before[field],'Capture output stalled: '+field
    for field in ('outbound','inbound'):
        assert after[field]['frames']>before[field]['frames'] and after[field]['bytes']>before[field]['bytes']
    assert after['audioInbound']['packets']>before['audioInbound']['packets']
    assert after['sent']==after['received']==after['echoed']==before['sent']+1


def verify_fault_owner(shell,runtime,work,session,owner,scope,observations=None):
    validate(scope['processes'],'scoped',runtime)
    def one(role):
        values=[row for row in scope['processes'] if row['role']==role]
        assert len(values)==1,'Ambiguous '+role+' owner'
        return values[0]
    browser,gpu=one('browser'),one('gpu');q=shlex.quote
    assert shell('cat '+q(work+'/browser-session')).strip()==session
    assert shell('cat '+q(work+'/gpu-profile')).strip()=='gpu'
    assert shell('readlink /proc/'+owner['pid']+'/exe').strip()==runtime+'/browser-supervisor'
    raw=shell('cat /proc/'+owner['pid']+'/stat')
    assert stat_identity(raw)['birth']==owner['starttime']
    assert raw[raw.rfind(')')+2:].split()[2]==owner['pgid']==owner['pid'],'Supervisor group changed'
    for role,row in (('browser',browser),('gpu',gpu)):
        pid=str(row['pid'])
        assert shell('readlink /proc/'+pid+'/exe').strip()==runtime+'/pen_browser'
        raw=shell('cat /proc/'+pid+'/stat')
        assert stat_identity(raw)['birth']==row['birth']
        fields=raw[raw.rfind(')')+2:].split()
        if observations is not None:observations.append(dict(role=role,pid=pid,birth=row['birth'],ppid=fields[1],pgid=fields[2]))
        # The supervisor's spawn() gives each top-level child its own group.
        # Chromium's GPU service inherits the Browser leader's group.
        assert fields[2]==str(browser['pid']),'Fault target escaped the Browser process group'
        command=shell("tr '\\000' ' ' < /proc/"+pid+'/cmdline').split()
        assert ('--type=gpu-process' in command)==(role=='gpu')
        if role=='browser':
            assert fields[1]==owner['pid'],'Browser is not the owned supervisor child'
            assert '--pen-session='+session in command and '--pen-control-generation=1' in command
        else:
            assert shell("awk '{print $4}' /proc/"+pid+'/stat').strip()==str(browser['pid'])
            assert re.search(r'^Max core file size\s+0\s+',shell('cat /proc/'+pid+'/limits'),re.M)
    return browser,gpu


def run_capture_gpu_loss(endpoint,client,read,before,shell,work,runtime,session,owner,scope,result,
    clock=time.monotonic,sleep=time.sleep):
    transport=shell
    shell=lambda command:transport(command).strip()
    record=dict(verified=False,crash_requests=0,trigger='Browser.crashGpuProcess',before=copy.deepcopy(before),
        session=session,owner=dict(owner),
        limits='Real capture, same-browser RTC, one owned GPU-service loss; not kernel/MPP driver fault or sustained/physical-quality acceptance')
    result['gpu_loss']=record;q=shlex.quote
    try:
        initial=scope();record['owner_checks_before']=[]
        browser,gpu=verify_fault_owner(shell,runtime,work,session,owner,initial,record['owner_checks_before'])
        assert before['configuration']['gpuLossTrial'] is True and before['outbound']['encoder']=='PenMppVideoEncoder'
        assert before['outbound']['powerEfficient'] is True and 'PenMppVideoDecoder' in before['inbound']['decoder']
        assert device_fd_present(shell,gpu['pid'],gpu['birth'],'/dev/mpp_service')
        resources=sample_media_memory(shell,runtime)
        record.update(scope_before=initial,resources_before=resources)
        assert resources['pss_kb']+resources['swap_pss_kb']<=640*1024 and resources['system']['MemAvailable']>=80*1024
        observed=observe_renderer(shell,work,session,owner,initial,'gpu')
        assert observed and observed['presentation_epoch']==1
        record['renderer_before']=observed
        # Proc/maps/ownership checks can take seconds. Do not compare recovered
        # counters against the older sample passed in before those checks.
        current=read()
        assert current and current['phase']=='live' and not current['error'] and not current['sourceEnded']
        assert current['rtcIdentity']==before['rtcIdentity']
        record['initial_capture']=record['before']
        before=copy.deepcopy(current);record['before']=before
        browser_client=Client(get_json(endpoint+'/json/version')['webSocketDebuggerUrl'])
        try:
            record['crash_requests']+=1
            browser_client.call('Browser.crashGpuProcess')
        finally:browser_client.close()
        deadline=clock()+35
        # CrashGpuProcess acknowledges a request, not completed destruction.
        # First require a new successfully presented GPU epoch observed by
        # MiniApp; only then join the new live GPU process and media progress.
        observed=None
        while clock()<deadline:
            value=observe_renderer(shell,work,session,owner,initial,'gpu')
            if value and value['presentation_epoch']==2:
                observed=value;break
            assert not value or value['presentation_epoch']==1,'Repeated GPU loss during capture'
            sleep(.1)
        assert observed,'No replacement GPU presentation observed'
        final_scope=scope();record['owner_checks_after']=[]
        new_browser,new_gpu=verify_fault_owner(shell,runtime,work,session,owner,final_scope,record['owner_checks_after'])
        assert (new_browser['pid'],new_browser['birth'])==(browser['pid'],browser['birth'])
        assert (new_gpu['pid'],new_gpu['birth'])!=(gpu['pid'],gpu['birth'])
        record.update(scope_after=final_scope,renderer_after=observed)
        advanced=None;ping_sent=False
        while clock()<deadline:
            value=read();record['last_state']=value
            assert value and value['phase']=='live' and not value['error'] and not value['guardFired'] and not value['sourceEnded'],value
            assert value['rtcIdentity']==before['rtcIdentity'],'Fault rebuilt capture transport or source'
            if not ping_sent:
                sent=client.call('Runtime.evaluate',dict(expression='window.pingCaptureChannel()',returnByValue=True))['result'].get('value')
                assert sent==before['sent']+1;ping_sent=True
            if (value.get('outbound',{}).get('frames',0)>before['outbound']['frames']+15 and
                value.get('inbound',{}).get('frames',0)>before['inbound']['frames']+10 and
                value['sent']==value['received']==value['echoed']==before['sent']+1):
                advanced=value;break
            sleep(.2)
        assert advanced,'No continuing real-source H264 after GPU loss'
        validate_capture_progress(before,advanced)
        assert device_fd_present(shell,new_gpu['pid'],new_gpu['birth'],'/dev/mpp_service')
        observed=observe_renderer(shell,work,session,owner,final_scope,'gpu')
        assert observed and observed['presentation_epoch']==2
        native=shell('cat '+q(work+'/chromium.log'))
        new_prefix=r'^\['+str(new_gpu['pid'])+r':[0-9]+:[^\n]*'
        assert re.search(new_prefix+r'PenMppVideoEncoder ready codec=H264',native,re.M),'No MPP encoder on replacement GPU'
        assert re.search(new_prefix+r'PenMppVideoEncoder output frames=',native,re.M),'Replacement GPU did not encode'
        assert re.search(new_prefix+r'PenMppVideoDecoder initialized codec=H264',native,re.M),'No MPP decoder on replacement GPU'
        record.update(after=advanced,scope_after=final_scope,renderer_after=observed,
            resources_after=sample_media_memory(shell,runtime),verified=True)
    finally:
        try:record['final_state']=read()
        except Exception as error:
            was_verified=record['verified'];record['verified']=False
            record['terminal_observation_error']=type(error).__name__
            if was_verified:raise
