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
"""Bounded loopback input and optional AV checks with an isolated browser Profile."""
import argparse
import base64
import hashlib
import json
import re
import shlex
import subprocess
import tempfile
import time
import zipfile
from pathlib import Path
from cdp_client import Client, get_json

from installed_launcher_smoke import (APP_ID, PKG, SERIAL_PROFILES, capture_trial_profile,
    browser_geometry, checked_shell, decode_renderer, digest, permission_address_point, permission_button_point,
    preserving_test_home, raw_point, toolbar_touch_point, verify_launch_archive)
from miniapp_rotation_trial import rotation_option_point

PAGE = """<meta name="viewport" content="width=device-width, initial-scale=1">
<style>*{touch-action:none}body{background:#246;color:white;height:95vh}</style>Touch counter
<script>const c=window.penCounts=[0,0,0,0,0,0];for(const [i,t] of ['touchstart','touchmove','touchend','touchcancel','click'].entries())
addEventListener(t,e=>{if(e.isTrusted){c[i]++;c[5]=Math.max(c[5],e.touches?.length||0)}},{capture:true,passive:true});
</script>"""


def wait(fn, label, seconds=15):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        value=fn()
        if value:return value
        time.sleep(.1)
    raise AssertionError(label)


def run(args):
    q=shlex.quote
    for path in (args.lab,args.ordinary):
        verify_launch_archive(path,json.loads((path.parent/'package-receipt.json').read_text()))
    def install_space(path):
        with zipfile.ZipFile(path) as z:
            return path.stat().st_size+sum(i.file_size for i in z.infolist())+128*1024**2
    with zipfile.ZipFile(args.lab) as z:
        props=json.loads(z.read('manifest.json'))['props']
        assert props['browser_diagnostic_data_tag']=='lab-focus-lease' and props['browser_test_url']=='http://127.0.0.1:49180/'
        assert 15<=props['browser_diagnostic_timeout_seconds']<=180
    with zipfile.ZipFile(args.ordinary) as z:
        manifest=z.read('manifest.json')
        assert not json.loads(manifest)['props']['browser_diagnostics']
    def adb(*cmd):
        return subprocess.check_output(['adb','-s',args.serial,*map(str,cmd)],timeout=180,text=True).replace('\r','')
    def shell(cmd):
        return checked_shell(cmd,lambda s:adb('shell',s)).strip()
    stopped=lambda:not shell('pidof pen_browser weston browser-supervisor wpe-drm-minimal || true')
    assert shell('uname -m')=='aarch64' and stopped()
    ordinary=json.loads((args.proof/'result.json').read_text())
    assert ordinary['serial']==args.serial and ordinary['outcome']=='passed' and ordinary['archive_sha256']==digest(args.ordinary)
    slot=ordinary['installed_slot']
    assert slot in (PKG+'/a',PKG+'/b') and shell('sha256sum '+slot+'/manifest.json').split()[0]==hashlib.sha256(manifest).hexdigest()
    home=preserving_test_home(json.loads(shell('cat /etc/miniapp/resources/local_packages.json')),json.loads(manifest))
    cfg=json.loads(shell('cat /etc/miniapp/resources/cfg.json'))
    profile=capture_trial_profile(SERIAL_PROFILES[args.serial])
    profile.validate(args.serial,cfg['screen'])
    w,h,r=profile.screen
    node=cfg['device']['tp']
    power='/sys/class/backlight/'+('dcs-backlight' if r==180 else 'backlight')+'/bl_power'
    before=shell('cat '+power)
    assert before in ('0','4')
    work=PKG+'/data/browser/chromium-lab-focus-lease'
    assert shell('test ! -e '+work+' && echo fresh')=='fresh'
    free=int(shell('df -Pk /userdisk').splitlines()[-1].split()[3])*1024
    assert free>max(install_space(args.lab),install_space(args.ordinary))
    boot=shell('cat /proc/sys/kernel/random/boot_id');modules=shell('cat /proc/modules')
    remote=shell('mktemp -d /userdisk/pen-focus.XXXXXX')
    assert re.fullmatch('/userdisk/pen-focus[.][A-Za-z0-9]+',remote)
    restoring=woke=False
    client=port=None
    result={'serial':args.serial,'lab_sha256':digest(args.lab),'ordinary_sha256':ordinary['archive_sha256']}
    def install(name):
        assert stopped()
        path=getattr(args,name)
        assert int(shell('df -Pk /userdisk').splitlines()[-1].split()[3])*1024>install_space(path)
        amr=remote+'/install.amr'
        try:
            adb('push',path,amr)
            assert shell('sha256sum '+amr).split()[0]==digest(path) and stopped()
            assert json.loads(shell('miniapp_cli install '+amr).splitlines()[-1])['ret']==0
        finally:
            shell('rm -f '+amr)
    def touch(kind,*pts):
        base=remote+'/touch '+q(node)
        assert json.loads(shell(base+' info'))['active_contacts']==0
        coords=' '.join(str(n) for pt in pts for n in raw_point(*pt,w,h,r,profile.crop))
        shell(base+' '+kind+' '+coords+(' 24 450' if kind=='swipe' else ' 12 500' if kind=='drag' else ''))
    def reason():
        raw=shell('od -An -tu4 -j40 -N4 '+work+'/touch-lease 2>/dev/null || true')
        return int(raw) if raw.isdecimal() else -1
    def log():
        return shell('tail -c 65536 '+q(work+'/chromium.log'))
    def presented_renderer(session):
        raw=shell('od -An -tx1 -v '+q(work+'/browser-renderer')+' 2>/dev/null || true')
        if not raw:return None
        value=decode_renderer(bytes.fromhex(raw))
        if value['session']!=session or value['status']=='busy':return None
        bpid=str(value['browser_pid'])
        assert shell('readlink /proc/'+bpid+'/exe').endswith('/assets/browser-runtime/pen_browser')
        return value
    def chrome_button(index):
        if w<h:return (w*(index+.5)/5,59)
        span=min(w//12,80)
        return toolbar_touch_point(w-(5-index)*span+2,4,span-4,36,w,h)
    def open_panel(index,panel):
        count=log().count(f'Pen panel={panel} epoch=')
        touch('tap',chrome_button(index))
        try:wait(lambda:log().count(f'Pen panel={panel} epoch=')>count,f'Panel {panel} did not open',3)
        except AssertionError:
            # On a rotated viewport the button's outside edge can coincide
            # with the system gesture strip in physical panel coordinates.
            x,y=chrome_button(index)
            touch('tap',(x-12,y+4))
            wait(lambda:log().count(f'Pen panel={panel} epoch=')>count,f'Panel {panel} did not open',5)
    def native_chrome():
        open_panel(2,1);touch('tap',chrome_button(4))
        wait(lambda:'Pen panel=2 epoch=' in log(),'Opening the menu did not replace Tabs')
        touch('tap',chrome_button(4))
        count=log().count('Pen keyboard open backend=local id=')
        touch('tap',permission_address_point(log(),w,h))
        wait(lambda:log().count('Pen keyboard open backend=local id=')>count,'Keyboard did not open')
        from installed_local_keyboard_checks import keyboard_preference
        pref=keyboard_preference(adb,shell,work)
        with tempfile.TemporaryDirectory() as temp:
            geom=Path(temp)/'keyboard-geometry'
            subprocess.run(['c++','-std=c++17','-O2','-DPEN_REFERENCE_LAYOUT','-Ichromium/embedder',
                'chromium/tests/local_keyboard_geometry_dump.cc','-o',geom],check=True,timeout=30)
            g=json.loads(subprocess.check_output([geom,*map(str,(w,h,1,0,0,0,0,int(pref['portrait'])))]))
        x,y,width,height=g['finish'][0];x+=width/2;y+=height/2
        a,b,c,d,e,f=g['affine']
        touch('tap',(a*x+c*y+e,b*x+d*y+f))
        wait(lambda:'status=cancelled reason=local_cancel' in log(),'Keyboard did not cancel')
        touch('tap',permission_button_point(log(),w,h))
        wait(lambda:'Pen panel=21 epoch=' in log(),'Site permissions did not open')
        touch('tap',chrome_button(4))
        return ['tabs','overflow','local-keyboard-open-cancel','site-permissions']
    try:
        for name,path in [('touch',args.proof/'touch'),('wake',args.proof/'wake')]:
            adb('push',path,remote+'/'+name)
            assert shell('sha256sum '+remote+'/'+name).split()[0]==digest(path)
        shell('chmod 700 '+remote+'/touch '+remote+'/wake')
        restoring=True;install('lab')
        if before=='4':
            woke=True;shell(remote+'/wake /dev/input/by-path/rk805-pwrkey '+power)
        shell('miniapp_cli start '+APP_ID+' frame')
        wait(lambda:reason() in (11,13),'No current touch lease',35)
        session=shell('cat '+q(work+'/browser-session'))
        evidence=wait(lambda:presented_renderer(session),'No presented renderer evidence',15)
        result['renderer']=evidence['status']
        if args.expect_renderer=='gpu':assert result['renderer'] in ('gpu','gpu-mali'),result['renderer']
        elif args.expect_renderer:assert result['renderer']==args.expect_renderer,result['renderer']
        port=adb('forward','tcp:0','tcp:9222').strip()
        assert re.fullmatch(r'[1-9][0-9]{0,4}',port)
        targets=get_json('http://127.0.0.1:'+port+'/json/list')
        pages=[p for p in targets if p['type']=='page']
        assert len(pages)==1 and pages[0]['url']=='http://127.0.0.1:49180/', 'Unexpected target; never modify user pages'
        client=Client(pages[0]['webSocketDebuggerUrl'])
        frame=client.call('Page.getFrameTree')['frameTree']['frame']['id']
        client.call('Page.setDocumentContent',dict(frameId=frame,html=PAGE))
        def counts():
            return client.call('Runtime.evaluate',dict(expression='window.penCounts',returnByValue=True))['result']['value']
        assert counts()==[0]*6
        if args.expect_renderer=='gpu':
            result['webgl2']=client.call('Runtime.evaluate',dict(expression='''(() => {
              const canvas = document.createElement('canvas');
              canvas.width = canvas.height = 1;
              const gl = canvas.getContext('webgl2');
              if (!gl) return null;
              gl.clearColor(0, 1, 0, 1);
              gl.clear(gl.COLOR_BUFFER_BIT);
              const out = new Uint8Array(4);
              gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, out);
              const info = gl.getExtension('WEBGL_debug_renderer_info');
              return {rgba: [...out], error: gl.getError(),
                      renderer: info ? gl.getParameter(info.UNMASKED_RENDERER_WEBGL) : null};
            })()''',returnByValue=True))['result']['value']
            assert result['webgl2'] and result['webgl2']['rgba']==[0,255,0,255] and result['webgl2']['error']==0
        mid=(w//2,h//2)
        touch('tap',mid);wait(lambda:counts()[4]==1,'First page click missing')
        touch('swipe',mid,(w//2,h*3//4));wait(lambda:counts()[1]>0,'No page motion')
        touch('pair',mid,(w*2//3,h//2));wait(lambda:counts()[5]>=2,'No simultaneous page contacts')
        result['page_counts']=counts()
        if args.serial=='7G12000010905426':
            touch('swipe',(284,5),(284,430));wait(lambda:reason()==4,'No affirmative panel visibility')
            time.sleep(.5);covered=counts()
            touch('tap',(6,550));time.sleep(.4)
            assert reason()==4 and counts()==covered,'Covered page received input or panel closed'
            touch('swipe',(284,1208),(284,400));wait(lambda:reason()==11,'Panel did not close')
            assert counts()==covered,'Delayed input reached covered page'
            touch('tap',mid);wait(lambda:counts()[4]==covered[4]+1,'First post-panel tap missing')
            result['covered_counts']=covered;result['restored_counts']=counts()
        if args.media:
            sample=args.media.read_bytes()
            assert 0<len(sample)<=512*1024 and sample[4:8]==b'ftyp'
            av=PAGE+"""<button id="go" style="position:fixed;inset:30% 20%;z-index:2">Play</button>
<video id="video" style="width:100%;max-height:60vh"></video>
<script>const v=document.getElementById('video');window.penAv={frames:0};
function frame(){penAv.frames++;v.requestVideoFrameCallback(frame)}
document.getElementById('go').onclick=()=>{v.requestVideoFrameCallback(frame);
v.play().then(()=>penAv.play=true,e=>penAv.error=e.name)};
v.src="data:video/mp4;base64,"""+base64.b64encode(sample).decode('ascii')+'";</script>'
            client.call('Media.enable')
            client.call('Page.setDocumentContent',dict(frameId=frame,html=av))
            touch('tap',mid)
            def progress():
                v=client.call('Runtime.evaluate',dict(expression="""({
                  ...window.penAv,t:video.currentTime,width:video.videoWidth,
                  mediaError:video.error?.code||0,paused:video.paused
                })""",returnByValue=True))['result']['value']
                return v if v.get('play') and v['frames']>=45 and v['t']>=1.7 else None
            result['local_av']=wait(progress,'Local H.264/AAC did not continuously present',15)
            result['decoder']=[v['value'] for event in client.events
                  for v in event.get('params',{}).get('properties',[])
                  if v.get('name')=='kVideoDecoderName']
            result['video_hardware_decode']=any('PenMppVideoDecoder' in v for v in result['decoder'])
            playback=shell("for f in /proc/asound/card*/pcm*p/sub*/status; do "
                "if test -f \"$f\"; then grep -q '^state: RUNNING$' \"$f\" && printf '%s\\n' \"$f\"; fi; done; true")
            result['running_pcm']=playback.splitlines()
            media_log=log()
            result['firmware_alsa']='Pen audio backend: firmware ALSA with firmware PCM plugins' in media_log
            result['playback_failure']='Pen audio output: physical_open_failed' in media_log or 'Failure preparing stream' in media_log
            result['physical_audio_verified']=False
        if args.chrome:
            result['chrome']=native_chrome()
        if args.rotate:
            result['rotations']=[]
            for index,mode in enumerate(('rotate90','rotate180','rotate270','native'),1):
                before_session=shell('cat '+q(work+'/browser-session'))
                toolbar=80 if w<h else 44
                mw=w if w<h else w*2//3
                mx=w-mw
                mh=h-toolbar-(h//5 if w<h else 0)
                open_panel(4,2)
                time.sleep(.3)
                touch('drag',(mx+mw*.83,toolbar+mh*.4),(mx+mw*.26,toolbar+mh*.4))
                time.sleep(.35)
                columns=2 if w<h else 3
                touch('tap',(mx+mw/(2*columns),toolbar+(mh-20)/(2*(6//columns))))
                try:wait(lambda:'Pen panel=14 epoch=' in log(),'Rotation menu not reached',5)
                except AssertionError:
                    result['rotation_debug']=re.findall(r'Pen (?:panel=|overflow |permission toolbar|update UI)[^\n]+',log())[-20:]
                    raise
                point,scroll=rotation_option_point(index%4,w,h,toolbar)
                if scroll:touch('swipe',(w/2,toolbar+145),(w/2,toolbar+89))
                touch('tap',point)
                def ready():
                    session=shell('cat '+q(work+'/browser-session')+' 2>/dev/null || true')
                    return session if session and session!=before_session and session==shell(
                        'cat '+q(work+'/browser-ready')+' 2>/dev/null || true') else None
                session=wait(ready,'Rotation did not re-present',30)
                client.close();client=None
                targets=get_json('http://127.0.0.1:'+port+'/json/list')
                pages=[p for p in targets if p['type']=='page']
                assert len(pages)==1 and pages[0]['url']=='http://127.0.0.1:49180/'
                client=Client(pages[0]['webSocketDebuggerUrl'])
                frame=client.call('Page.getFrameTree')['frameTree']['frame']['id']
                client.call('Page.setDocumentContent',dict(frameId=frame,html=PAGE))
                evidence=wait(lambda:presented_renderer(session),'Rotated renderer evidence did not arrive')
                proc,bpid=str(evidence['supervisor_pid']),str(evidence['browser_pid'])
                geometry=browser_geometry(shell('cat /proc/'+bpid+'/cmdline'),
                    shell('cat /proc/'+proc+'/environ'),profile)
                assert geometry['mode']==mode
                w,h,r=geometry['width'],geometry['height'],geometry['touch_rotation']
                wait(lambda:reason() in (11,13),'Rotated touch not granted')
                touch('tap',(w//2,h//2))
                wait(lambda:counts()[4]==1,'Rotated page tap did not reach Chromium')
                result['rotations'].append(geometry)
        result['passed']=True
    except Exception as error:
        result.update(passed=False,error=str(error))
        failure=shell('cat '+q(work+'/browser-exit.json')+' 2>/dev/null || true')
        if failure:result['exit']=json.loads(failure)
        for filename,key in (('chromium.log','startup_debug'),('weston.log','weston_debug')):
            lines=shell('tail -c 65536 '+q(work+'/'+filename)+' 2>/dev/null || true')
            result[key]=[line for line in lines.splitlines()
                if re.search(r'Pen (?:supervisor|native supervisor|GPU|output|configured touch|generation|'
                             r'gesture delivery|system edge|panel=|overflow )|'
                             r'failed to (?:create|initialize|open)',line,re.I) and '://' not in line][-24:]
        raise
    finally:
        try:
            if restoring:
                shell('miniapp_cli start '+home+' index')
                wait(stopped,'Home cleanup incomplete',35)
                shell('rm -rf '+q(work))  # Absent at entry, isolated diagnostic Profile only.
                install('ordinary')
                assert shell('cat /proc/sys/kernel/random/boot_id')==boot and shell('cat /proc/modules')==modules
                assert stopped()
            if woke:shell(remote+'/wake /dev/input/by-path/rk805-pwrkey '+power+' --sleep')
        finally:
            if client:client.close()
            if port:adb('forward','--remove','tcp:'+port)
            shell('rm -rf '+q(remote))
            args.output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial',required=True,choices=SERIAL_PROFILES)
    parser.add_argument('--media',type=Path,help='Synthetic local H.264/AAC file, at most 512 KiB')
    parser.add_argument('--chrome',action='store_true')
    parser.add_argument('--rotate',action='store_true')
    parser.add_argument('--expect-renderer',choices=('cpu-off','gpu'))
    for option in ('lab','ordinary','proof','output'):parser.add_argument('--'+option,type=Path,required=True)
    run(parser.parse_args())
