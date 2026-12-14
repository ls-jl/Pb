# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Real combined streams and per-device native ownership, without media retention."""
import re
import shlex
import time
from miniapp_rotation_trial import raw_point
from native_capture_audio_checks import mic_path
from native_capture_camera_checks import crash_camera_service


def control_center_command(profile,opened):
    """Measured framework gestures; ALSA card numbering is not display geometry."""
    from capture_trial_profile import capture_trial_profile
    names={'MEA2300009007113':'y02','7G12000010905426':'y07','MEB0400008900794':'meb'}
    assert profile.serial in names,'No measured injected control-center gesture'
    measured=capture_trial_profile(names[profile.serial])
    assert (profile.screen,profile.crop,profile.touch_offsets)==(measured.screen,measured.crop,measured.touch_offsets)
    if names[profile.serial]=='meb':
        return 'drag 114 480 304 480 12 500' if opened else 'drag 376 480 114 480 12 500'
    if names[profile.serial]=='y02':
        points=((468,1),(468,190)) if opened else ((468,278),(468,100))
        steps=12
    else:
        points=((284,5),(284,430)) if opened else ((284,1208),(284,400))
        steps=32
    numbers=[n for point in points for n in raw_point(*point,*profile.screen,profile.crop)]
    return ('drag' if names[profile.serial]=='y02' else 'swipe')+' '+' '.join(map(str,numbers))+f' {steps} 500'


def run_capture_av_checks(endpoint,shell,inject,work,runtime,session,evidence,profile=None,*,system_inject=None,before_home=None):
    from cdp_client import Client,get_json
    from capture_trial_profile import capture_trial_profile
    profile=profile or capture_trial_profile('meb')
    target=next(page for page in get_json(endpoint+'/json/list') if page['type']=='page')
    client=Client(target['webSocketDebuggerUrl'])
    result={'steps':[],'accepted':False,'raw_media_saved':False,'media_transmission':False}
    evidence['capture_av']=result
    def read():return client.call('Runtime.evaluate',{'expression':'window.captureAVProbe?.()','returnByValue':True})['result'].get('value')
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
        x,y=raw_point(x,y,*profile.screen,profile.crop);inject(f'tap {x} {y}')
    def control(name):
        rect=read()['controls'][name];tap(rect['x']+rect['width']/2,profile.inset+rect['y']+rect['height']/2)
    def configure():
        wait(lambda:read(),'No AV fixture')
        configured=client.call('Runtime.evaluate',{'expression':f'window.configureCaptureAV({profile.size[0]},{profile.size[1]})','returnByValue':True})
        assert configured['result'].get('value') is True,'Fixture rejected measured camera dimensions'
    def start(allow):
        wait(lambda:read(),'No AV fixture')
        count=len(read()['requests']);offset=len(log());control('start')
        def geometry():
            rows=re.findall(r'Pen capture consent layout id=(\d+) allow=([\d,]+) deny=([\d,]+)',log()[offset:])
            return rows[-1] if rows else None
        row=wait(geometry,'No native joint AV prompt')
        assert re.findall(r'Pen capture consent opened id=\d+ audio=1 video=1',log()[offset:])
        rect=tuple(map(int,row[1 if allow else 2].split(',')));tap(rect[0]+rect[2]/2,rect[1]+rect[3]/2)
        def terminal():
            value=read()
            return value if len(value['requests'])==count+1 and value['requests'][-1]['outcome']!='pending' else None
        state=wait(terminal,'AV request did not settle')
        assert not state['autoStopped'] and state['requests'][-1]['outcome']==('live' if allow else 'denied'),state
        if allow:
            assert 'Pen capture permission result granted=1 mask=3' in log()[offset:]
            assert re.search(r'Pen capture route acquired id=\d+ mask=3',log()[offset:])
        return state
    def live():
        state=wait(lambda:(s:=read()) and s['audioFrames']>=4800 and s['videoFrames']>=5 and s,'No simultaneous real AV callbacks')
        assert state['tracks']=={'audio':'live','video':'live'} and not state['autoStopped'],state
        assert state['settings']['audio']=={'sampleRate':48000,'channelCount':2},state
        assert (state['settings']['video']['width'],state['settings']['video']['height'])==profile.size,state
        assert state['frame']==dict(zip(('width','height'),profile.size)) and mic_path(shell,profile.card)=='Main Mic',state
        assert 'RUNNING' in shell('cat '+profile.status)
        return {'audioFrames':state['audioFrames'],'videoFrames':state['videoFrames'],'settings':state['settings']}
    def tracks(audio,video):
        state=read()
        if state['tracks']=={'audio':audio,'video':video}:
            assert not state['autoStopped'],'Emergency guard is not native ownership acceptance'
            return state
        return None
    def route_off():
        wait(lambda:shell('cat '+profile.status).strip()=='closed','Capture PCM remained open')
        wait(lambda:mic_path(shell,profile.card)=='MIC OFF','Native mic route remained active')
    def stop_native(mask):
        rows=re.findall(r'Pen capture indicator started=1 bounds=([\d,]+) mask='+str(mask),log());assert rows
        x,y,w,h=tuple(map(int,rows[-1].split(',')));tap(x+w/2,y+h/2)
        wait(lambda:tracks('ended','ended'),'Native Stop did not stop every remaining device')
        route_off()
    def center(opened):
        if system_inject is not None:
            system_inject(control_center_command(profile,opened))
            return
        if profile.serial in ('MEA2300009007113','7G12000010905426'):
            inject(control_center_command(profile,opened))
            return
        assert profile.serial=='MEB0400008900794','Unknown framework control-center geometry'
        points=(114,144,184,224,264,304) if opened else (376,350,304,254,204,154,114)
        try:
            shell(f'send_event touch press {points[0]} 480')
            for x in points[1:]:time.sleep(.04);shell(f'send_event touch slip {x} 480')
        finally:shell('send_event touch release')
    opened=False
    try:
        configure()
        start(False);count=len(read()['requests']);offset=len(log())
        client.call('Runtime.evaluate',{'expression':'void window.retryAVNoGesture()','returnByValue':True})
        wait(lambda:len(read()['requests'])==count+1 and read()['requests'][-1]['outcome']=='denied','Ungestured AV was admitted or stalled')
        assert 'Pen capture consent opened' not in log()[offset:]
        for closed,remaining,mask in (('audio','video',2),('video','audio',1)):
            start(True);sample=live();offset=len(log());control(closed)
            expected={'audio':'live','video':'live'};expected[closed]='ended'
            wait(lambda:tracks(**expected),'Manual track stop did not take effect')
            wait(lambda:re.search(r'Pen capture device closed id=\d+ mask='+str(1 if closed=='audio' else 2)+r' remaining='+str(mask),log()[offset:]),
                'Per-device native state did not retain the other track')
            before=read()[remaining+'Frames']
            wait(lambda:read()[remaining+'Frames']>=before+(3 if remaining=='video' else 3072),'Remaining AV device stopped producing data')
            if closed=='audio':route_off()
            else:assert mic_path(shell,profile.card)=='Main Mic'
            stop_native(mask)
            result['steps'].append({'kind':'manual-stop-'+closed,'sample':sample,'remaining_verified':remaining})
        start(True);sample=live();stop_native(3)
        result['steps'].append({'kind':'native-stop-both','sample':sample})
        start(True);sample=live();center(True);opened=True
        wait(lambda:tracks('ended','ended'),'Control center did not revoke both devices');route_off()
        result['steps'].append({'kind':'control-center','sample':sample})
        center(False);opened=False;time.sleep(.7)
        for failed in ('video','audio'):
            client.call('Page.reload',{})
            wait(lambda:(s:=read()) and not s['requests'] and s,'Fresh AV document not ready')
            configure()
            start(True);sample=live()
            if failed=='video':
                owner=crash_camera_service(shell,runtime,session,profile.camera)
            else:
                status=shell('cat '+profile.status);pid=re.search(r'owner_pid\s*:\s*(\d+)',status)[1]
                executable=shell('readlink /proc/'+pid+'/exe').strip()
                assert executable==runtime+'/pen_browser'
                assert '--utility-sub-type=audio.mojom.AudioService' in shell("tr '\\000' ' ' < /proc/"+pid+'/cmdline')
                birth=shell("awk '{print $22}' /proc/"+pid+'/stat').strip()
                assert shell("awk '{print $22}' /proc/"+pid+'/stat').strip()==birth
                assert shell('readlink /proc/'+pid+'/exe').strip()==executable
                shell('kill -KILL '+pid);owner={'pid':pid,'birth':birth}
            expected={'audio':'live','video':'live'};expected[failed]='ended'
            wait(lambda:tracks(**expected),'Service failure lost or hid the remaining device')
            remaining='audio' if failed=='video' else 'video';before=read()[remaining+'Frames']
            wait(lambda:read()[remaining+'Frames']>=before+(3072 if remaining=='audio' else 3),'Surviving device stopped after peer service loss')
            if failed=='audio':route_off()
            else:assert mic_path(shell,profile.card)=='Main Mic'
            stop_native(1 if failed=='video' else 2)
            result['steps'].append({'kind':failed+'-service-loss','sample':sample,'owner':owner})
        if before_home is not None:before_home()
        client.call('Page.reload',{})
        wait(lambda:(s:=read()) and not s['requests'] and s,'Final AV document not ready')
        configure()
        start(True);result['steps'].append({'kind':'pending-home','sample':live()})
        result['accepted']=True
    finally:
        if opened:center(False)
        client.close()
