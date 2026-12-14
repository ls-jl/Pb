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
"""Real native GPU toggles, exact supervisor generations and persistent state."""
import json
import re
import shlex
import time
from urllib.parse import parse_qsl,urlencode,urlparse,urlunparse

from cdp_client import Client,get_json
from native_process_sample import stat_identity
from native_profile_geometry import ProfileGeometry
from native_settings_controls import SettingsControls
from native_session_readiness import read_optional_session_text


def generation_records(log,session):
    assert re.fullmatch('[0-9a-f]{32}',session)
    records=[]
    for line in log.splitlines():
        if not line.startswith('Pen generation completed: '):continue
        match=re.fullmatch(r'Pen generation completed: session=([0-9a-f]{32}) generation=(\d+) browser_code=(-?\d+) result=(-?\d+) presented=([01]) released=([01])',line)
        assert match,'Malformed native generation receipt'
        if match[1]==session:
            records.append(dict(generation=int(match[2]),browser_code=int(match[3]),result=int(match[4]),
                presented=match[5]=='1',released=match[6]=='1'))
    assert [r['generation'] for r in records]==list(range(1,len(records)+1)), 'Missing/duplicate native generation receipt'
    return records


def validate_transition(before,after,receipt):
    assert before['session']==after['session'] and before['owner']==after['owner']
    assert after['generation']==before['generation']+1, 'Unexpected restart/fallback generation'
    for role in ('browser','weston'):
        assert before[role]!=after[role],role+' did not restart'
    assert receipt==dict(generation=before['generation'],browser_code=73,result=73,presented=True,released=True),receipt


def validate_renderer_identity(observed,identity):
    assert observed['session']==identity['session']
    assert observed['generation']==identity['generation']
    assert (str(observed['browser_pid']),observed['browser_birth'])==(identity['browser']['pid'],identity['browser']['birth'])
    assert (str(observed['supervisor_pid']),observed['supervisor_birth'])==(identity['owner']['pid'],identity['owner']['starttime'])
    assert observed['miniapp_jsapi_observed'],'Preference or raw packet alone is not a JSAPI observation'

def validate_webgl_scanout(image):
    # The owned fixture's24px bottom-right canvas becomes top-left after180deg.
    assert image.size==(568,1210),'Wrong retained framebuffer geometry'
    points=((8,8),(11,11),(14,8),(8,14),(14,14))
    pixels=[image.getpixel(point) for point in points]
    assert all(len(pixel)==3 and 0<=pixel[0]<=255 and abs(pixel[1]-102)<=4 and abs(pixel[2]-179)<=4
        for pixel in pixels),'Actual WebGL color is missing from retained scanout'
    return dict(points=points,rgb=pixels,rotation=180,source='owned_data_fixture_webgl_canvas')


def run_gpu_restart_checks(endpoint,url,shell,inject,work,runtime,owner,session,evidence,capture,scope,renderer_observer=None):
    controls=SettingsControls(inject,ProfileGeometry(568,1210,180,(0,568,0,1210)))
    q=shlex.quote
    result={'steps':[],'verified':False}
    evidence['native_gpu_restart']=result
    def wait(predicate,label):
        end=time.monotonic()+25
        while time.monotonic()<end:
            try:
                value=predicate()
                if value:return value
            except (OSError,RuntimeError,StopIteration):pass
            time.sleep(.1)
        raise AssertionError(label)
    def target():
        pages=[v for v in get_json(endpoint+'/json/list') if v['type']=='page']
        assert len(pages)==1,'Expected one active WebContents'
        return pages[0]
    def evaluate(expression):
        client=Client(target()['webSocketDebuggerUrl'])
        try:return client.call('Runtime.evaluate',{'expression':expression,'returnByValue':True})['result'].get('value')
        finally:client.close()
    def read():return evaluate('window.dataProbe?.()')
    def query(sql):
        return shell('sqlite3 -readonly '+q(work+'/chromium/browser.sqlite3')+' '+q(sql)).splitlines()
    def saved():
        return dict(tabs=query('SELECT logical_id,position,url,title,active FROM tabs WHERE profile_id=1 ORDER BY position'),
            navigation=query('SELECT t.logical_id,n.kind,n.position,n.url FROM tab_navigation n JOIN tabs t ON t.id=n.tab_id WHERE t.profile_id=1 ORDER BY t.position,n.kind,n.position'),
            bookmarks=query('SELECT url,title FROM bookmarks WHERE profile_id=1 ORDER BY url'),
            visits=query("SELECT DISTINCT url FROM visits WHERE profile_id=1 AND url LIKE 'http://127.0.0.1:49153/data-seat.html%' ORDER BY url"),
            profile=query('SELECT id,name,is_default FROM profiles ORDER BY id'))
    def live(pid,exe):
        assert shell('readlink /proc/'+pid+'/exe')==exe
        before=stat_identity(shell('cat /proc/'+pid+'/stat'))
        assert before['state'] not in ('T','t','Z','X')
        return {'pid':pid,'birth':before['birth']}
    def identity(expected):
        def text(name):
            value=read_optional_session_text(shell,work+'/'+name)
            return None if value is None else value.strip()
        if text('browser-ready')!=session or text('input-enabled')!='1':return None
        if text('gpu-profile')!=expected:return None
        assert live(owner['pid'],runtime+'/browser-supervisor')['birth']==owner['starttime']
        browsers=[]
        for pid in shell('pidof pen_browser').split():
            if shell('readlink /proc/'+pid+'/exe')!=runtime+'/pen_browser':continue
            command=shell("tr '\\000' ' ' < /proc/"+pid+'/cmdline').split()
            if any(arg.startswith('--type=') for arg in command):continue
            assert '--pen-session='+session in command
            generations=[v.split('=',1)[1] for v in command if v.startswith('--pen-control-generation=')]
            assert len(generations)==1 and generations[0].isdecimal()
            browsers.append((live(pid,runtime+'/pen_browser'),int(generations[0]),command))
        assert len(browsers)==1
        browser,generation,command=browsers[0]
        weston=[live(pid,runtime+'/weston') for pid in shell('pidof weston').split()
                if shell('readlink /proc/'+pid+'/exe')==runtime+'/weston']
        assert len(weston)==1
        assert shell('cat '+q(work+'/capture-endpoint'))==f'/run/pen-browser-{session}-{generation}/capture.sock'
        return dict(session=session,owner=owner,generation=generation,browser=browser,weston=weston[0],
            resume_session='--pen-resume-session' in command)
    def gpu_state(expected):
        client=Client(get_json(endpoint+'/json/version')['webSocketDebuggerUrl'])
        try:information=client.call('SystemInfo.getInfo')['gpu']
        finally:client.close()
        assert (information['featureStatus']['gpu_compositing']=='enabled')==(expected=='gpu')
        mapping=scope('scoped' if expected=='gpu' else 'cpu')
        if expected=='gpu':
            before=wait(lambda:(v:=evaluate('window.gpuResult')) and v['verified'] and 'Mali' in v['renderer'] and v,'No actual Mali WebGL')
            after=wait(lambda:(v:=evaluate('window.gpuResult')) and v['frames']>before['frames']+10 and v,'WebGL stopped after GPU restart')
        else:before=after=None
        return dict(information=information,scope=mapping,webgl_before=before,webgl_after=after)
    value=wait(lambda:(v:=read()) and v['ready'] and not v['error'] and v,'Owned data fixture not ready')
    assert (value['cookie'],value['storage'],value['db'])==(None,None,None)
    controls.open('appearance');controls.row('appearance',1,toggle=True);controls.close()
    controls.tap(*controls.geometry.fixture_write())
    wait(lambda:(v:=read()) and v['trusted'] and v['clicks']==1 and v['cookie']==v['storage']==v['db']=='base','Physical site-data write failed')
    controls.tap(*controls.geometry.button(4));controls.tap(*controls.geometry.menu(0));controls.close()
    for index in (2,3):
        controls.tap(*controls.geometry.button(2));controls.tap(*controls.geometry.button(3))
        wait(lambda:len(query('SELECT logical_id FROM tabs WHERE profile_id=1'))==index,'New logical tab not saved')
        parsed=urlparse(url);args=dict(parse_qsl(parsed.query));args['slot']=str(index)
        destination=urlunparse(parsed._replace(query=urlencode(args)))
        client=Client(target()['webSocketDebuggerUrl'])
        try:client.call('Page.navigate',{'url':destination})
        finally:client.close()
        wait(lambda:(v:=read()) and v['ready'] and v['url']==destination,'Owned tab navigation did not finish')
    controls.open('startup');controls.row('startup',3,toggle=True);controls.close()
    wait(lambda:query("SELECT value FROM profile_settings WHERE profile_id=1 AND key='restore_tabs'")==['0'],'Native restore-tabs preference not saved')
    # The state save timer is250ms; require a matching persisted active URL.
    wait(lambda:any(destination in v and v.endswith('|1') for v in saved()['tabs']),'Active navigation was not persisted')
    baseline=saved();assert len(baseline['tabs'])==3 and len(baseline['bookmarks'])==1
    result['baseline']=baseline
    previous=wait(lambda:identity('gpu'),'Initial GPU identity unavailable')
    assert previous['generation']==1
    result['initial']={'identity':previous,'gpu':gpu_state('gpu')}
    if renderer_observer:
        observed=renderer_observer(previous,'gpu',result['initial']['gpu']['scope'])
        validate_renderer_identity(observed,previous)
        result['initial']['renderer']=observed
    for preference,profile,stored in (('off','cpu-off','0'),('auto','gpu','1')):
        controls.open('appearance');capture('gpu-before-'+preference)
        began=time.monotonic();controls.row('appearance',3,toggle=True)
        current=wait(lambda:(v:=identity(profile)) and v['generation']>previous['generation'] and v,'No new native GPU restart presentation')
        records=generation_records(shell('cat '+q(work+'/chromium.log')),session)
        validate_transition(previous,current,records[-1]);assert current['resume_session']
        assert query("SELECT value FROM meta WHERE key='gpu_acceleration'")==[stored]
        assert shell('cat '+q(work+'/gpu-mode'))==preference
        observed=wait(lambda:(v:=read()) and v['ready'] and v['url']==destination and v,'GPU switch lost the active URL')
        assert observed['cookie']==observed['storage']==observed['db']=='base' and not observed['error']
        assert saved()==baseline,'GPU switch changed logical tabs/navigation/Profile/bookmark'
        for role in ('browser','weston'):
            old=previous[role]
            raw=shell('cat /proc/'+old['pid']+'/stat 2>/dev/null || true')
            assert not raw or stat_identity(raw)['birth']!=old['birth'],'Old native child still alive'
        result['steps'].append(dict(preference=preference,identity=current,terminal=records[-1],
            actual=gpu_state(profile),elapsed_seconds=round(time.monotonic()-began,3),site=observed))
        if renderer_observer:
            observed=renderer_observer(current,profile,result['steps'][-1]['actual']['scope'])
            validate_renderer_identity(observed,current)
            result['steps'][-1]['renderer']=observed
        previous=current
    controls.open('appearance');capture('gpu-restored');controls.close()
    result['verified']=True
