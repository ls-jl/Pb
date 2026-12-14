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
"""Bounded real camera tracks; count/close frames without recording or sending pixels."""
import re
import shlex
import time
from contextlib import contextmanager
from miniapp_rotation_trial import raw_point
from native_process_sample import stat_identity


@contextmanager
def owned_camera_format(shell, evidence,profile=None):
    from capture_trial_profile import capture_trial_profile
    profile=profile or capture_trial_profile('meb')
    node=profile.camera  # Explicit measured diagnostic node, never a production default.
    before=shell('timeout 5 v4l2-ctl -d '+node+' --get-fmt-video')
    assert re.search(r'Width/Height\s*:\s*'+str(profile.size[0])+'/'+str(profile.size[1])+r'\b',before) and "'NV12'" in before
    result={'node':node,'format_before':before,'fixed_format':True,'raw_images_saved':False,'restored':False}
    evidence['capture_camera_format']=result
    try:
        yield
    finally:
        assert not shell('pidof pen_browser weston browser-supervisor || true').strip()
        result['format_after']=shell('timeout 5 v4l2-ctl -d '+node+' --get-fmt-video')
        result['restored']=result['format_after']==before
        assert result['restored'],'Browser camera changed the firmware output format'


def crash_camera_service(shell,runtime,session,node='/dev/video30'):
    assert node in ('/dev/video30','/dev/video23'),'Unmeasured camera source'
    candidates=[];browser_group=None
    for pid in shell('pidof pen_browser').split():
        assert pid.isdecimal() and int(pid)>1
        if shell('readlink /proc/'+pid+'/exe').strip()!=runtime+'/pen_browser':continue
        command=shell("tr '\\000' ' ' < /proc/"+pid+'/cmdline').split()
        raw=shell('cat /proc/'+pid+'/stat');group=raw[raw.rfind(')')+2:].split()[2]
        if not any(arg.startswith('--type=') for arg in command):
            assert '--pen-session='+session in command and browser_group is None
            browser_group=group
        elif '--utility-sub-type=video_capture.mojom.VideoCaptureService' in command:
            assert '--pen-camera-current-format='+node in command
            candidates.append((pid,stat_identity(raw)['birth'],group))
    assert browser_group and len(candidates)==1,'Ambiguous camera utility ownership'
    pid,birth,group=candidates[0]
    assert group==browser_group,'Camera utility not in the owned browser group'
    descriptors=shell('for f in /proc/'+pid+'/fd/*; do readlink "$f"; done').splitlines()
    assert node in descriptors,'No real camera descriptor in the scoped utility'
    assert stat_identity(shell('cat /proc/'+pid+'/stat'))['birth']==birth
    assert shell('readlink /proc/'+pid+'/exe').strip()==runtime+'/pen_browser'
    shell('kill -KILL '+pid)
    return {'pid':pid,'birth':birth,'group':group,'actual_camera_fd':True,'scoped_camera_switch':True}


def run_capture_camera_checks(endpoint,shell,inject,work,runtime,session,evidence):
    from cdp_client import Client,get_json
    target=next(p for p in get_json(endpoint+'/json/list') if p['type']=='page')
    client=Client(target['webSocketDebuggerUrl'])
    result={'steps':[],'accepted':False,'raw_images_saved':False,'pixel_transmission':False}
    evidence['capture_camera']=result
    def read():return client.call('Runtime.evaluate',{'expression':'window.captureCameraProbe?.()','returnByValue':True})['result'].get('value')
    def log():return shell('cat '+shlex.quote(work+'/chromium.log'))
    def wait(check,label,seconds=6):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            value=check()
            if value:return value
            time.sleep(.05)
        result['failure_state']=read()
        raise AssertionError(label)
    def tap(x,y):
        x,y=raw_point(x,y,960,266,270,(113,378,0,960));inject(f'tap {x} {y}')
    def start(allow):
        wait(lambda:read(),'Camera fixture not ready')
        count=len(read()['requests']);offset=len(log());r=read()['control']
        tap(r['x']+r['width']/2,44+r['y']+r['height']/2)
        def geometry():
            rows=re.findall(r'Pen capture consent layout id=(\d+) allow=([\d,]+) deny=([\d,]+)',log()[offset:])
            return rows[-1] if rows else None
        row=wait(geometry,'No fresh native camera consent')
        rect=tuple(map(int,row[1 if allow else 2].split(',')))
        tap(rect[0]+rect[2]/2,rect[1]+rect[3]/2)
        def terminal():
            state=read()
            return state if len(state['requests'])==count+1 and state['requests'][-1]['outcome']!='pending' else None
        state=wait(terminal,'Native camera request did not finish')
        assert state['autoStopped']==0 and state['requests'][-1]['outcome']==('live' if allow else 'denied'),state
        if allow:
            assert 'Pen capture permission result granted=1 mask=2' in log()[offset:]
            assert 'Pen capture camera access result=0 fixed_format=1' in log()[offset:]
        return state
    def live():
        state=wait(lambda:(s:=read()) and s['frames']>=5 and s,'No actual browser camera frames')
        assert state['tracks']==[{'kind':'video','state':'live'}] and not state['autoStopped'],state
        assert state['settings']['width']==960 and state['settings']['height']==720,state
        assert state['frame']['width']==960 and state['frame']['height']==720,state
        assert 'V4L2 native capture queue=9 planes=1 size=960x720 fixed_format=1' in log()
        return {'frames':state['frames'],'settings':state['settings'],'frame':state['frame']}
    def ended():
        state=read()
        if state['tracks']==[{'kind':'video','state':'ended'}]:
            assert not state['autoStopped'],'Guard timeout is not native Stop acceptance'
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
        start(False)
        count=len(read()['requests']);offset=len(log())
        client.call('Runtime.evaluate',{'expression':'void window.retryCaptureNoGesture()','returnByValue':True})
        wait(lambda:len(read()['requests'])==count+1 and read()['requests'][-1]['outcome']=='denied','Ungestured camera request stalled')
        assert 'Pen capture consent opened' not in log()[offset:]
        start(True);sample=live()
        rows=re.findall(r'Pen capture indicator started=1 bounds=([\d,]+)',log());assert rows
        x,y,w,h=tuple(map(int,rows[-1].split(',')));tap(x+w/2,y+h/2)
        wait(ended,'Native Stop did not end the camera track')
        result['steps'].append({'kind':'native-stop','sample':sample})
        # Stop explicitly revokes the document grant; no silent reopening.
        start(True);sample=live();offset=len(log());center(True);opened=True
        wait(ended,'Control center did not revoke the camera track')
        assert 'Pen capture host authority lost' in log()[offset:]
        result['steps'].append({'kind':'control-center','sample':sample})
        center(False);opened=False;time.sleep(.7)
        client.call('Page.reload',{})
        wait(lambda:(s:=read()) and not s['requests'] and s,'New camera document not ready')
        start(True);sample=live()
        owner=crash_camera_service(shell,runtime,session)
        wait(ended,'Owned camera utility loss did not end the video track')
        result['steps'].append({'kind':'camera-service-loss','sample':sample,'owner':owner})
        client.call('Page.reload',{})
        wait(lambda:(s:=read()) and not s['requests'] and s,'Post-loss camera document not ready')
        start(True);result['steps'].append({'kind':'pending-home','sample':live()})
        result['accepted']=True
    finally:
        if opened:center(False)
        client.close()
