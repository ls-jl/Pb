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
"""Kill only the owned renderer, then use native recovery and natural IME controls."""
import json
import re
import shlex
import time

from miniapp_rotation_trial import raw_point
from native_ime_limit_checks import scene_gate_ready
from native_process_sample import sample_processes,stat_identity


def run_renderer_failure_checks(endpoint,shell,inject,work,runtime,session,evidence,capture,publish_peer,abort_recovery=False):
    from cdp_client import Client,get_json
    q=shlex.quote;result={'crashes':[]};evidence['renderer_failure']=result
    abort_client=None
    def wait(test,label):
        end=time.monotonic()+10
        while time.monotonic()<end:
            value=test()
            if value:return value
            time.sleep(.1)
        raise AssertionError(label)
    def log():return shell('cat '+q(work+'/chromium.log'))
    def read():
        pages=[p for p in get_json(endpoint+'/json/list') if p['type']=='page']
        assert len(pages)==1,'Logical tabs retained hidden WebContents'
        target=pages[0]
        client=Client(target['webSocketDebuggerUrl'])
        try:return client.call('Runtime.evaluate',{'expression':'({url:location.href,probe:window.nativeImeProbe?.(),failure:window.rendererFailureProbe?.()})','returnByValue':True})['result'].get('value')
        finally:client.close()
    def tap(x,y):
        x,y=raw_point(x,y,960,266,270,(113,378,0,960));inject(f'tap {x} {y}')
    def request():
        raw=shell('cat '+q(work+'/keyboard/requests/current.json')+' 2>/dev/null || true')
        value=json.loads(raw) if raw else None
        return value if value and value.get('session')==session else None
    def tabs():
        raw=shell('sqlite3 -readonly '+q(work+'/chromium/browser.sqlite3')+' '+q('SELECT logical_id,active FROM tabs WHERE profile_id=1 ORDER BY position;'))
        return [list(map(int,row.split('|'))) for row in raw.strip().splitlines()]
    def stop_renderer(index):
        sampled=sample_processes(shell,runtime)
        renderers=[(pid,p) for pid,p in sampled['processes'].items() if p['role']=='renderer']
        assert len(renderers)==1,'This controlled page must have exactly one owned renderer'
        pid,process=renderers[0]
        assert pid.isdecimal() and int(pid)>1
        assert shell('readlink /proc/'+pid+'/exe').strip()==runtime+'/pen_browser'
        command=shell("tr '\\000' ' ' < /proc/"+pid+'/cmdline')
        assert re.search(r'(?:^|\s)--type=renderer(?:\s|$)',command)
        assert stat_identity(shell('cat /proc/'+pid+'/stat'))['birth']==process['birth']
        row={'index':index,'renderer_pid':int(pid),'renderer_birth':process['birth'],
            'core':{p['role']:[int(pnum),p['birth']] for pnum,p in sampled['processes'].items()
                if p['role'] in ('browser','weston','gpu')}}
        result['crashes'].append(row)
        shell('kill -KILL '+pid)
        return row
    def unchanged_core(row):
        sample=sample_processes(shell,runtime)
        now={p['role']:[int(pid),p['birth']] for pid,p in sample['processes'].items()
            if p['role'] in ('browser','weston','gpu')}
        assert now==row['core'],'Recovery restarted a healthy browser/compositor/GPU process'
        assert not any(int(pid)==row['renderer_pid'] and p['birth']==row['renderer_birth'] for pid,p in sample['processes'].items())
    def recovery_controls(offset):
        def found():
            rows=re.findall(r'Pen renderer recovery layout retry=([\d,]+) home=([\d,]+)',log()[offset:])
            return rows[-1] if rows else None
        return wait(found,'No native renderer recovery UI')
    def click_control(controls,index):
        x,y,w,h=map(int,controls[index].split(','));assert w>=44 and h>=36
        tap(x+w/2,44+y+h/2)
    def abort_retry(controls,url):
        client=abort_client
        assert client is not None,'Recovery interception must be enabled before renderer loss'
        try:
            click_control(controls,0)
            def paused():
                client.call('Page.getNavigationHistory')
                rows=[r for r in client.request_pauses if r['url']==url and r['request_stage']]
                return rows[-1] if rows else None
            held=wait(paused,'Native recovery Retry did not reach the owned paused navigation')
            offset=len(log());tap(840,22)
            def cancelled():
                client.call('Page.getNavigationHistory')
                return any(f.get('type')=='Document' and f.get('errorText')=='net::ERR_ABORTED' for f in client.failures)
            wait(cancelled,'Native Stop did not abort the held main-document request')
            client.call('Fetch.disable')
            time.sleep(.5);capture('renderer-retry-aborted')
            assert 'reason=navigation_committed' not in log()[offset:],'The supposedly aborted recovery committed a document'
            result['aborted_retry']={'request_id':held['id'],'native_stop_observed':True,'committed':False}
        finally:
            try:client.call('Fetch.disable')
            finally:client.close()
    try:
        initial=wait(lambda:(v:=read()) and v.get('probe') and v,'Local IME fixture not ready')
        assert initial['probe']['value']=='alpha' and (initial['probe']['width'],initial['probe']['height'])==(960,222)
        for count in (2,3):
            tap(760,22);tap(840,22)
            wait(lambda:len(tabs())==count,'Native New did not persist its logical tab')
            wait(lambda:(v:=read()) and v.get('probe') and v['probe']['value']=='alpha','New local tab did not load')
        snapshot=tabs();result['tabs_before']=snapshot
        target=next(p for p in get_json(endpoint+'/json/list') if p['type']=='page')
        client=Client(target['webSocketDebuggerUrl'])
        try:assert client.call('Runtime.evaluate',{'expression':'window.seedRendererFailureData()','returnByValue':True})['result']['value'] is True
        finally:client.close()
        gate=shell('cat '+q(work+'/weston.log')).count('Pen diagnostic touch gate: enabled reason=clear')
        tap(460,145);old=wait(request,'No genuine focused native keyboard request')
        assert old['kind']=='web_input' and old['text']=='alpha'
        wait(lambda:shell('cat '+q(work+'/input-enabled'))=='0','System IME did not acquire foreground')
        if abort_recovery:
            target=next(p for p in get_json(endpoint+'/json/list') if p['type']=='page')
            abort_client=Client(target['webSocketDebuggerUrl'])
            abort_client.capture_request_pauses=True
            abort_client.pause_url_allowlist={initial['url']+'&home=1'}
            abort_client.capture_failures=True
            abort_client.call('Network.enable')
            abort_client.call('Fetch.enable',{'patterns':[{'urlPattern':initial['url']+'&home=1',
                'resourceType':'Document','requestStage':'Request'}]})
        time.sleep(1);offset=len(log());row=stop_renderer(0)
        def completion():
            rows=re.findall('Pen keyboard completion id='+re.escape(old['id'])+r' status=(\w+) reason=(\w+)',log()[offset:])
            return rows[-1] if rows else None
        terminal=wait(completion,'Renderer death left an active native keyboard request')
        assert terminal[0]=='superseded',terminal
        result['old_keyboard']={'id':old['id'],'terminal':terminal}
        if shell('cat '+q(work+'/input-enabled'))=='0':inject('tap 148 925')
        wait(lambda:shell('cat '+q(work+'/input-enabled'))=='1' and scene_gate_ready(shell('cat '+q(work+'/weston.log')),gate),
            'Natural Cancel did not restore scene authority')
        time.sleep(1);capture('renderer-stopped');controls=recovery_controls(offset)
        assert 'reason=navigation_committed' not in log()[offset:],'Renderer crash automatically reloaded the page'
        if abort_recovery:abort_retry(controls,initial['url']+'&home=1')
        click_control(controls,0)
        wait(lambda:(v:=read()) and v.get('probe') and v['probe']['value']=='alpha' and v,'Native Retry did not recover the original local page')
        unchanged_core(row);capture('renderer-retried')
        assert tabs()==snapshot,'Renderer loss/Retry changed logical tabs'
        assert read()['failure']['storage']=='owned' and read()['failure']['cookie']
        gate=shell('cat '+q(work+'/weston.log')).count('Pen diagnostic touch gate: enabled reason=clear')
        tap(460,145);current=wait(request,'Recovered page did not open a new IME request')
        assert current['id']!=old['id']
        wait(lambda:shell('cat '+q(work+'/input-enabled'))=='0','Recovered IME did not acquire foreground')
        publish_peer(old,'.ok',{'session':session,'sequence':99,'text':'obsolete'})
        time.sleep(.2);assert request()['id']==current['id'] and read()['probe']['value']=='alpha'
        inject('tap 225 912');inject('tap 339 64')
        wait(lambda:('Pen keyboard completion id='+current['id']+' status=confirmed') in log(),'New IME confirmation failed after renderer recovery')
        wait(lambda:shell('cat '+q(work+'/input-enabled'))=='1' and scene_gate_ready(shell('cat '+q(work+'/weston.log')),gate),'Recovered IME did not return foreground')
        value=read()['probe'];assert value['value']=='alphaq' and value['inputs']==1 and value['trusted']
        result['new_keyboard']={'id':current['id'],'obsolete_reply_ignored':True,'native_inputs':value['inputs']}
        offset=len(log());row=stop_renderer(1)
        time.sleep(1);capture('renderer-stopped-again');controls=recovery_controls(offset)
        assert 'reason=navigation_committed' not in log()[offset:],'Repeated crash entered a reload loop'
        click_control(controls,1)
        wait(lambda:(v:=read()) and v.get('probe') and v['url']==initial['url']+'&home=1' and v,'Native recovery Home did not load the configured local Home')
        unchanged_core(row);capture('renderer-home')
        assert tabs()==snapshot,'Renderer recovery Home changed logical tab identities'
        assert read()['failure']['storage']=='owned' and read()['failure']['cookie']
        tap(200,222)
        wait(lambda:read()['failure']['armed'],'Trusted before-unload activation failed')
        offset=len(log());tap(760,22);tap(840,22)
        wait(lambda:re.search(r'Pen web dialog open .*before_unload=1',log()[offset:]),'Native pending tab dialog did not open')
        assert tabs()==snapshot
        offset=len(log());row=stop_renderer(2)
        time.sleep(1);capture('renderer-pending-tab');controls=recovery_controls(offset)
        assert tabs()==snapshot,'Renderer loss committed an unaccepted pending tab action'
        click_control(controls,0)
        wait(lambda:(v:=read()) and v.get('probe') and v,'Retry after pending tab crash failed')
        unchanged_core(row);assert tabs()==snapshot
        tap(760,22);tap(840,22)
        wait(lambda:len(tabs())==4,'Tab controls remained blocked after renderer loss')
        wait(lambda:(v:=read()) and v.get('probe') and v,'Exactly one explicit new tab did not load')
        result['pending_tab_cancelled']=True;result['tabs_after']=tabs()
        assert read()['failure']['storage']=='owned' and read()['failure']['cookie']
        result['cookie_storage_retained']=True
        result['verified']=True
    finally:
        if abort_client is not None:abort_client.close()
        if shell('cat '+q(work+'/input-enabled'))=='0':inject('tap 148 925')
