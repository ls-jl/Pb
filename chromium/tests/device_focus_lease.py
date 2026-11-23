"""Bounded loopback page counters on the measured pens. No user Profile or remote debug client."""
import argparse
import hashlib
import json
import re
import shlex
import subprocess
import time
import zipfile
from pathlib import Path
from cdp_client import Client, get_json

from installed_launcher_smoke import (APP_ID, PKG, SERIAL_PROFILES, capture_trial_profile,
    checked_shell, digest, preserving_test_home, raw_point, verify_launch_archive)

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
        shell(base+' '+kind+' '+coords+(' 24 450' if kind=='swipe' else ''))
    def reason():
        raw=shell('od -An -tu4 -j40 -N4 '+work+'/touch-lease 2>/dev/null || true')
        return int(raw) if raw.isdecimal() else -1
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
        result['passed']=True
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
    for option in ('lab','ordinary','proof','output'):parser.add_argument('--'+option,type=Path,required=True)
    run(parser.parse_args())
