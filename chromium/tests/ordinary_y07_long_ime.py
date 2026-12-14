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
"""Ordinary Y07 long-field edits from measured public keys, not file injection."""
import json
import re
import shlex
import time

from native_ime_limit_checks import scene_gate_ready
from native_y07_chinese_keyboard import same_keys,validate_reference
from native_y07_keyboard_layout import literal_q_candidate_matches,LITERAL_Q_REGION,LITERAL_Q_SHA256
from ordinary_ime_long_checks import decode_long_title,validate_long_edit
from app_log_window import AppLogWindow


def run_y07_long_ime(shell,tap,capture,output,reference,work,session,token,row,track_request):
    q=shlex.quote;last=0;active=None
    result=dict(completed=False,backend='textarea',composition_accepted=False,
        noncollapsed_selection_accepted=False,natural_terminal_accepted=False,
        raw_text_logged=False,reference=validate_reference(reference),steps=[])
    row['ime_long']=result
    def log():return shell('cat '+q(work+'/chromium.log'))
    def read():
        nonlocal last
        value=decode_long_title(shell('sqlite3 -readonly -cmd '+q('.timeout 500')+' '+
            q(work+'/chromium/browser.sqlite3')+' '+q('SELECT title FROM tabs WHERE profile_id=1 AND active=1;')),
            token,last,(568,1130))
        if value:last=value['n']
        return value
    def current():
        raw=shell('cat '+q(work+'/keyboard/requests/current.json')+' 2>/dev/null || true')
        return json.loads(raw) if raw else None
    def wait(test,label):
        until=time.monotonic()+15
        while time.monotonic()<until:
            value=test()
            if value:return value
            time.sleep(.1)
        result['failure_state']=read();raise AssertionError(label)
    def key(point):
        value=current()
        assert active and value and value['id']==active['id'] and value.get('session')==session,'Stale long-field editor'
        assert shell('cat '+q(work+'/input-enabled'))=='0','Keyboard no longer owns the scene'
        tap(*point)
    def screenshot(name):
        capture(name)
        return output/name
    initial=wait(read,'No ordinary Y07 long-field metadata')
    validate_long_edit(initial,initial,'unchanged-confirm')
    requests=[]
    for index,action in enumerate(('unchanged-confirm','append-confirm','delete-cancel')):
        before=read();bridge_window=AppLogWindow(shell)
        result.setdefault('app_log_windows',[]).append(bridge_window.record)
        native_offset=len(log());opens=log().count('Pen keyboard request id=')
        assert not current(),'Previous long-field session remains live'
        x,y,w,h=before['rect'];tap(x+w/2,80+y+h/2)
        active=wait(current,'No ordinary Y07 long-field request');track_request(active)
        assert active['id'] not in requests and active['session']==session and active['kind']=='web_input'
        requests.append(active['id'])
        assert len(active['text'])==before['units'] and active['maxlength']==active['htmlMaxlength']==8192
        assert active['inputType']=='EnUSPreferred' and active['selectionUnit']=='utf16'
        assert [active['selectionStart'],active['selectionEnd']]==[before['units']]*2
        def bridge():
            return bridge_window.read()
        wait(lambda:'keyboard textarea panel observed id='+active['id'] in bridge(),
            'No exact-request textarea display evidence')
        assert 'keyboard global request id='+active['id'] not in bridge(),'Two backends opened'
        assert shell('cat '+q(work+'/input-enabled'))=='0'
        name='long-'+str(index)+'-keyboard.png'
        assert same_keys(screenshot(name),reference/'owned-keyboard.png'),'Unknown long-field keyboard layout'
        preview=before
        if action=='append-confirm':
            key((27,778))
            until=time.monotonic()+1
            while time.monotonic()<until and not read()['appended']:time.sleep(.1)
            direct=read()['appended']
            if not direct:
                candidate='long-'+str(index)+'-candidate.png';screenshot(candidate)
                from PIL import Image
                with Image.open(output/candidate) as frame:
                    assert literal_q_candidate_matches(frame.convert('RGB')),'Unverified literal q candidate'
                result.update(literal_q_region=LITERAL_Q_REGION,literal_q_sha256=LITERAL_Q_SHA256)
                key((27,696))
            result['literal_key_delivered_directly']=direct
            preview=wait(lambda:(value:=read()) and value['appended'] and value['units']==5001 and value,
                'Long-field append did not arrive before confirmation')
            validate_long_edit(before,preview,'append-confirm')
        elif action=='delete-cancel':
            key((530,962))
            preview=wait(lambda:(value:=read()) and value['initial'] and value['units']==5000 and
                value['inputs']>before['inputs'] and value,'Long-field deletion did not arrive before cancellation')
            assert preview['trusted'] and preview['selection']==[5000,5000]
        enabled=shell('cat '+q(work+'/weston.log')).count('Pen diagnostic touch gate: enabled reason=clear')
        status='cancelled' if action=='delete-cancel' else 'confirmed'
        assert not re.search(r'Pen keyboard completion id='+re.escape(active['id'])+r'(?=\s|$)',log()[native_offset:]),'Unexpected early terminal'
        key((142,24) if status=='cancelled' else (426,24))
        wait(lambda:re.findall(r'Pen keyboard completion id='+re.escape(active['id'])+r' status=(\S+)',
            log()[native_offset:]),'No owned long-field terminal')
        assert re.findall(r'Pen keyboard completion id='+re.escape(active['id'])+r' status=(\S+)',log()[native_offset:])==[status]
        wait(lambda:shell('cat '+q(work+'/input-enabled'))=='1' and not current() and
            scene_gate_ready(shell('cat '+q(work+'/weston.log')),enabled),'Long-field scene authority did not return')
        after=read()
        validate_long_edit(preview if status=='cancelled' else before,after,
            'cancel' if status=='cancelled' else action)
        assert log().count('Pen keyboard request id=')==opens+1,'Long-field keyboard reopened without a new touch'
        result['steps'].append(dict(action=action,id=active['id'],before=before,preview=preview,after=after,
            native_hint=active['maxlength'],initial_units=len(active['text']),terminal=status,
            owned_action=True,incremental_before_terminal=action!='unchanged-confirm',keyboard_snapshot=name))
        active=None;track_request(None)
    result['completed']=True
