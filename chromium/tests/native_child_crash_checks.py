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
"""Owned OOPIF loss with genuine IME controls and native focus recovery."""
import json
import re
import shlex
import time

from miniapp_rotation_trial import raw_point
from native_ime_limit_checks import scene_gate_ready
from native_process_sample import sample_processes


def run_child_crash_checks(endpoint,shell,inject,work,runtime,session,evidence,capture,publish_peer):
    from cdp_client import Client,get_json
    q=shlex.quote
    result={'natural_confirmations':[]};evidence['child_renderer_failure']=result
    pages=[p for p in get_json(endpoint+'/json/list') if p['type']=='page']
    assert len(pages)==1,'Expected one active WebContents'
    client=Client(pages[0]['webSocketDebuggerUrl'])
    browser=Client(get_json(endpoint+'/json/version')['webSocketDebuggerUrl'])
    def wait(predicate,label):
        deadline=time.monotonic()+12
        while time.monotonic()<deadline:
            value=predicate()
            if value:return value
            time.sleep(.1)
        raise AssertionError(label)
    def read():
        return client.call('Runtime.evaluate',{'expression':'window.nativeChildCrashProbe?.()',
            'returnByValue':True})['result'].get('value')
    def log():return shell('cat '+q(work+'/chromium.log'))
    def tap(x,y):
        x,y=raw_point(x,y,960,266,270,(113,378,0,960));inject(f'tap {x} {y}')
    def request():
        raw=shell('cat '+q(work+'/keyboard/requests/current.json')+' 2>/dev/null || true').strip()
        value=json.loads(raw) if raw else None
        return value if value and value.get('session')==session else None
    def open_field(x,expected):
        gate=shell('cat '+q(work+'/weston.log')).count('Pen diagnostic touch gate: enabled reason=clear')
        tap(x,145);value=wait(request,'Physical field tap did not open its native IME')
        assert value['kind']=='web_input' and value['text']==expected
        wait(lambda:shell('cat '+q(work+'/input-enabled')).strip()=='0','IME did not acquire foreground')
        time.sleep(1)
        return value,gate
    def foreground(gate):
        wait(lambda:shell('cat '+q(work+'/input-enabled')).strip()=='1' and
            scene_gate_ready(shell('cat '+q(work+'/weston.log')),gate),'Natural IME dismissal did not restore scene authority')
    def confirm(value,gate,field,expected,inputs):
        inject('tap 225 912');inject('tap 339 64')
        wait(lambda:('Pen keyboard completion id='+value['id']+' status=confirmed') in log(),
            'Natural confirmation did not complete')
        foreground(gate)
        observed=read()[field]
        assert observed['value']==expected and observed['inputs']==inputs and observed['trusted'],observed
        result['natural_confirmations'].append({'id':value['id'],'field':field,'native_inputs':inputs})
    def core(sample):
        return {p['role']:[int(pid),p['birth']] for pid,p in sample['processes'].items()
            if p['role'] in ('browser','weston','gpu')}
    def child_target(epoch):
        expected='http://localhost:49153/ime-controls.html?childcrash=1&child=1&epoch='+str(epoch)
        frames=[p for p in browser.call('Target.getTargets')['targetInfos'] if p['type']=='iframe' and p['url']==expected]
        assert len(frames)==1,'Different-origin HTML is not sufficient: actual owned OOPIF required'
        return frames[0]['targetId']
    try:
        initial=wait(lambda:(v:=read()) and v.get('child') and v,'Owned cross-site fixture not ready')
        assert initial['epoch']==0 and initial['parentTime']>0
        assert initial['child']['isolatedChild'] and initial['child']['value']=='alpha'
        assert (initial['child']['width'],initial['child']['height'])==(960,222)
        target=child_target(0)
        parent,gate=open_field(760,'alpha');confirm(parent,gate,'parent','alphaq',1)
        old,gate=open_field(460,'alpha')
        before=sample_processes(shell,runtime)
        renderers={pid:p['birth'] for pid,p in before['processes'].items() if p['role']=='renderer'}
        assert len(renderers)==2,'Controlled fixture must have exactly two owned renderer processes'
        offset=len(log())
        # The exact loopback child target is the only crash recipient. A nested
        # command is dispatched asynchronously; never enable the Page handler.
        attached=browser.call('Target.attachToTarget',{'targetId':target,'flatten':False})['sessionId']
        browser.call('Target.sendMessageToTarget',{'sessionId':attached,
            'message':json.dumps({'id':1,'method':'Page.crash'})})
        def superseded():
            rows=re.findall('Pen keyboard completion id='+re.escape(old['id'])+r' status=(\w+) reason=(\w+)',log()[offset:])
            return rows[-1] if rows else None
        terminal=wait(superseded,'Dead child renderer retained an active native keyboard request')
        assert terminal[0]=='superseded',terminal
        after=sample_processes(shell,runtime)
        assert core(before)==core(after),'Child failure restarted a healthy core process'
        remaining={pid:p['birth'] for pid,p in after['processes'].items() if p['role']=='renderer'}
        removed=set(renderers)-set(remaining)
        assert len(removed)==1 and len(remaining)==1 and all(renderers.get(pid)==birth for pid,birth in remaining.items()), \
            'Child failure must terminate only one owned renderer'
        pid=removed.pop();result['terminated_renderer']={'pid':int(pid),'birth':renderers[pid]}
        result['old_keyboard']={'id':old['id'],'terminal':terminal}
        if shell('cat '+q(work+'/input-enabled')).strip()=='0':inject('tap 148 925')
        foreground(gate);capture('child-renderer-stopped')
        value=read()
        assert value['parentTime']==initial['parentTime'] and value['epoch']==0
        assert value['parent']['value']=='alphaq' and value['parent']['inputs']==1
        assert 'Pen renderer stopped status=' not in log()[offset:],'Child failure incorrectly replaced the whole page'
        current,gate=open_field(760,'alphaq');assert current['id']!=old['id']
        publish_peer(old,'.update',{'session':session,'sequence':98,'text':'obsolete'})
        publish_peer(old,'.ok',{'session':session,'sequence':99,'text':'obsolete'})
        time.sleep(.3)
        assert request()['id']==current['id'] and read()['parent']['value']=='alphaq'
        confirm(current,gate,'parent','alphaqq',2)
        tap(200,222)
        value=wait(lambda:(v:=read()) and v['epoch']==1 and v.get('child') and v,'Trusted child reload did not recover its document')
        child_target(1)
        assert value['parentTime']==initial['parentTime'] and value['parent']['value']=='alphaqq'
        assert value['child']['value']=='alpha' and value['child']['inputs']==0
        recovered,gate=open_field(460,'alpha')
        assert recovered['id'] not in (old['id'],current['id'])
        confirm(recovered,gate,'child','alphaq',1)
        assert core(before)==core(sample_processes(shell,runtime))
        assert read()['parent']['value']=='alphaqq'
        capture('child-renderer-recovered')
        result.update(parent_document_retained=True,obsolete_reply_ignored=True,child_recovered=True,verified=True)
    finally:
        client.close();browser.close()
        if shell('cat '+q(work+'/input-enabled')).strip()=='0':inject('tap 148 925')
