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
"""Physical tab controls; native before-unload, no DevTools Page handler."""
import json
import re
import shlex
import time
from urllib.parse import urlparse
from miniapp_rotation_trial import raw_point
from native_rotated_chrome_checks import panel_bounds

def tab_controls(width,height,toolbar):
    portrait=width<height
    assert min(width,height)>0 and toolbar==(80 if portrait else 44)
    button_width=min(80,max(1,width//12))
    def button(index):
        start=width*index//5 if portrait else width-(5-index)*button_width
        end=width*(index+1)//5 if portrait else start+button_width
        return ((start+end)/2,59 if portrait else 22)
    return {'tabs':button(2),'new':button(3),
        'first':(panel_bounds(width,height,toolbar,tabs=True)[0]+22,toolbar+36),
        'close':(width-24,toolbar+36)}

def departure_url(url):
    parsed=urlparse(url)
    assert parsed.scheme=='http' and parsed.hostname and parsed.port and parsed.path=='/rotation-seat.html'
    assert not parsed.username and not parsed.password and not parsed.fragment
    return parsed._replace(path='/dialog-seat.html',query='leave=1').geturl()

def run_tab_departure_checks(endpoint,shell,inject,work,evidence,capture,panel=None,pending_home=True):
    from cdp_client import Client,get_json
    q=shlex.quote;checks=[];evidence['tab_departure_checks']=checks
    def wait(test,label):
        limit=time.monotonic()+10
        while time.monotonic()<limit:
            try:
                value=test()
                if value:return value
            except (OSError,RuntimeError,StopIteration) as error:
                evidence['tab_departure_last_transient']=str(error)
            time.sleep(.1)
        raise AssertionError(label)
    def log():return shell('cat '+q(work+'/chromium.log'))
    def tabs():
        raw=shell('sqlite3 -readonly '+q(work+'/chromium/browser.sqlite3')+' '+q('SELECT logical_id,active FROM tabs WHERE profile_id=1 ORDER BY position;'))
        return [tuple(map(int,line.split('|'))) for line in raw.strip().splitlines()]
    def read():
        target=next(item for item in get_json(endpoint+'/json/list') if item['type']=='page')
        client=Client(target['webSocketDebuggerUrl'])
        try:return client.call('Runtime.evaluate',{'expression':'window.dialogProbe?.()','returnByValue':True})['result'].get('value')
        finally:client.close()
    def page():return wait(lambda:(v:=read()) and v.get('kind')=='leave' and v,'Owned tab document not ready')
    width,height,toolbar=(panel['width'],panel['height'],panel['toolbar']) if panel else (960,266,44)
    controls=tab_controls(width,height,toolbar)
    def tap(x,y):
        if panel:return panel['tap'](x,y)
        x,y=raw_point(x,y,960,266,270,(113,378,0,960));inject(f'tap {x} {y}')
    def arm():
        state=page();rect=state['controls']['go']
        tap(rect['x']+rect['width']/2,toolbar+rect['y']+rect['height']/2)
        return wait(lambda:(v:=read()) and v['armed'] and v['loadedAt']==state['loadedAt'] and v,'Trusted before-unload activation failed')
    def action(kind):
        tap(*controls['tabs'])
        if kind=='new':tap(*controls['new'])
        elif kind=='select':tap(*controls['first'])
        elif kind=='close':tap(*controls['close'])
        else:raise AssertionError(kind)
    def choice(kind,accept):
        before=arm();snapshot=tabs();offset=len(log());action(kind)
        limit=time.monotonic()+4;opened=None
        while time.monotonic()<limit:
            rows=re.findall(r'Pen web dialog open id=(\d+) type=\d+ before_unload=1',log()[offset:])
            if rows:opened=rows[-1];break
            time.sleep(.1)
        if not opened:
            evidence['tab_departure_missing']={'kind':kind,'before':snapshot,'after':tabs()}
            capture('missing-tab-before-unload-'+kind)
            raise AssertionError('Logical '+kind+' destroyed/switched the document without before-unload')
        capture(kind+'-'+str(accept)+'-'+opened)
        assert tabs()==snapshot,'Tab metadata changed before the decision'
        rows=re.findall(r'Pen web dialog layout id='+opened+r' ok=([\d,]+) cancel=([\d,]+)',log())
        assert rows,'Missing native before-unload controls'
        rect=tuple(map(int,rows[-1][0 if accept else 1].split(',')))
        tap(rect[0]+rect[2]/2,rect[1]+rect[3]/2)
        if not accept:
            after=wait(lambda:(v:=read()) and v['beforeUnloads']==before['beforeUnloads']+1 and v,'Cancelled tab action did not resume its document')
            assert after['loadedAt']==before['loadedAt'] and after['armed'] and tabs()==snapshot
            assert after['hash']=='#before-unload-'+str(after['beforeUnloads']),'The same-document navigation edge was not exercised'
        else:
            after=wait(lambda:(v:=read()) and v['loadedAt']!=before['loadedAt'] and v,'Accepted tab action did not replace its old document')
        checks.append({'kind':kind,'accepted':accept,'old_document':before['loadedAt'],'new_document':after['loadedAt']})
        return snapshot
    if panel:
        target=next(item for item in get_json(endpoint+'/json/list') if item['type']=='page')
        client=Client(target['webSocketDebuggerUrl'])
        try:client.call('Page.navigate',{'url':departure_url(target['url'])})
        finally:client.close()
    initial=page();assert (initial['width'],initial['height'])==(width,height-toolbar)
    wait(lambda:len(tabs())==1,'Initial logical tab not saved')
    choice('new',False);choice('new',True)
    wait(lambda:len(tabs())==2 and tabs()[-1][1]==1,'Accepted new tab not saved')
    choice('select',False);choice('select',True)
    wait(lambda:tabs()[0][1]==1,'Accepted switch not saved')
    choice('close',False);choice('close',True)
    wait(lambda:len(tabs())==1,'Accepted active close did not select neighbor')
    # The reloaded neighbor is not armed, so creation does not need a warning.
    assert not page()['armed'];action('new')
    wait(lambda:len(tabs())==2 and tabs()[-1][1]==1,'Unarmed new tab failed')
    before=page();snapshot=tabs();offset=len(log())
    tap(*controls['tabs']);tap(*controls['close'])
    wait(lambda:len(tabs())==1,'Inactive close failed')
    assert tabs()[0][0]==snapshot[-1][0] and page()['loadedAt']==before['loadedAt']
    assert not re.search(r'Pen web dialog open ',log()[offset:]),'Inactive close asked to leave the active page'
    checks.append({'kind':'inactive-close','same_document':True})
    tap(*controls['tabs'])  # Closing an inactive row intentionally leaves Tabs open.
    choice('close',False);old=choice('close',True)
    wait(lambda:len(tabs())==1 and tabs()[0][0]!=old[0][0],'Last-tab close did not create a home tab')
    wait(lambda:len([item for item in get_json(endpoint+'/json/list') if item['type']=='page'])==1,'Hidden WebContents survived logical tab operations')
    # A renderer's trusted window.open must use the same departure flow as UI
    # New Tab. Navigation here is setup only, while the source is unarmed.
    target=next(item for item in get_json(endpoint+'/json/list') if item['type']=='page')
    url=urlparse(target['url']);assert url.path=='/dialog-seat.html' and not page()['armed']
    popup_url=url._replace(query='leave=1&popup=1',fragment='').geturl()
    def navigate_unarmed(destination):
        current=read();assert current and not current.get('armed')
        target=next(item for item in get_json(endpoint+'/json/list') if item['type']=='page')
        client=Client(target['webSocketDebuggerUrl'])
        try:client.call('Page.navigate',{'url':destination})
        finally:client.close()
        wait(lambda:(v:=read()) and v['loadedAt']!=current['loadedAt'] and v,'Popup setup navigation did not finish')
    navigate_unarmed(popup_url)
    def popup_choice(accept):
        before=arm();snapshot=tabs();offset=len(log());rect=before['controls']['next']
        tap(rect['x']+rect['width']/2,toolbar+rect['y']+rect['height']/2)
        opened=wait(lambda:re.findall(r'Pen web dialog open id=(\d+) type=\d+ before_unload=1',log()[offset:]),
            'Renderer popup replaced its opener without before-unload')[-1]
        assert tabs()==snapshot,'Renderer popup created metadata before the departure decision'
        capture('popup-'+str(accept)+'-'+opened)
        controls=re.findall(r'Pen web dialog layout id='+opened+r' ok=([\d,]+) cancel=([\d,]+)',log())
        assert controls,'Missing popup before-unload controls'
        rect=tuple(map(int,controls[-1][0 if accept else 1].split(',')))
        tap(rect[0]+rect[2]/2,rect[1]+rect[3]/2)
        if accept:
            after=wait(lambda:(v:=read()) and v['kind']=='arrived' and v['loadedAt']!=before['loadedAt'] and v,
                'Accepted popup did not load its requested destination')
            wait(lambda:len(tabs())==len(snapshot)+1 and tabs()[-1][1]==1,'Popup logical tab was not saved')
        else:
            after=wait(lambda:(v:=read()) and v['kind']=='leave' and v['beforeUnloads']==before['beforeUnloads']+1 and v,
                'Cancelled popup did not resume its opener')
            assert after['loadedAt']==before['loadedAt'] and tabs()==snapshot
        assert len([item for item in get_json(endpoint+'/json/list') if item['type']=='page'])==1
        checks.append(dict(kind='renderer-popup',accepted=accept,old_document=before['loadedAt'],new_document=after['loadedAt']))
    popup_choice(False);popup_choice(True)
    popup_tabs=tabs();arrived=read();assert len(popup_tabs)==2 and not arrived['armed']
    tap(*controls['tabs']);tap(*controls['close'])
    wait(lambda:len(tabs())==1 and tabs()[0][0]==popup_tabs[-1][0],'Popup fixture did not remove its inactive opener')
    assert read()['loadedAt']==arrived['loadedAt'],'Inactive opener cleanup replaced the popup document'
    tap(*controls['tabs'])
    checks.append(dict(kind='popup-inactive-cleanup',same_document=True))
    navigate_unarmed(popup_url)
    if not pending_home:return
    # Home must invalidate the pending action, not commit it after shutdown.
    before=arm();evidence['tab_departure_home_tabs']=tabs();offset=len(log())
    rect=before['controls']['next'];tap(rect['x']+rect['width']/2,toolbar+rect['y']+rect['height']/2)
    wait(lambda:re.search(r'Pen web dialog open id=\d+ type=\d+ before_unload=1',log()[offset:]),'No pending Home before-unload')
    evidence['tab_departure_home_request_kind']='renderer-popup'
    evidence['tab_departure_pending_at_home']=True
