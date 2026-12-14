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
"""Natural global-keyboard long-field edits, observed by ordinary title storage."""
import json
import re
import shlex
import time


def decode_long_title(title,token,last,view=(960,222)):
    if not title.startswith('PENLONG1:'):return None
    assert len(title)<=2048,'Unbounded long-field metadata'
    state=json.loads(title[len('PENLONG1:'):])
    assert type(state['v']) is int and state['v']==1 and state['s']==token
    assert type(state['n']) is int and max(1,last)<=state['n']<=128
    assert view in ((960,222),(568,1130)),'Unmeasured long-field viewport'
    assert state['view']==list(view) and all(type(v) is int for v in state['view'])
    assert type(state['maxlength']) is int and state['maxlength']==8192
    assert type(state['units']) is int and 0<=state['units']<=8192
    assert type(state['inputs']) is int and 0<=state['inputs']<=32
    assert all(type(state[k]) is bool for k in ('initial','appended','trusted'))
    assert isinstance(state['selection'],list) and len(state['selection'])==2
    assert all(type(v) is int and 0<=v<=state['units'] for v in state['selection'])
    from ordinary_capture_frame_checks import rectangle
    rectangle(state['rect'],state['view'])
    return state


def validate_long_edit(before,after,action):
    assert action in ('unchanged-confirm','append-confirm','cancel')
    assert after['trusted'],'No trusted native edit'
    if action=='unchanged-confirm':
        assert after['initial'] and after['units']==5000 and after['inputs']==0, \
            'Natural confirmation truncated or changed the initial long value'
    elif action=='append-confirm':
        assert after['appended'] and after['units']==5001 and after['inputs']>before['inputs'], \
            'Global keyboard did not preserve the expected valid long edit'
    else:
        assert (after['units'],after['initial'],after['appended'],after['inputs'])==\
            (before['units'],before['initial'],before['appended'],before['inputs']), 'Global cancellation modified the long field'
    assert after['selection']==[after['units']]*2,'Native end caret was not retained'


def run_ordinary_ime_long(shell,inject,work,session,token,trial,track_request,opened,terminal):
    q=shlex.quote;last=0
    result=dict(completed=False,no_cdp=True,no_capture_endpoint=True,raw_text_logged=False,
        observation='Ordinary BrowserStore title, trusted native events and natural system terminals',steps=[])
    trial['ime_long']=result
    def log():return shell('cat '+q(work+'/chromium.log'))
    def read():
        nonlocal last
        value=decode_long_title(shell('sqlite3 -readonly -cmd '+q('.timeout 500')+' '+q(work+'/chromium/browser.sqlite3')+' '+
            q('SELECT title FROM tabs WHERE profile_id=1 AND active=1;')),token,last)
        if value:last=value['n']
        return value
    def wait(test,label,seconds=15):
        until=time.monotonic()+seconds
        while time.monotonic()<until:
            value=test()
            if value:return value
            time.sleep(.1)
        result['failure_state']=read();raise AssertionError(label)
    initial=wait(read,'No trustworthy ordinary long-field page')
    assert initial['initial'] and initial['units']==5000 and not initial['inputs']
    requests=[]
    for action in ('unchanged-confirm','append-confirm','cancel'):
        before=read();offset=int(shell('stat -c %s /userdata/applog/YD_PEN_APP.log'));native_offset=len(log())
        x,y,w,h=before['rect'];inject(x+w/2,44+y+h/2)
        def request():
            raw=shell('cat '+q(work+'/keyboard/requests/current.json')+' 2>/dev/null || true')
            value=json.loads(raw) if raw else None
            return value if value and value.get('session')==session and value.get('kind')=='web_input' else None
        active=wait(request,'No native long-field keyboard request');track_request(active)
        assert active['id'] not in requests;requests.append(active['id'])
        assert len(active['text'])==before['units'] and active['maxlength']==active['htmlMaxlength']==8192
        assert active['inputType']=='EnUSPreferred' and active['selectionUnit']=='utf16'
        assert [active['selectionStart'],active['selectionEnd']]==[before['units']]*2
        def app_log():
            assert int(shell('stat -c %s /userdata/applog/YD_PEN_APP.log'))>=offset
            return shell('tail -c +'+str(offset+1)+' /userdata/applog/YD_PEN_APP.log')
        accepted=wait(lambda:opened(app_log(),active['id'],'web_input'),'No exact-request global call acceptance')
        wait(lambda:re.search(r'keyboard backend ready backend=global evidence=page_hide id='+re.escape(active['id'])+r'(?=\s|$)',app_log()),
            'No measured global keyboard display evidence; do not inject into a bare browser')
        assert shell('cat '+q(work+'/input-enabled'))=='0'
        enables=shell('cat '+q(work+'/weston.log')).count('Pen diagnostic touch gate: enabled reason=clear')
        if action!='unchanged-confirm':inject(225,912,raw=True)
        expected='cancelled' if action=='cancel' else 'confirmed'
        inject(*( (148,925) if expected=='cancelled' else (339,64) ),raw=True)
        evidence=wait(lambda:terminal(app_log(),log()[native_offset:],active['id'],expected),'No natural long-field terminal')
        from native_ime_limit_checks import scene_gate_ready
        wait(lambda:shell('cat '+q(work+'/input-enabled'))=='1' and
            scene_gate_ready(shell('cat '+q(work+'/weston.log')),enables),'Long-field IME did not release scene authority')
        track_request(None)
        options=re.findall(r'keyboard global startTextEdit string uuid '+re.escape(accepted['uuid'])+
            r' maxlength=([0-9]+) units=([0-9]+)(?=\s|$)',app_log())
        assert len(options)<=1,'Repeated forwarded options for one UUID'
        forwarded=dict(maxlength=int(options[0][0]),units=int(options[0][1])) if options else None
        after=read();result['steps'].append(dict(action=action,id=active['id'],before=before,after=after,
            native_hint=active['maxlength'],initial_units=len(active['text']),terminal=evidence,forwarded_options=forwarded))
        if forwarded:assert forwarded==dict(maxlength=8192,units=before['units']),'Actual global options differ from the native request'
        validate_long_edit(before,after,action)
        assert not request(),'Completed long-field keyboard request remains live'
    result['completed']=True
