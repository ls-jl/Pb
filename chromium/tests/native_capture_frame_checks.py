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
"""Real cross-site source ownership; native consent, no media retention."""
import re
import shlex
import time
from miniapp_rotation_trial import raw_point
from native_capture_audio_checks import mic_path


def validate_permission_snapshot(page,parent_microphone,child_camera):
    assert parent_microphone in ('prompt','granted') and child_camera in ('prompt','granted')
    result={}
    for name,value,expected in (
        ('parent',page,{'microphone':parent_microphone,'camera':'prompt'}),
        ('child',page.get('child'),{'microphone':'prompt','camera':child_camera})):
        assert value and value.get('permissionError')=='','Missing/failed '+name+' permission observer'
        assert value.get('permissions')==expected,'Cross-document permission mismatch: '+name
        events=value.get('permissionEvents')
        assert isinstance(events,list) and len(events)<=16
        assert all(type(event) is dict and set(event)=={'name','state'} and
            event['name'] in ('microphone','camera') and event['state'] in ('prompt','granted','denied') for event in events)
        result[name]={'permissions':dict(expected),'events':[dict(event) for event in events]}
    return result


def initial_permission_events(owner):
    events=owner['events']
    assert all(event['state'] in ('prompt','denied') for event in events),'Autoload granted capture permission'
    return [dict(event) for event in events]


def capture_camera_closed(shell):
    # Only browser FDs; do not disturb image/statistics nodes owned by firmware.
    return shell("for p in $(pidof pen_browser); do for f in /proc/$p/fd/*; do readlink \"$f\" 2>/dev/null || true; done; done").splitlines().count('/dev/video30')==0


def capture_sources_idle(shell,profile=None):
    from capture_trial_profile import capture_trial_profile
    profile=profile or capture_trial_profile('meb')
    return (shell('cat '+profile.status).strip()=='closed' and
        mic_path(shell,profile.card)=='MIC OFF' and capture_camera_closed(shell))


def run_capture_frame_checks(endpoint,shell,inject,work,evidence,panel=None,log_offset=0,pending_stop='home'):
    assert pending_stop in ('home','rotation')
    from cdp_client import Client,get_json
    target=next(row for row in get_json(endpoint+'/json/list') if row['type']=='page')
    client=Client(target['webSocketDebuggerUrl'])
    result={'accepted':False,'steps':[],'raw_media_saved':False,'media_transmitted':False}
    evidence['capture_frame']=result
    def read():return client.call('Runtime.evaluate',{'expression':'window.captureFrameProbe?.()','returnByValue':True})['result'].get('value')
    def log():return shell('cat '+shlex.quote(work+'/chromium.log'))
    def wait(test,label,seconds=8):
        deadline=time.monotonic()+seconds
        while time.monotonic()<deadline:
            value=test()
            if value:return value
            time.sleep(.06)
        result['failure_state']=read();raise AssertionError(label)
    def tap(x,y):
        if panel:return panel['tap'](x,y)
        x,y=raw_point(x,y,960,266,270,(113,378,0,960));inject(f'tap {x} {y}')
    def state(child=False):
        page=read();value=page['child'] if child else page
        if value:assert not value['autoStopped'] and not value['error'],value
        return value
    def control(name,child=False):
        page=read();owner=page['child'] if child else page
        r=owner['controls'][name];offset=page['frame'] if child else dict(x=0,y=0)
        tap(offset['x']+r['x']+r['width']/2,(panel['toolbar'] if panel else 44)+offset['y']+r['y']+r['height']/2)
    def request(kind,child=False,allow=True):
        before=len(state(child)['requests']);offset=len(log());control(kind,child)
        def opened():
            rows=re.findall(r'Pen capture consent layout id=(\d+) allow=([\d,]+) deny=([\d,]+)',log()[offset:])
            return rows[-1] if rows else None
        row=wait(opened,'No new per-document capture prompt')
        x,y,w,h=map(int,row[1 if allow else 2].split(','));tap(x+w/2,y+h/2)
        value=wait(lambda:(s:=state(child)) and len(s['requests'])==before+1 and
            s['requests'][-1]['outcome']!='pending' and s,'Capture request did not settle')
        terminal=value['requests'][-1]
        assert terminal['trusted'] and terminal['activated'] and terminal['kind']==kind
        assert terminal['outcome']==('live' if allow else 'denied'),value
        if not allow:assert terminal['error']=='NotAllowedError'
        else:assert 'Pen capture permission result granted=1 mask='+('1' if kind=='audio' else '2') in log()[offset:]
        return row[0]
    def audio():
        value=wait(lambda:(s:=state()) and s['audioFrames']>=4800 and s,'No parent microphone samples')
        assert value['tracks']=={'audio':'live'} and mic_path(shell)=='Main Mic'
        assert 'RUNNING' in shell('cat /proc/asound/card0/pcm1c/sub0/status')
        return value['audioFrames']
    def parent_advances(before):
        wait(lambda:state()['audioFrames']>=before+3072,'Child operation stopped parent microphone')
        audio()
    def camera():
        value=wait(lambda:(s:=state(True)) and s['videoFrames']>=5 and s,'No child camera frames')
        assert value['tracks']=={'video':'live'} and value['dimensions']=={'width':960,'height':720},value
        return value['videoFrames']
    def camera_closed():
        return capture_camera_closed(shell)
    def child_ready():
        value=read()
        if not value or not value.get('child'):return None
        assert value['origin']=='http://127.0.0.1:49153' and value['secure']
        assert value['child']['origin']=='http://localhost:49153' and value['child']['secure']
        assert value['token']==value['child']['token'] and value['child']['requests']==[]
        # A new OOPIF may publish before its initial 300px view is resized.
        # Wait for the real child acknowledgement, not a stale button rectangle.
        if value['child']['viewport']!={'width':value['frame']['width'],'height':value['frame']['height']}:return None
        if any('pending' in owner.get('permissions',{}).values() for owner in (value,value['child'])):return None
        return value
    def permissions(parent_microphone,child_camera):
        expected_parent={'microphone':parent_microphone,'camera':'prompt'}
        expected_child={'microphone':'prompt','camera':child_camera}
        value=wait(lambda:(s:=read()) and s.get('permissions')==expected_parent and s.get('child') and
            s['child'].get('permissions')==expected_child and s,'Native permission observers did not settle independently')
        snapshot=validate_permission_snapshot(value,parent_microphone,child_camera)
        result.setdefault('permission_observations',[]).append(snapshot)
        return snapshot
    def oopif(token):
        browser=Client(get_json(endpoint+'/json/version')['webSocketDebuggerUrl'])
        try:rows=browser.call('Target.getTargets')['targetInfos']
        finally:browser.close()
        found=[row for row in rows if row['type']=='iframe' and
            row['url']=='http://localhost:49153/capture-frame.html?child=1&token='+token]
        assert len(found)==1,'Cross-site capture must run in an actual OOPIF'
        return found[0]
    try:
        initial=wait(child_ready,'No secure cross-site capture page')
        result['initial_oopif']=oopif(initial['token'])['targetId']
        assert not state()['requests'] and not state(True)['requests']
        initial_permissions=permissions('prompt','prompt')
        parent_events=initial_permission_events(initial_permissions['parent'])
        child_events=initial_permission_events(initial_permissions['child'])
        assert capture_sources_idle(shell),'Prior session retained a physical source'
        assert 'Pen capture consent opened' not in log()[log_offset:],'Autoload requested physical capture'
        request('audio');sample=audio()
        granted=permissions('granted','prompt')
        assert granted['parent']['events']==parent_events+[{'name':'microphone','state':'granted'}]
        assert granted['child']['events']==child_events
        request('audio',child=True,allow=False);parent_advances(sample)
        permissions('granted','prompt')
        result['steps'].append({'kind':'child-does-not-inherit-parent','parent_audio_frames':audio()})
        request('video',child=True);frames=camera();sample=audio()
        granted=permissions('granted','granted')
        assert granted['child']['events']==child_events+[{'name':'camera','state':'granted'}]
        control('frame')
        wait(lambda:not read()['frameAlive'],'Physical iframe removal failed')
        wait(camera_closed,'Removed OOPIF retained a camera descriptor')
        parent_advances(sample)
        result['steps'].append({'kind':'remove-live-child','child_video_frames':frames,'parent_audio_frames':audio()})
        control('frame');fresh=wait(child_ready,'Recreated child not ready')
        assert fresh['token']!=initial['token']
        result['recreated_oopif']=oopif(fresh['token'])['targetId']
        recreated=permissions('granted','prompt')
        child_events=initial_permission_events(recreated['child'])
        sample=audio();request('video',child=True,allow=False);parent_advances(sample)
        assert camera_closed(),'Denied new child reopened the camera'
        permissions('granted','prompt')
        result['steps'].append({'kind':'recreated-child-needs-consent','parent_audio_frames':audio()})
        request('video',child=True);frames=camera()
        permissions('granted','granted')
        rows=re.findall(r'Pen capture indicator started=1 bounds=([\d,]+) mask=3',log());assert rows
        x,y,w,h=map(int,rows[-1].split(','));tap(x+w/2,y+h/2)
        wait(lambda:state()['tracks']=={'audio':'ended'} and state(True)['tracks']=={'video':'ended'},
            'Native Stop did not revoke independent document tracks')
        wait(camera_closed,'Native Stop retained the child camera')
        wait(lambda:shell('cat /proc/asound/card0/pcm1c/sub0/status').strip()=='closed' and mic_path(shell)=='MIC OFF',
            'Native Stop retained the parent microphone')
        revoked=permissions('prompt','prompt')
        assert revoked['parent']['events']==parent_events+[{'name':'microphone','state':'granted'},{'name':'microphone','state':'prompt'}]
        assert revoked['child']['events']==child_events+[{'name':'camera','state':'granted'},{'name':'camera','state':'prompt'}]
        result['steps'].append({'kind':'native-stop-two-documents','child_video_frames':frames})
        # Fresh physical consent leaves independent sources for common Home cleanup.
        request('audio');audio();request('video',child=True);frames=camera()
        permissions('granted','granted')
        result['steps'].append({'kind':'pending-'+pending_stop,'parent_audio_frames':audio(),'child_video_frames':frames})
        result['accepted']=True
    finally:client.close()
