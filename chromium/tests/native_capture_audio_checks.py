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
"""Real PDM capture: statistics only; verify native route ownership, never set it."""
import re
import shlex
import time
from contextlib import contextmanager
from miniapp_rotation_trial import raw_point


def mic_path(shell,card=0):
    assert card in (0,1),'Unmeasured capture control card'
    raw=shell(f'amixer -c {card} sget "Capture MIC Path"')
    match=re.search(r"Item0: '([^']+)'",raw)
    assert match and match[1] in ('MIC OFF','Main Mic'),'Unexpected capture route'
    return match[1]


@contextmanager
def owned_mic_route(shell,evidence,profile=None):
    from capture_trial_profile import capture_trial_profile
    profile=profile or capture_trial_profile('meb')
    assert mic_path(shell,profile.card)=='MIC OFF','Do not alter a pre-existing microphone route'
    assert shell('cat '+profile.status).strip()=='closed'
    before=shell('amixer -D hw:0 cget name="Master Playback Volume"')
    metadata=shell('cat /proc/asound/pcm')
    assert profile.pcm_line in metadata.splitlines()
    result={'initial_route':'MIC OFF','production_route_owner':True,'restored':False,'raw_audio_saved':False,
        'harness_mixer_writes':False}
    evidence['capture_audio_route']=result
    try:
        yield
    finally:
        assert not shell('pidof pen_browser weston browser-supervisor || true').strip(),'Stop owned capture before restoring route'
        assert shell('cat '+profile.status).strip()=='closed','Do not restore a route used by another recorder'
        result['restored']=mic_path(shell,profile.card)=='MIC OFF' and shell('amixer -D hw:0 cget name="Master Playback Volume"')==before
        assert result['restored'],'Microphone route or playback volume not restored'


def run_capture_audio_checks(endpoint,shell,inject,work,evidence,capture):
    from cdp_client import Client,get_json
    target=next(p for p in get_json(endpoint+'/json/list') if p['type']=='page')
    client=Client(target['webSocketDebuggerUrl'])
    result={'steps':[],'accepted':False,'raw_audio_saved':False}
    evidence['capture_audio']=result
    def read():return client.call('Runtime.evaluate',{'expression':'window.captureAudioProbe?.()','returnByValue':True})['result'].get('value')
    def log():return shell('cat '+shlex.quote(work+'/chromium.log'))
    def wait(check,label,seconds=6):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            value=check()
            if value:return value
            time.sleep(.05)
        raise AssertionError(label)
    def tap(x,y):
        x,y=raw_point(x,y,960,266,270,(113,378,0,960));inject(f'tap {x} {y}')
    def start(allow):
        state=wait(lambda:(s:=read()) and s.get('permission')=='prompt' and s,'Microphone permission observer not ready/prompt')
        assert not state['permissionError']
        permission_events=len(state['permissionEvents'])
        count=len(read()['requests']);offset=len(log());r=read()['control']
        tap(r['x']+r['width']/2,44+r['y']+r['height']/2)
        def geometry():
            rows=re.findall(r'Pen capture consent layout id=(\d+) allow=([\d,]+) deny=([\d,]+)',log()[offset:])
            return rows[-1] if rows else None
        try:row=wait(geometry,'No fresh native microphone consent')
        except AssertionError:
            result['failure_state']=read()
            result['host_diagnostics']=shell('cat '+shlex.quote(work+'/host-scene-diagnostics.json')+' 2>/dev/null || true')
            raise
        rect=tuple(map(int,row[1 if allow else 2].split(',')))
        tap(rect[0]+rect[2]/2,rect[1]+rect[3]/2)
        if allow:
            wait(lambda:'Pen capture permission result granted=1 mask=1' in log()[offset:],
                'No native grant before microphone route activation')
        def terminal():
            state=read()
            return state if len(state['requests'])==count+1 and state['requests'][-1]['outcome']!='pending' else None
        state=wait(terminal,'Native audio request did not finish')
        assert state['autoStopped']==0,state
        assert state['requests'][-1]['outcome']==('live' if allow else 'denied'),state
        if allow:
            assert 'Pen capture route acquired id=' in log()[offset:]
            assert mic_path(shell)=='Main Mic','Production route was not enabled'
            state=wait(lambda:(s:=read()) and s['permission']=='granted' and s,'Native grant did not notify Permissions API')
            assert state['permissionEvents'][permission_events:]==['granted'],state
        else:
            assert mic_path(shell)=='MIC OFF','Deny changed the microphone route'
            assert state['permission']=='prompt' and len(state['permissionEvents'])==permission_events
        return state
    def live():
        state=wait(lambda:(s:=read()) and s['frames']>=4800 and s,'No continuous browser input callbacks')
        assert state['tracks']==[{'kind':'audio','state':'live'}] and state['context']=='running' and not state['autoStopped'],state
        status=shell('cat /proc/asound/card0/pcm1c/sub0/status')
        owner=re.search(r'owner_pid\s*:\s*(\d+)',status)
        assert 'RUNNING' in status and owner,status
        executable=shell('readlink /proc/'+owner[1]+'/exe').strip()
        command=shell("tr '\\000' ' ' < /proc/"+owner[1]+'/cmdline')
        assert executable.endswith('/8001237796221269/a/assets/browser-runtime/pen_browser')
        assert '--utility-sub-type=audio.mojom.AudioService' in command and '--alsa-input-device=plughw:0,1' in command
        birth=shell("awk '{print $22}' /proc/"+owner[1]+'/stat').strip()
        assert birth.isdecimal()
        return {'frames':state['frames'],'rms':state['rms'],'peak':state['peak'],'settings':state['settings'],
            'pcm_owner':owner[1],'pcm_owner_birth':birth}
    def ended():
        state=read()
        if state['tracks']==[{'kind':'audio','state':'ended'}]:
            assert not state['autoStopped'],'Fallback timeout is not native stop acceptance'
            return state
        return None
    def center(opened):
        points=(114,144,184,224,264,304) if opened else (376,350,304,254,204,154,114)
        try:
            shell(f'send_event touch press {points[0]} 480')
            for x in points[1:]:time.sleep(.04);shell(f'send_event touch slip {x} 480')
        finally:shell('send_event touch release')
    opened=False
    try:
        denied=start(False)
        count=len(denied['requests']);offset=len(log())
        client.call('Runtime.evaluate',{'expression':'void window.retryCaptureNoGesture()','returnByValue':True})
        wait(lambda:len(read()['requests'])==count+1 and read()['requests'][-1]['outcome']=='denied','Retry reopened or stalled a permission prompt')
        assert 'Pen capture consent opened' not in log()[offset:]
        start(True);sample=live();capture('capture-audio-active')
        rows=re.findall(r'Pen capture indicator started=1 bounds=([\d,]+)',log());assert rows
        x,y,w,h=tuple(map(int,rows[-1].split(',')));tap(x+w/2,y+h/2)
        wait(ended,'Native capture stop did not end the track')
        wait(lambda:shell('cat /proc/asound/card0/pcm1c/sub0/status').strip()=='closed','PCM remained open after Stop')
        wait(lambda:mic_path(shell)=='MIC OFF','Stop left the native capture route enabled')
        wait(lambda:read()['permission']=='prompt','Native Stop did not notify permission revocation')
        assert shell('test ! -e '+shlex.quote(work+'/capture-route.journal')+' && echo absent').strip()=='absent'
        result['steps'].append({'kind':'native-stop','sample':sample,'permission_events':read()['permissionEvents']})
        start(True);sample=live();before=len(log());center(True);opened=True
        wait(ended,'Control center did not revoke active capture')
        assert 'Pen capture host authority lost' in log()[before:]
        wait(lambda:shell('cat /proc/asound/card0/pcm1c/sub0/status').strip()=='closed','Background PCM remained open')
        wait(lambda:mic_path(shell)=='MIC OFF','Control center left the native capture route enabled')
        result['steps'].append({'kind':'control-center','sample':sample})
        center(False);opened=False;time.sleep(.7)
        wait(lambda:read()['permission']=='prompt','Foreground restore left a stale denied permission')
        result['permission_observer_foreground_restored']=True
        start(True);sample=live()
        pid=sample['pcm_owner']
        assert shell("awk '{print $22}' /proc/"+pid+'/stat').strip()==sample['pcm_owner_birth']
        assert shell('readlink /proc/'+pid+'/exe').strip().endswith('/8001237796221269/a/assets/browser-runtime/pen_browser')
        command=shell("tr '\\000' ' ' < /proc/"+pid+'/cmdline')
        assert '--utility-sub-type=audio.mojom.AudioService' in command and '--alsa-input-device=plughw:0,1' in command
        shell('kill -KILL '+pid)
        wait(ended,'Owned AudioService loss did not end the capture track')
        wait(lambda:shell('cat /proc/asound/card0/pcm1c/sub0/status').strip()=='closed','Failed AudioService retained PCM')
        wait(lambda:mic_path(shell)=='MIC OFF','AudioService loss did not release native route ownership')
        result['steps'].append({'kind':'audio-service-loss','sample':sample,'owned_pid_birth_checked':True})
        client.call('Page.reload',{})
        wait(lambda:(s:=read()) and not s['requests'] and s,'Fixture reload did not replace the authorized document')
        start(True);sample=live()
        result['steps'].append({'kind':'pending-home','sample':sample})
        result['accepted']=True
    finally:
        if opened:center(False)
        client.close()


def crash_browser_with_live_route(shell,work,runtime,session,evidence):
    from native_process_sample import stat_identity
    assert mic_path(shell)=='Main Mic'
    assert 'RUNNING' in shell('cat /proc/asound/card0/pcm1c/sub0/status')
    assert shell('stat -c %a:%s '+shlex.quote(work+'/capture-route.journal')).strip()=='600:80'
    candidates=[]
    for pid in shell('pidof pen_browser').split():
        assert pid.isdecimal() and int(pid)>1
        if shell('readlink /proc/'+pid+'/exe').strip()!=runtime+'/pen_browser':continue
        command=shell("tr '\\000' ' ' < /proc/"+pid+'/cmdline').split()
        if any(arg.startswith('--type=') for arg in command):continue
        assert '--pen-session='+session in command
        candidates.append((pid,stat_identity(shell('cat /proc/'+pid+'/stat'))['birth']))
    assert len(candidates)==1,'Ambiguous owned browser identity'
    pid,birth=candidates[0]
    assert stat_identity(shell('cat /proc/'+pid+'/stat'))['birth']==birth
    assert shell('readlink /proc/'+pid+'/exe').strip()==runtime+'/pen_browser'
    evidence['capture_audio']['steps'][-1]['kind']='browser-loss'
    evidence['capture_audio']['browser_loss']={'pid':pid,'birth':birth,'live_pcm':True,'journal_present':True}
    shell('kill -KILL '+pid)
