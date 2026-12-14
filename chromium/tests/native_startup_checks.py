# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Native startup/search controls with an explicit terminal protocol test peer.

The real system keyboard is opened and physically dismissed. Supplying complete
text through its native mailbox is controller coverage, not system IME acceptance.
"""
import json
import re
import shlex
import time
from urllib.parse import quote


def run_startup_checks(endpoint,round_number,shell,inject,work,session,fixture_url,evidence,capture,publish):
    from cdp_client import Client,get_json
    from miniapp_rotation_trial import raw_point
    q=shlex.quote
    checks=evidence.setdefault('startup_checks',[])
    browser=Client(get_json(endpoint+'/json/version')['webSocketDebuggerUrl'])
    try:
        status=browser.call('SystemInfo.getInfo')['gpu']['featureStatus']
        assert status['gpu_compositing']=='disabled_software',status
        profile=shell('cat '+q(work+'/gpu-profile')).strip()
        assert profile=='cpu-off',profile
        evidence.setdefault('startup_renderer',[]).append(dict(round=round_number,feature_status=status,profile=profile))
    finally:browser.close()
    def page():return next(item for item in get_json(endpoint+'/json/list') if item['type']=='page')
    def read():
        client=Client(page()['webSocketDebuggerUrl'])
        try:return client.call('Runtime.evaluate',{'expression':'window.settingsProbe?.()','returnByValue':True})['result'].get('value')
        finally:client.close()
    def wait(predicate,label):
        deadline=time.monotonic()+15
        while time.monotonic()<deadline:
            try:
                value=predicate()
                if value:return value
            except (OSError,RuntimeError,StopIteration):pass
            time.sleep(.1)
        raise AssertionError(label)
    def query(sql):
        rows=shell('sqlite3 -readonly '+q(work+'/chromium/browser.sqlite3')+' '+q(sql)+'; echo QUERY_STATUS:$?').strip().splitlines()
        assert rows and rows[-1]=='QUERY_STATUS:0','Read-only startup audit failed'
        return rows[:-1]
    def tap(x,y):
        x,y=raw_point(x,y,960,266,270,(113,378,0,960));inject(f'tap {x} {y}')
    def bottom():
        a=raw_point(800,220,960,266,270,(113,378,0,960));b=raw_point(800,80,960,266,270,(113,378,0,960))
        for _ in range(2):inject(f'drag {a[0]} {a[1]} {b[0]} {b[1]} 12 350')
    def startup():tap(920,22);tap(853,195);tap(480,220)
    def returned_panel(number):
        panels=re.findall(r'Pen panel=(\d+) epoch=',shell('cat '+q(work+'/chromium.log')))
        return bool(panels) and int(panels[-1])==number
    def confirm_peer(kind,text):
        def request():
            raw=shell('cat '+q(work+'/keyboard/requests/current.json')+' 2>/dev/null || true').strip()
            if not raw:return None
            value=json.loads(raw)
            return value if value.get('kind')==kind and value.get('session')==session else None
        request=wait(request,'Native editor did not publish '+kind)
        assert request['inputType']=='EnUSPreferred' and re.fullmatch(r'[a-zA-Z0-9_-]+',request['id']),request
        wait(lambda:shell('cat '+q(work+'/input-enabled')).strip()=='0','System IME did not take input ownership')
        time.sleep(1)
        publish(request,{'session':session,'sequence':1,'text':text})
        wait(lambda:('Pen keyboard completion id='+request['id']+' status=confirmed') in shell('cat '+q(work+'/chromium.log')),'Native editor value was not verified')
        if shell('cat '+q(work+'/input-enabled')).strip()=='0':
            # Public closeTextEdit has no dismissal ACK on this firmware. A real
            # cancel key returns foreground; never force the host input gate.
            inject('tap 149 925')
        wait(lambda:shell('cat '+q(work+'/input-enabled')).strip()=='1','Physical IME dismissal did not return host input')
        time.sleep(.35)
        assert shell('cat '+q(work+'/input-enabled')).strip()=='1','Editor terminal reopened the keyboard'
        assert shell('test -e '+q(work+'/keyboard/requests/current.json')+' && echo stale || echo clear').strip()=='clear','Editor request remained active'
        bridge=shell('grep -F '+q(request['id'])+' /userdata/applog/YD_PEN_APP.log | tail -n 80')
        entry=re.findall(r'keyboard global request id='+re.escape(request['id'])+r' kind='+re.escape(kind)+r' uuid=([^\s]+)',bridge)
        assert len(entry)==1 and entry[0],'No actual single global editor entry'
        assert 'keyboard textarea request id='+request['id'] not in bridge,'Two keyboard backends opened'
        checks.append({'kind':kind,'id':request['id'],'terminal_peer':True,'host_input_restored':True,
            'global_uuid':entry[0],'real_global_open':True,'natural_input_accepted':False})
    value=wait(lambda:(value:=read()) and value['ready'] and value,'Startup fixture did not load')
    if round_number:
        assert value['url']==fixture_url+'?home=changed',value
        rows=query('SELECT url,active FROM tabs WHERE profile_id=1 ORDER BY position;')
        assert rows==[fixture_url+'?home=changed|1'],rows
        checks.append({'home_startup':True,'restored_tabs_disabled':True,'tabs':len(rows)})
        return
    assert value['url']==fixture_url+'?tab=2',value
    assert query('SELECT count(*) FROM tabs WHERE profile_id=1;')==['2']
    checks.append({'restored_existing_session':True,'tabs':2})
    startup();tap(480,108);bottom();tap(480,234)
    original=query("SELECT key,value FROM profile_settings WHERE profile_id=1 AND key IN ('search_engine','custom_search_template') ORDER BY key;")
    for index,invalid in enumerate(('http://example.com/?q=%s','https://example.com/search','https://example.com/?a=%s&b=%s')):
        confirm_peer('custom_search_template',invalid)
        wait(lambda:returned_panel(16),'Invalid custom search left the native editor')
        assert query("SELECT key,value FROM profile_settings WHERE profile_id=1 AND key IN ('search_engine','custom_search_template') ORDER BY key;")==original, \
            'Invalid template changed the current search engine/template'
        evidence.setdefault('startup_invalid_templates',[]).append(dict(index=index,rejected=True,preferences_unchanged=True))
        capture('startup-invalid-template-'+str(index))
        tap(480,108)  # Fresh physical activation on the rebuilt native editor.
    confirm_peer('custom_search_template','https://example.com/search?q=%s')
    actual=query("SELECT key,value FROM profile_settings WHERE profile_id=1 AND key IN ('search_engine','custom_search_template') ORDER BY key;")
    evidence['startup_custom_rows']=actual
    assert actual==['custom_search_template|https://example.com/search?q=%s','search_engine|custom'],'First custom choice saved its template but did not activate the engine'
    wait(lambda:returned_panel(17),'Confirmed template did not return to the native search chooser')  # Panel::kChoice.
    capture('startup-custom-selected')
    tap(920,22)
    target=page();client=Client(target['webSocketDebuggerUrl'])
    routes=[]
    evidence['startup_search_routes']=routes
    text='中文 & words'
    cases=(('custom',None,'https://example.com/search?q='),
        ('baidu',0,'https://www.baidu.com/s?wd='),('bing',1,'https://www.bing.com/search?q='),
        ('google',2,'https://www.google.com/search?q='),('custom',3,'https://example.com/search?q='))
    handled=set()
    try:
        client.call('Network.enable')
        client.capture_failures=True
        client.capture_request_pauses=True
        client.pause_url_allowlist={base+quote(text,safe='') for _,_,base in cases}
        client.call('Fetch.enable',{'patterns':[{'urlPattern':'https://*','resourceType':'Document','requestStage':'Request'}]})
        # Check native URL construction without sending queries to live search
        # services. These are deliberately blocked navigations, not search-page
        # or TLS connectivity acceptance. No response bodies are recorded.
        for engine,index,base in cases:
            if index is not None:
                startup();tap(480,108)
                a=raw_point(800,90,960,266,270,(113,378,0,960));b=raw_point(800,220,960,266,270,(113,378,0,960))
                for _ in range(2):inject(f'drag {a[0]} {a[1]} {b[0]} {b[1]} 12 350')
                if index==3:bottom()
                tap(480,234 if index==3 else 108+index*56)
                wait(lambda:query("SELECT value FROM profile_settings WHERE profile_id=1 AND key='search_engine';")==[engine],'Search choice did not save')
                tap(920,22)
            tap(300,22)
            pause_start=len(client.request_pauses)
            confirm_peer('address',text)
            expected=base+quote(text,safe='')
            def current_url():
                history=client.call('Page.getNavigationHistory')
                return history['entries'][history['currentIndex']]['url']
            def paused():
                current_url()  # Drain pre-network pause events; never collect bodies.
                return next(iter(client.request_pauses[pause_start:]),None)
            request=wait(paused,'Search main navigation did not reach Fetch interception')
            assert request['id'] and request['request_stage'],request
            client.call('Fetch.failRequest',{'requestId':request['id'],'errorReason':'BlockedByClient'})
            handled.add(request['id'])
            assert request['url']==expected,'Native address routing did not use '+engine
            wait(lambda:current_url()==expected,'Blocked search navigation did not commit its original URL')
            routes.append({'engine':engine,'url':expected,'request_stage_paused':True,'document_failed_before_network':True})
    finally:
        evidence['startup_network_failures']=client.failures
        try:
            for request in client.request_pauses:
                if request['id'] and request['id'] not in handled:
                    client.call('Fetch.failRequest',{'requestId':request['id'],'errorReason':'BlockedByClient'})
            client.call('Fetch.disable')
        finally:client.close()
    client=Client(page()['webSocketDebuggerUrl'])
    try:client.call('Page.navigate',{'url':fixture_url+'?routing=done'})
    finally:client.close()
    wait(lambda:(value:=read()) and value['ready'] and value['url']==fixture_url+'?routing=done','Owned fixture did not resume after routing checks')
    startup();tap(480,220)
    confirm_peer('home_url',fixture_url+'?home=changed')
    assert query("SELECT value FROM profile_settings WHERE profile_id=1 AND key='home_url';")==[fixture_url+'?home=changed']
    wait(lambda:returned_panel(6),'Confirmed Home did not return to Startup')  # Panel::kStartup.
    capture('startup-home-saved')
    tap(920,22);startup();bottom();tap(920,234)
    wait(lambda:query("SELECT value FROM profile_settings WHERE profile_id=1 AND key='restore_tabs';")==['0'],'Restore setting did not change')
    tap(920,22);tap(760,22);tap(840,22)
    wait(lambda:(value:=read()) and value['ready'] and value['url']==fixture_url+'?home=changed','New tab ignored the edited Home')
    wait(lambda:query('SELECT count(*) FROM tabs WHERE profile_id=1;')==['3'],'New Home tab was not persisted')
    checks.append({'new_tab_uses_home':True,'restore_disabled':True})
