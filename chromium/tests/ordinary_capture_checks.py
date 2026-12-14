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
"""Observe a real ordinary page through normal title persistence, never CDP."""
import json
import re
import shlex
import time
import math
from native_capture_audio_checks import mic_path
from native_process_sample import stat_identity


def ordinary_browser_owner(shell,runtime,session):
    browser=None
    for candidate in shell('pidof pen_browser').split():
        if shell('readlink /proc/'+candidate+'/exe')!=runtime+'/pen_browser':continue
        command=shell("tr '\\000' ' ' < /proc/"+candidate+'/cmdline')
        if '--type=' not in command:
            assert browser is None and '--pen-session='+session in command
            assert '--pen-capture-source=system' in command
            raw=shell('cat /proc/'+candidate+'/stat')
            browser={'pid':candidate,'birth':stat_identity(raw)['birth'],'group':raw[raw.rfind(')')+2:].split()[2]}
    assert browser,'No owned ordinary browser'
    return browser


def ordinary_audio_owner(shell,runtime,browser,profile=None):
    from capture_trial_profile import capture_trial_profile
    profile=profile or capture_trial_profile('meb')
    assert mic_path(shell,profile.card)=='Main Mic'
    raw=shell('cat '+profile.status)
    pid=re.search(r'owner_pid\s*:\s*(\d+)',raw)
    assert pid and 'RUNNING' in raw,raw
    pid=pid[1];identity=stat_identity(shell('cat /proc/'+pid+'/stat'))
    assert shell('readlink /proc/'+pid+'/exe')==runtime+'/pen_browser'
    command=shell("tr '\\000' ' ' < /proc/"+pid+'/cmdline')
    assert '--utility-sub-type=audio.mojom.AudioService' in command.split() and '--alsa-input-device='+profile.endpoint in command.split()
    raw=shell('cat /proc/'+pid+'/stat')
    assert stat_identity(raw)['birth']==identity['birth'] and raw[raw.rfind(')')+2:].split()[2]==browser['group']
    assert stat_identity(shell('cat /proc/'+browser['pid']+'/stat'))['birth']==browser['birth']
    return {'pid':pid,'birth':identity['birth']}


def ordinary_camera_owner(shell,runtime,browser):
    cameras=[]
    for candidate in shell('pidof pen_browser').split():
        if shell('readlink /proc/'+candidate+'/exe')!=runtime+'/pen_browser':continue
        command=shell("tr '\\000' ' ' < /proc/"+candidate+'/cmdline')
        if '--utility-sub-type=video_capture.mojom.VideoCaptureService' not in command:continue
        assert '--pen-camera-current-format=/dev/video30' in command
        raw=shell('cat /proc/'+candidate+'/stat');before=stat_identity(raw)
        assert raw[raw.rfind(')')+2:].split()[2]==browser['group']
        descriptors=shell('for f in /proc/'+candidate+'/fd/*; do readlink "$f" 2>/dev/null || true; done').splitlines()
        assert '/dev/video30' in descriptors,'No native camera FD during actual page frames'
        assert stat_identity(shell('cat /proc/'+candidate+'/stat'))['birth']==before['birth']
        cameras.append({'pid':candidate,'birth':before['birth']})
    assert len(cameras)==1,'Ambiguous camera utility ownership'
    return cameras[0]


def run_ordinary_capture(shell,inject,work,runtime,session,token,geometry,trial):
    q=shlex.quote
    result={'completed':False,'no_cdp':True,'no_capture_endpoint':True,
        'observation':'ordinary active-tab title persisted by production BrowserStore',
        'raw_media_saved':False,'media_transmitted':False,'steps':[]}
    trial['capture']=result
    last_sequence=0
    browser=ordinary_browser_owner(shell,runtime,session)
    def log():return shell('cat '+q(work+'/chromium.log'))
    def read():
        nonlocal last_sequence
        title=shell('sqlite3 -readonly -cmd '+q('.timeout 500')+' '+q(work+'/chromium/browser.sqlite3')+' '+
            q('SELECT title FROM tabs WHERE profile_id=1 AND active=1;'))
        if not title.startswith('PENCAP1:'):return None
        state=json.loads(title[8:])
        assert type(state['v']) is int and state['v']==1 and state['s']==token,'Foreign fixture observation'
        assert type(state['n']) is int and max(1,last_sequence)<=state['n']<=32,'Stale/out-of-order title observation'
        last_sequence=state['n']
        assert state['p'] in ('ready','denied','live','ended','error')
        assert all(type(state[key]) is int and 0<=state[key]<=10000000 for key in ('a','f','w','h'))
        assert isinstance(state['view'],list) and len(state['view'])==2 and all(type(v) is int and 0<v<=10000 for v in state['view'])
        button=state['button']
        assert isinstance(button,list) and len(button)==4 and all(type(v) in (int,float) and math.isfinite(v) for v in button)
        x,y,w,h=button
        assert 0<=x<x+w<=state['view'][0] and 0<=y<y+h<=state['view'][1],'Fixture button is outside the page'
        assert state['p']!='error',state
        return state
    def wait(test,label,seconds=8):
        deadline=time.monotonic()+seconds
        while time.monotonic()<deadline:
            value=test()
            if value:return value
            time.sleep(.1)
        result['failure_state']=read()
        raise AssertionError(label)
    def state_is(phase,after=0):
        state=read()
        return state if state and state['p']==phase and state['n']>after else None
    def route_off():
        wait(lambda:shell('cat /proc/asound/card0/pcm1c/sub0/status')=='closed','Capture PCM not released')
        wait(lambda:mic_path(shell)=='MIC OFF','Microphone route not released')
    def request(allow):
        before=read();offset=len(log());x,y,w,h=before['button']
        inject(x+w/2,geometry['toolbar']+y+h/2)
        wait(lambda:'Pen capture consent opened' in log()[offset:],'No native ordinary capture prompt')
        x,y,width,height=geometry['allow' if allow else 'deny'];inject(x+width/2,y+height/2)
        state=wait(lambda:state_is('live' if allow else 'denied',before['n']),'No ordinary capture result')
        assert state['t'] is True and state['g'] is True,state
        if not allow:
            assert state['r'] is True and state['e']=='NotAllowedError' and not state['a'] and not state['f'],state
            assert log()[offset:].count('Pen capture consent opened')==1,'Ungestured retry reopened native prompt'
            assert 'Pen capture permission result granted=1' not in log()[offset:]
            route_off();return state
        assert state['a']>=4800 and state['f']>=5 and 0<state['w']<=960 and 0<state['h']<=720,state
        assert 'Pen capture permission result granted=1 mask=3' in log()[offset:]
        state['native_pcm_owner']=ordinary_audio_owner(shell,runtime,browser)
        state['native_camera_owner']=ordinary_camera_owner(shell,runtime,browser)
        return state
    def ready_page():
        value=state_is('ready')
        return value if value and value['view']==[geometry['panel'][0],geometry['panel'][1]-geometry['toolbar']] else None
    ready=wait(ready_page,'Ordinary capture page title/viewport was not persisted')
    result['viewport']=ready['view'];result['panel']=geometry['panel']
    assert not ready['a'] and not ready['f'];route_off()
    assert 'Pen capture discovery: supported=1 audio=1 camera=1 ambiguous_audio=0 ambiguous_camera=0' in log()
    for name in ('capture-audio-device','capture-camera-device','capture-consent-probe','capture-endpoint'):
        assert shell('test ! -e '+q(work+'/'+name)+' && echo absent')=='absent'
    result['steps'].append({'kind':'denied-and-retry','state':request(False)})
    state=request(True);result['steps'].append({'kind':'allowed','state':state})
    # The real badge consumes this point; the page has no stop control there.
    inject(geometry['panel'][0]-24,geometry['panel'][1]-50)
    result['steps'].append({'kind':'native-stop','state':wait(lambda:state_is('ended',state['n']),'Native badge did not end ordinary tracks')})
    route_off()
    state=request(True);opened=False
    try:
        points=(114,144,184,224,264,304)
        try:
            shell(f'send_event touch press {points[0]} 480')
            for x in points[1:]:time.sleep(.04);shell(f'send_event touch slip {x} 480')
        finally:shell('send_event touch release')
        opened=True
        result['steps'].append({'kind':'control-center','state':wait(lambda:state_is('ended',state['n']),'Control center did not revoke ordinary tracks')})
        route_off()
    finally:
        if opened:
            try:
                shell('send_event touch press 376 480')
                for x in (350,304,254,204,154,114):time.sleep(.04);shell(f'send_event touch slip {x} 480')
            finally:shell('send_event touch release')
    time.sleep(.7)
    result['steps'].append({'kind':'pending-home','state':request(True)})
    result['completed']=True
