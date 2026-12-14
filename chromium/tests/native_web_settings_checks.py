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
"""Native preference changes; CDP only navigates and observes owned test pages."""
import shlex
import time
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse


def validate_observations(result,panel_height=266,toolbar_height=44):
    assert result['initial_tabs']>=1,result
    assert result['javascript_off']=={'ready':'complete','executed':None,'probe':False},result
    assert result['javascript_on']['executed']=='yes' and result['javascript_on']['probe'],result
    assert result['autoplay_gesture']=='NotAllowedError',result
    assert result['autoplay_allowed']=='allowed',result
    assert result['blocked_tabs']==result['initial_tabs'],result
    assert result['allowed_tabs']==result['initial_tabs']+1,result
    assert result['popup_target']=='popup-target',result
    assert result['trusted_popup'] is True,result
    assert result['trusted_tabs']==result['initial_tabs']+2,result
    assert result['fullscreen_before']['fullscreen'] is True,result
    assert abs(result['fullscreen_before']['height']-panel_height)<2,result
    assert result['fullscreen_after']['fullscreen'] is False,result
    assert abs(result['fullscreen_after']['height']-(panel_height-toolbar_height))<2,result
    assert result['fullscreen_after']['trusted'] is True,result
    assert result['fullscreen_tabs']==result['initial_tabs']+3,result
    assert result['deferred_before_commit']==result['fullscreen_tabs'],result
    assert result['deferred_popup']=={'trusted':True,'round_trip':True,'name':'pen-deferred-player-edited'},result
    assert result['deferred_tabs']==result['fullscreen_tabs']+1,result
    assert result['deferred_after_close']==result['fullscreen_tabs'],result
    assert result['browser_before']==result['browser_after'],result
    assert result['live_webcontents']==1,result


def run_web_settings_checks(endpoint,shell,work,controls,evidence,capture):
    from cdp_client import Client, get_json
    result={}
    evidence['web_settings_checks']=result
    def page(kind=None):
        pages=[item for item in get_json(endpoint+'/json/list') if item['type']=='page']
        if kind is not None:
            pages=[item for item in pages if dict(parse_qsl(urlparse(item['url']).query)).get('web')==kind]
        if len(pages)!=1:
            raise RuntimeError('Expected one live WebContents; popup adoption may still be in progress')
        return pages[0]
    def browser_identity():
        client=Client(get_json(endpoint+'/json/version')['webSocketDebuggerUrl'])
        try:pid=int(next(item['id'] for item in client.call('SystemInfo.getProcessInfo')['processInfo'] if item['type']=='browser'))
        finally:client.close()
        birth=shell("awk '{print $22}' /proc/"+str(pid)+'/stat').strip()
        assert birth.isdecimal(),'Browser identity disappeared'
        return {'pid':pid,'birth':birth}
    result['browser_before']=browser_identity()
    panel_height=controls.geometry.height
    toolbar_height=controls.geometry.toolbar
    tap=controls.tap
    result['geometry']={'panel_height':panel_height,'toolbar_height':toolbar_height}
    parsed=urlparse(page()['url'])
    assert parsed.path=='/settings-seat.html' and parsed.scheme=='http'
    def evaluate(expression,kind=None):
        client=Client(page(kind)['webSocketDebuggerUrl'])
        try:return client.call('Runtime.evaluate',{'expression':expression,'returnByValue':True})['result'].get('value')
        finally:client.close()
    def wait(predicate,label):
        deadline=time.monotonic()+12
        while time.monotonic()<deadline:
            try:
                value=predicate()
                if value:return value
            except (OSError,RuntimeError,StopIteration):pass
            time.sleep(.1)
        raise AssertionError(label)
    def query(sql):
        raw=shell('sqlite3 -readonly '+shlex.quote(work+'/chromium/browser.sqlite3')+' '+shlex.quote(sql)+'; echo QUERY_STATUS:$?').strip().splitlines()
        assert raw and raw[-1]=='QUERY_STATUS:0','Read-only settings query failed'
        return raw[:-1]
    def toggle(key,value,row):
        controls.open('web');controls.row('web',row,toggle=True)
        wait(lambda:query("SELECT value FROM profile_settings WHERE profile_id=1 AND key='"+key+"';")==[str(value)],key+' was not saved')
        controls.close()
    def fixture_button(kind=None):
        point=evaluate('(()=>{const r=document.querySelector("#popupButton").getBoundingClientRect();'
            'return {x:(r.x+r.width/2)*devicePixelRatio,y:(r.y+r.height/2)*devicePixelRatio,'
            'fullscreen:!!document.fullscreenElement};})()',kind)
        tap(point['x'],point['y']+(0 if point['fullscreen'] else toolbar_height))
    def navigate(kind,popup=False):
        query_args=dict(parse_qsl(parsed.query));query_args['web']=kind
        url=urlunparse(parsed._replace(query=urlencode(query_args)))
        client=Client(page()['webSocketDebuggerUrl'])
        try:client.call('Page.navigate',{'url':url})
        finally:client.close()
        wait(lambda:(page()['url']==url or popup and dict(parse_qsl(urlparse(page()['url']).query)).get('web')=='popup-target') and
             evaluate('document.readyState')=='complete','Owned Web settings fixture did not finish navigation')
    script_state="({ready:document.readyState,executed:document.documentElement.dataset.scriptExecuted??null,probe:typeof window.settingsProbe==='function'})"
    toggle('javascript_enabled',0,1)
    result['javascript_off']=wait(lambda:(value:=evaluate(script_state)) and value['ready']=='complete' and not value['probe'] and value,'JavaScript off did not stop page scripts')
    capture('web-javascript-off')
    toggle('javascript_enabled',1,1)
    result['javascript_on']=wait(lambda:(value:=evaluate(script_state)) and value['ready']=='complete' and value['probe'] and value,'JavaScript did not resume')
    toggle('autoplay_requires_gesture',1,2)
    navigate('autoplay')
    result['autoplay_gesture']=wait(lambda:(value:=evaluate('window.webSettingsState?.autoplay')) and value!='pending' and value,'Autoplay policy did not settle')
    toggle('autoplay_requires_gesture',0,2)
    result['autoplay_allowed']=wait(lambda:(value:=evaluate('window.webSettingsState?.autoplay')) and value!='pending' and value,'Allowed autoplay did not settle')
    result['initial_tabs']=int(query('SELECT count(*) FROM tabs WHERE profile_id=1;')[0])
    navigate('popup-source')
    wait(lambda:evaluate('window.webSettingsState?.popupAttempted'),'Popup fixture did not run')
    time.sleep(.8)
    result['blocked_tabs']=int(query('SELECT count(*) FROM tabs WHERE profile_id=1;')[0])
    assert result['blocked_tabs']==result['initial_tabs'],'Automatic popup bypassed enabled blocker'
    # Leave the popup fixture before toggling: the setting itself reloads a page.
    navigate('plain')
    toggle('block_popups',0,4)
    navigate('popup-source',True)
    result['popup_target']=wait(lambda:(value:=evaluate('window.webSettingsState?.kind'))=='popup-target' and value,'Disabling popup blocker did not open a logical tab')
    result['allowed_tabs']=wait(lambda:(count:=int(query('SELECT count(*) FROM tabs WHERE profile_id=1;')[0]))==result['initial_tabs']+1 and count,'Allowed popup was not persisted as one tab')
    capture('web-popup-allowed')
    toggle('block_popups',1,4)
    navigate('trusted-popup')
    fixture_button()
    wait(lambda:evaluate('window.webSettingsState?.kind')=='popup-target','Enabled blocker also blocked the physical user popup')
    result['trusted_popup']=evaluate('window.webSettingsState?.sourceTrusted')
    result['trusted_tabs']=wait(lambda:(count:=int(query('SELECT count(*) FROM tabs WHERE profile_id=1;')[0]))==result['initial_tabs']+2 and count,'Trusted popup was not persisted')
    capture('web-popup-trusted')
    navigate('fullscreen-popup')
    fixture_button()
    geometry="({fullscreen:!!document.fullscreenElement,height:innerHeight*devicePixelRatio,trusted:window.webSettingsState?.sourceTrusted})"
    result['fullscreen_before']=wait(lambda:(value:=evaluate(geometry)) and value['fullscreen'] and abs(value['height']-panel_height)<2 and value,'Physical Fullscreen did not expand the content area')
    fixture_button()
    wait(lambda:evaluate('window.webSettingsState?.kind')=='popup-target','Fullscreen user popup did not navigate')
    result['fullscreen_after']=wait(lambda:(value:=evaluate(geometry)) and not value['fullscreen'] and abs(value['height']-(panel_height-toolbar_height))<2 and value,'New logical tab retained the old Fullscreen toolbar state')
    result['fullscreen_tabs']=wait(lambda:(count:=int(query('SELECT count(*) FROM tabs WHERE profile_id=1;')[0]))==result['initial_tabs']+3 and count,'Fullscreen popup was not persisted')
    capture('web-popup-fullscreen-reset')
    navigate('deferred-popup')
    fixture_button()
    wait(lambda:evaluate('window.webSettingsState?.deferredReady','deferred-popup'),
         'Trusted click did not return a real blank window')
    def tab_count():
        return int(query('SELECT count(*) FROM tabs WHERE profile_id=1;')[0])
    result['deferred_before_commit']=tab_count()
    fixture_button('deferred-popup')
    target='deferred-popup-target'
    popup_state=('({trusted:window.webSettingsState?.sourceTrusted,'
                 'round_trip:window.webSettingsState?.openerRoundTrip||false,name:window.name})')
    result['deferred_popup']=wait(lambda:(value:=evaluate(popup_state,target)) and value['round_trip'] and value,
                                  'Deferred popup lost its WindowProxy or opener')
    result['deferred_tabs']=wait(lambda:(count:=tab_count())==result['fullscreen_tabs']+1 and count,
                                 'Deferred popup was not persisted as one tab')
    capture('web-popup-deferred')
    fixture_button(target)
    result['deferred_after_close']=wait(lambda:(count:=tab_count())==result['fullscreen_tabs'] and count,
                                        'Closing the scripted popup left its logical tab behind')
    result['browser_after']=browser_identity()
    result['live_webcontents']=len([item for item in get_json(endpoint+'/json/list') if item['type']=='page'])
    validate_observations(result,panel_height,toolbar_height)
    result['verified']=True
