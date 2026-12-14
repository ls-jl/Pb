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
"""Native modal UI operated by configured evdev; never enable the CDP Page domain."""
import json
import re
import shlex
import time
from miniapp_rotation_trial import raw_point
from native_ime_limit_checks import scene_gate_ready

def run_dialog_checks(endpoint,shell,inject,work,session,evidence,capture,extended=False,panel=None):
    from cdp_client import Client,get_json
    target=next(p for p in get_json(endpoint+'/json/list') if p['type']=='page')
    client=Client(target['webSocketDebuggerUrl']);q=shlex.quote
    assert not (extended and panel),'Keep OOPIF/navigation and rotated modal tests separate'
    probe='window.rotatedDialogProbe?.()' if panel else 'window.dialogProbe?.()'
    def read():return client.call('Runtime.evaluate',{'expression':probe,'returnByValue':True})['result'].get('value')
    def log():return shell('cat '+q(work+'/chromium.log'))
    def wait(predicate,label,seconds=10):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            value=predicate()
            if value:return value
            time.sleep(.1)
        raise AssertionError(label)
    def tap(x,y):
        if panel:return panel['tap'](x,y)
        x,y=raw_point(x,y,960,266,270,(113,378,0,960));inject(f'tap {x} {y}')
    def opened(after):
        rows=re.findall(r'Pen web dialog open id=(\d+) type=(\d+) before_unload=(\d+)',log()[after:])
        return rows[-1] if rows else None
    def geometry(identifier):
        rows=re.findall(r'Pen web dialog layout id='+re.escape(identifier)+r' ok=([\d,]+) cancel=([\d,]+) prompt=([\d,]+)',log())
        assert rows,'Missing native modal geometry'
        return [tuple(map(int,value.split(','))) for value in rows[-1]]
    def control(rect):tap(rect[0]+rect[2]/2,rect[1]+rect[3]/2)
    def fixture_control(state,name):
        rect=state['controls'][name]
        toolbar=panel['toolbar'] if panel else 44
        tap(rect['x']+rect['width']/2,toolbar+rect['y']+rect['height']/2)
    pending=None;checks=[];evidence['native_dialog_checks']=checks
    def navigate(query,kind):
        client.call('Page.navigate',{'url':target['url'].split('?')[0]+'?'+query})
        return wait(lambda:(v:=read()) and v['kind']==kind and v,'Owned '+kind+' document did not load')
    def extended_checks():
        nonlocal pending
        navigate('leave=1','leave');tap(210,146)
        assert read()['armed'],'Before-unload fixture had no trusted activation'
        for accepted in (False,True):
            offset=len(log());tap(510,146)
            row=wait(lambda:opened(offset),'No native before-unload dialog')
            assert row[2]=='1',row
            pending=row[0];capture('before-unload-'+str(accepted))
            control(geometry(pending)[0 if accepted else 1]);pending=None
            state=wait(lambda:(v:=read()) and v['kind']==('arrived' if accepted else 'leave') and v,
                'Before-unload did not honor native '+str(accepted))
            assert accepted or state['armed']
            checks.append({'kind':'before-unload','accepted':accepted,'physical_controls':True})
        navigate('frame=1','frame')
        wait(lambda:(v:=read()) and v.get('child') and v['child']['kind']=='yes','Cross-site dialog child not ready')
        browser=Client(get_json(endpoint+'/json/version')['webSocketDebuggerUrl'])
        try:targets=browser.call('Target.getTargets')['targetInfos']
        finally:browser.close()
        frames=[item for item in targets if item['type']=='iframe' and item['url']=='http://localhost:49153/dialog-seat.html?child=1']
        assert len(frames)==1,'Different-origin fixture was not an actual isolated iframe'
        evidence['dialog_iframe_target']=frames[0]['targetId']
        for destroyed in (False,True):
            offset=len(log());tap(210,146)
            row=wait(lambda:opened(offset),'No native OOPIF dialog');pending=row[0]
            capture('iframe-'+('removed' if destroyed else 'confirm'))
            if destroyed:
                assert client.call('Runtime.evaluate',{'expression':'window.removeDialogFrame()','returnByValue':True})['result']['value'] is True
                wait(lambda:('Pen web dialog closed id='+pending) in log(),'Destroyed iframe left a native dialog pending')
                assert read()['frameAlive'] is False
            else:
                control(geometry(pending)[0])
                wait(lambda:(v:=read()) and v.get('child') and v['child']['results']==[{'kind':'yes','value':True}],
                    'OOPIF did not receive its native dialog reply')
            pending=None;checks.append({'kind':'iframe','destroyed':destroyed,'native_completed':True})
        navigate('home=1','home')
    try:
        if panel:
            assert client.call('Runtime.evaluate',{'expression':'window.prepareRotatedDialog()','returnByValue':True})['result']['value'] is True
            wait(lambda:(v:=read()) and v['kind']=='alert','Rotated dialog fixture did not load')
        kinds=('alert','yes','no','prompt','prompt-cancel','reentrant')+(() if panel else ('navigation','home'))
        expected=(panel['width'],panel['height']-panel['toolbar']) if panel else (960,222)
        for kind in kinds:
            before=read();assert before and before['kind']==kind and (before['width'],before['height'])==expected,before
            offset=len(log());fixture_control(before,'go')
            try:row=wait(lambda:opened(offset),'No native '+kind+' dialog',4)
            except AssertionError:
                evidence['dialog_missing_native_observation']=read()
                capture('missing-native-'+kind)
                raise
            pending=row[0];buttons=geometry(pending);capture('native-'+kind)
            if kind=='home':
                evidence['dialog_pending_at_home']=pending
                pending=None;return
            if kind=='navigation':
                client.call('Page.navigate',{'url':target['url']+'?reloaded=1'})
                wait(lambda:('Pen web dialog closed id='+pending) in log(),'Navigation left its dialog pending')
                pending=None;checks.append({'kind':kind,'native_cancelled':True})
                wait(lambda:(v:=read()) and v['kind']=='alert' and not v['results'],'Navigation did not replace the blocked document')
                if extended:extended_checks()
                else:
                    for _ in range(7):tap(510,146)
                continue
            if kind in ('prompt','prompt-cancel'):
                def request():
                    raw=shell('cat '+q(work+'/keyboard/requests/current.json')+' 2>/dev/null || true').strip()
                    value=json.loads(raw) if raw else None
                    return value if value and value.get('session')==session and value.get('kind')=='web_prompt' else None
                active=request()
                deadline=time.monotonic()+1
                while not active and time.monotonic()<deadline:
                    time.sleep(.05);active=request()
                if not active:control(buttons[2]);active=wait(request,'Native prompt did not open system keyboard')
                assert active['text']=='abc'
                wait(lambda:shell('cat '+q(work+'/input-enabled')).strip()=='0','System keyboard did not own foreground')
                enables=shell('cat '+q(work+'/weston.log')).count('Pen diagnostic touch gate: enabled reason=clear')
                time.sleep(1);inject('tap 225 912');inject('tap 339 64')
                wait(lambda:('Pen keyboard completion id='+active['id']+' status=confirmed') in log(),'No native prompt edit confirmation')
                wait(lambda:shell('cat '+q(work+'/input-enabled')).strip()=='1' and scene_gate_ready(shell('cat '+q(work+'/weston.log')),enables),'Prompt keyboard did not return scene authority')
                capture('edited-'+kind)
            control(buttons[1] if kind in ('no','prompt-cancel') else buttons[0])
            if kind=='reentrant':
                old=pending
                row=wait(lambda:(r:=opened(offset)) and r[0]!=old and r,'Chained webpage dialog was lost')
                pending=row[0];control(geometry(pending)[0])
            pending=None
            after=wait(lambda:(v:=read()) and len(v['results'])==len(before['results'])+1 and v,'Dialog callback did not resume webpage exactly once')
            wanted={'alert':'done','yes':True,'no':False,'prompt':'abcq','prompt-cancel':None,'reentrant':True}[kind]
            assert after['results'][-1]=={'kind':kind,'value':wanted},after
            checks.append({'kind':kind,'result':wanted,'physical_controls':True,'no_page_domain_handler':True})
            fixture_control(after,'next')
        if panel:
            assert client.call('Runtime.evaluate',{'expression':'window.finishRotatedDialog()','returnByValue':True})['result']['value'] is True
    finally:
        if pending:
            if shell('cat '+q(work+'/input-enabled')).strip()=='0':inject('tap 148 925')
        client.close()
