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
"""Real native Profile controls; CDP only reads state/navigates fixture URLs."""
import json
import re
import shlex
import time
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from cdp_client import Client, get_json
from native_profile_geometry import ProfileGeometry
from native_session_readiness import read_optional_session_text


def completed_marker_write(value,marker):
    return (isinstance(value,dict) and value.get('db')==marker and
        type(value.get('clicks')) is int and value['clicks']==1 and
        type(value.get('completedWrites')) is int and value['completedWrites']==1)


def profile_restart_ready(shell,work,session):
    ready=read_optional_session_text(shell,work+'/browser-ready')
    if ready is None or ready.strip()!=session:return False
    permission=read_optional_session_text(shell,work+'/input-enabled')
    return permission is not None and permission.strip()=='1'


def run_profile_checks(endpoint, round_number, url, shell, inject, work, owner, session, evidence, capture, privacy=False, extended=False,
                       geometry=None, enter_name=None, first_party=False, capture_before_create=False):
    assert not first_party or (privacy and extended)
    assert round_number or callable(enter_name),'Provide an explicit measured system-keyboard actor'
    q=shlex.quote
    geometry=geometry or ProfileGeometry()
    checks=evidence.setdefault('profile_checks',[])
    def read():
        page=next(item for item in get_json(endpoint+'/json/list') if item['type']=='page')
        client=Client(page['webSocketDebuggerUrl'])
        try:return client.call('Runtime.evaluate',{'expression':'window.dataProbe?.()','returnByValue':True})['result'].get('value')
        finally:client.close()
    def wait(predicate,label,seconds=15):
        deadline=time.monotonic()+seconds
        while time.monotonic()<deadline:
            try:
                value=predicate()
                if value:return value
            except (OSError,RuntimeError,StopIteration):pass
            time.sleep(.1)
        raise AssertionError(label)
    def tap(x,y):
        x,y=geometry.raw(x,y)
        inject(f'tap {x} {y}')
    def menu():tap(*geometry.button(4))
    def row(index):tap(*geometry.row(index))
    def profiles():
        menu();tap(*geometry.menu(3))
        time.sleep(.2)
    def loaded():
        matches=re.findall(r'Pen session loaded profile=(\d+) tabs=',shell('cat '+q(work+'/chromium.log')))
        return int(matches[-1]) if matches else None
    def switch(row,expected):
        before=loaded()
        profiles();tap(*geometry.row(row))
        wait(lambda:loaded()==expected and profile_restart_ready(shell,work,session),'Profile restart did not return ready/input')
        assert shell("awk '{print $22}' /proc/"+owner['pid']+'/stat').strip()==owner['starttime'],'Profile replaced supervisor'
        checks.append({'from':before,'to':expected,'session_preserved':True})
    def navigate(marker,third_attempt=None):
        parsed=urlparse(url);query=dict(parse_qsl(parsed.query));query['marker']=marker
        if third_attempt:query['thirdAttempt']=third_attempt
        target=urlunparse(parsed._replace(query=urlencode(query)))
        page=next(item for item in get_json(endpoint+'/json/list') if item['type']=='page')
        client=Client(page['webSocketDebuggerUrl'])
        try:client.call('Page.navigate',{'url':target})
        finally:client.close()
        wait(lambda:(value:=read()) and value['ready'] and value['url']==target,'Fixture navigation did not complete')
    def first_party_check(value,marker,attempted=False,attempt_value=None):
        if not first_party:return
        from native_privacy_storage_checks import validate_first_party
        validate_first_party(value,marker,attempted,attempt_value)
        evidence.setdefault('first_party_controls',[]).append(dict(profile=loaded(),marker=marker,observation=value['firstParty']))
    def expect(marker,attempted=False):
        value=wait(lambda:(value:=read()) and value['ready'] and value,'Fixture is not ready')
        assert not value['error'],value
        assert (value['cookie'],value['storage'],value['db'])==(marker,marker,marker),value
        if extended:
            from native_privacy_storage_checks import validate_site_storage
            validate_site_storage(value,marker)
        first_party_check(value,marker,attempted)
        checks.append({'data_profile':loaded(),'cookie':value['cookie'],'storage':value['storage'],
                       'indexeddb':value['db'],'marker':value['marker'],
                       'site_storage':{key:value.get(key) for key in ('secure','cacheKeys','cacheMarker','workers')} if extended else None})
        return value
    def write(marker):
        tap(*geometry.fixture_write())
        value=wait(lambda:(value:=read()) and completed_marker_write(value,marker) and value,'Physical marker write did not complete')
        assert value['trusted'] and value['clicks']==1,value
        expect(marker,attempted=True)

    if round_number:
        assert loaded()==1
        value=expect('base')
        checks.append({'home_reentry':True,'cookie':value['cookie'],'storage':value['storage'],'indexeddb':value['db']})
        return
    assert loaded()==1,'Trial requires the fresh default test Profile'
    expect(None);write('base')
    profiles()
    if capture_before_create:capture('profiles-before-create')
    row(2)
    def request():
        raw=shell('cat '+q(work+'/keyboard/requests/current.json')+' 2>/dev/null || true').strip()
        if not raw:return None
        value=json.loads(raw)
        return value if value.get('kind')=='new_profile' and value.get('session')==session else None
    keyboard=wait(request,'Native new-Profile editor did not request keyboard')
    expected_name=enter_name(keyboard)
    assert isinstance(expected_name,str) and 1<=len(expected_name)<=20
    wait(lambda:('Pen keyboard completion id='+keyboard['id']+' status=confirmed') in shell('cat '+q(work+'/chromium.log')) and
         shell('cat '+q(work+'/input-enabled')).strip()=='1','Chinese Profile confirmation did not return')
    name=shell('sqlite3 -readonly '+q(work+'/chromium/browser.sqlite3')+' '+q('SELECT name FROM profiles WHERE id=2;')+'; echo NAME_STATUS:$?').strip().splitlines()
    evidence['profile_name_observation']=dict(matches_expected=name==[expected_name,'NAME_STATUS:0'],
        row_count=max(0,len(name)-1),expected_utf16_units=len(expected_name.encode('utf-16-le'))//2,
        observed_utf16_units=[len(value.encode('utf-16-le'))//2 for value in name[:-1]])
    assert name==[expected_name,'NAME_STATUS:0'], 'Natural keyboard did not create the expected Chinese Profile'
    capture('profiles-created')
    menu()
    switch(1,2);navigate('named');expect(None);write('named')
    switch(0,1);expect('base')
    if privacy:
        def query(sql):
            raw=shell('sqlite3 -readonly '+q(work+'/chromium/browser.sqlite3')+' '+q(sql)+'; echo QUERY_STATUS:$?').strip().splitlines()
            assert raw[-1]=='QUERY_STATUS:0','Read-only privacy audit failed'
            return raw[:-1]
        def settings_policy(value):
            menu();tap(*geometry.menu(4));row(0);row(value)
            wait(lambda:query("SELECT value FROM profile_settings WHERE profile_id=1 AND key='cookie_policy';")==[str(value)],'Cookie policy was not saved')
            capture('cookie-policy-'+str(value));menu()
        def third_party(allowed,attempted=True,attempt_value='fixture'):
            from native_privacy_storage_checks import validate_third_party
            value=wait(lambda:(value:=read()) and (value.get('thirdParty') or {}).get('attempted') is attempted and value,'Third-party frame did not report')
            validate_third_party(value,allowed,attempted,attempt_value)
            evidence.setdefault('third_party_controls',[]).append({'profile':loaded(),'frame':value['thirdParty']})
        if extended:
            third_party(True,False)
            settings_policy(1);expect('base');third_party(False,False)
            navigate('base','blocked');write('base');third_party(False,True,'blocked')
            settings_policy(0);expect('base');third_party(True,False)
        menu();tap(*geometry.menu(0))  # Add current page bookmark.
        wait(lambda:query('SELECT count(*) FROM bookmarks WHERE profile_id=1;')==['1'],'Native bookmark was not saved')
        menu()
        settings_policy(2)
        denied=wait(lambda:(value:=read()) and value['ready'] and value['cookie'] is None and value,'Accept-never still exposed the persistent Cookie')
        first_party_check(denied,None)
        navigate('blocked');tap(*geometry.fixture_write())
        blocked=wait(lambda:(value:=read()) and completed_marker_write(value,'blocked') and value,'Blocked-cookie fixture write did not finish')
        assert blocked['trusted'] and blocked['cookie'] is None and blocked['storage']=='blocked' and not blocked['error'],blocked
        first_party_check(blocked,None,True,'blocked')
        settings_policy(0)
        restored=wait(lambda:(value:=read()) and value['ready'] and value['cookie']=='base' and value,'Accept-all did not restore the prior Cookie')
        assert restored['storage']==restored['db']=='blocked',restored
        first_party_check(restored,'base')
        history=int(query('SELECT count(*) FROM visits WHERE profile_id=1;')[0])
        menu();tap(*geometry.menu(4));row(1);row(1)  # Privacy -> clear site -> confirm.
        cleared=wait(lambda:(value:=read()) and value['ready'] and
            (value['cookie'],value['storage'],value['db'])==(None,None,None) and value,'Current Profile site data was not cleared')
        assert not cleared['error'],cleared
        first_party_check(cleared,None)
        if extended:
            from native_privacy_storage_checks import validate_site_storage
            validate_site_storage(cleared,None)
            third_party(False,False)
            evidence['extended_privacy_checks']={'worker_and_cache_cleared':True,'third_party_dom_and_request_blocked':True,
                'read_only_child_after_clear_empty':True,'real_loopback_secure_context':True}
        capture('privacy-cleared');menu()
        assert int(query('SELECT count(*) FROM visits WHERE profile_id=1;')[0])>=history,'Site clear deleted browser history'
        assert query('SELECT count(*) FROM bookmarks WHERE profile_id=1;')==['1'],'Site clear deleted browser bookmarks'
        switch(1,2);expect('named')
        switch(0,1);expect(None);navigate('base');write('base')
        evidence['privacy_checks']={'cookie_never_blocks_reads_and_write':True,'cookie_all_restores_prior_value':True,
            'current_profile_site_data_cleared':True,'other_profile_unchanged':True,'history_and_bookmarks_retained':True,
            'third_party_network_policy_accepted':extended}
    switch(2,0);navigate('guest');expect(None);write('guest')
    switch(0,1);expect('base')
    switch(2,0);navigate('guest');expect(None)
    switch(1,2);expect('named')
    profiles()
    # Scroll the Profiles list to its fixed bottom, then open Manage Active.
    def scroll_bottom(count):
        points=geometry.bottom_drag(count)
        if points:
            for _ in range(2):inject('drag '+' '.join(map(str,points))+' 12 500')
    scroll_bottom(5)
    capture('profiles-bottom');tap(*geometry.row(4,5,bottom=True))
    scroll_bottom(6)
    capture('manage-bottom');tap(*geometry.row(5,6,bottom=True));row(1)
    wait(lambda:loaded()==1 and shell('cat '+q(work+'/input-enabled')).strip()=='1','Deleting owned Profile did not return default')
    expect('base')
    switch(1,0);navigate('guest');expect(None);write('guest')
    checks.append({'created_keyboard_id':keyboard['id'],'deleted_owned_profile':2,'guest_reentry_empty':True,
                   'diagnostic_navigation_only':True,'home_exit_from_guest':True})
    if first_party:evidence['first_party_cookie_checks']={
        'accept_never_omits_request_cookie':True,'accept_never_rejects_server_cookie':True,
        'accept_all_restores_original_cookie':True,'profile_and_guest_isolation':True}


def audit_profile_files(work,shell,first_party=False):
    q=shlex.quote
    assert not shell('pidof pen_browser weston browser-supervisor || true').strip(),'Audit must run after browser shutdown'
    directory=work+'/chromium'
    database=directory+'/browser.sqlite3'
    query="SELECT count(*) FROM profiles; SELECT value FROM meta WHERE key='active_profile_id'; SELECT count(*) FROM profiles WHERE id=2; SELECT count(*) FROM tabs WHERE profile_id=0; SELECT count(*) FROM visits WHERE profile_id=0; SELECT count(*) FROM bookmarks WHERE profile_id=0;"
    rows=shell('sqlite3 -readonly '+q(database)+' '+q(query)).replace('\r','').strip().splitlines()
    assert rows==['1','1','0','0','0','0'],rows
    assert shell('test -e '+q(directory+'/profiles/p2')+' && echo stale || echo removed').strip()=='removed'
    guest=shell('find '+q(directory+'/profiles/guest')+' -type f 2>/dev/null || true').strip()
    assert not guest,'Guest wrote persistent site files'
    key=directory+'/profiles/p1/site-data/CookieKey'
    cookie=directory+'/profiles/p1/site-data/Network/Cookies'
    modes={name:shell('stat -c %a '+q(path)).strip() for name,path in (('database',database),('key',key),('cookies',cookie))}
    assert all(mode=='600' for mode in modes.values()),modes
    cookie_row=shell('sqlite3 -readonly '+q(cookie)+' '+q("SELECT length(value),length(encrypted_value) FROM cookies WHERE name='pen_profile_probe';")).strip()
    plaintext,encrypted=map(int,cookie_row.split('|'))
    assert plaintext==0 and encrypted>0,'Synthetic persistent Cookie is not encrypted'
    server_cookie=None
    if first_party:
        raw=shell('sqlite3 -readonly '+q(cookie)+' '+q("SELECT is_httponly,length(value),length(encrypted_value) FROM cookies WHERE name='pen_server_probe';")).strip()
        httponly,plain,cipher=map(int,raw.split('|'))
        assert httponly==1 and plain==0 and cipher>0,'Persistent server Cookie is not HttpOnly/encrypted'
        server_cookie=dict(httponly=True,plaintext_bytes=plain,encrypted_bytes=cipher)
    return {'profiles':1,'active_profile':1,'deleted_profile_absent':True,'guest_persistent_files':0,
            'guest_browser_rows':0,'permissions':modes,'encrypted_cookie_bytes':encrypted,'read_only_after_shutdown':True,
            **({'server_cookie':server_cookie} if first_party else {})}
