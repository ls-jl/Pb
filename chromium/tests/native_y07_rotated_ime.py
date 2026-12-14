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
"""Physical Y07 Chinese/OOPIF edits through the existing native IME route."""
import json
import shlex
import time
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from cdp_client import Client, get_json
from native_rotated_ime_checks import scene_admits_keyboard_touch, validate_rotated_ime
from native_ime_limit_checks import scene_gate_ready
from native_y07_chinese_keyboard import same_keys, type_zhong
from native_y07_keyboard_layout import literal_q_candidate_matches, LITERAL_Q_REGION, LITERAL_Q_SHA256


def iframe_url(original):
    parsed=urlparse(original);query=dict(parse_qsl(parsed.query))
    assert (parsed.scheme,parsed.netloc,parsed.path)==('http','127.0.0.1:49153','/rotation-seat.html')
    assert query.get('ime')==query.get('latin')=='1' and query.get('limit')=='32' and 'iframe' not in query
    query['iframe']='1'
    return urlunparse(parsed._replace(query=urlencode(query)))


def validate_parent(value):
    assert value and value.get('value')=='parent' and value.get('inputs')==0, 'Child IME changed its parent'


def run_y07_rotated_ime(mode,original,read_page,tap,system_key,capture_primary,shell,work,session,
                        width,height,toolbar,output,reference,evidence):
    q=shlex.quote;endpoint='http://127.0.0.1:19381';active=None
    def log():return shell('cat '+q(work+'/chromium.log'))
    def permission():return shell('cat '+q(work+'/input-enabled')).strip()
    def wait(predicate,label):
        end=time.monotonic()+15
        while time.monotonic()<end:
            value=predicate()
            if value:return value
            time.sleep(.1)
        raise AssertionError(mode+': '+label)
    def read():
        value=read_page()
        validate_parent(value.get('imeParent'))
        state=value.get('ime')
        assert state and state.get('isolatedChild') is True, 'Missing cross-site child observation'
        return state
    def navigate(url):
        page=next(item for item in get_json(endpoint+'/json/list') if item.get('type')=='page')
        client=Client(page['webSocketDebuggerUrl'])
        try:client.call('Page.navigate',{'url':url})
        finally:client.close()
        wait(lambda:(value:=read_page()) and value.get('url')==url and value.get('ime'), 'Fixture navigation did not settle')
    navigate(iframe_url(original))
    browser=Client(get_json(endpoint+'/json/version')['webSocketDebuggerUrl'])
    try:targets=browser.call('Target.getTargets')['targetInfos']
    finally:browser.close()
    child='http://localhost:49153/rotation-seat.html?ime=1&latin=1&child=1&limit=32'
    isolated=[item for item in targets if item.get('type')=='iframe' and item.get('url')==child]
    assert len(isolated)==1, 'A different-origin DOM alone does not prove OOPIF'
    checks=dict(target={key:isolated[0][key] for key in ('targetId','type','url')},backend='textarea',
        terminals=[],composition_accepted=False,noncollapsed_selection_accepted=False,natural_terminal_accepted=False)
    evidence['y07_rotated_ime']=checks
    opens=log().count('Pen keyboard request id=')

    def current():
        raw=shell('cat '+q(work+'/keyboard/requests/current.json')+' 2>/dev/null || true').strip()
        return json.loads(raw) if raw else None
    def open_editor(expected,previous=''):
        nonlocal active
        wait(lambda:scene_admits_keyboard_touch(shell('cat '+q(work+'/weston.log')),permission()),
             'No authoritative foreground before editor touch')
        assert not current(), 'Another editor request is already active'
        before=read();validate_rotated_ime(before,width,height,toolbar,expected,before['inputs'])
        rect=before['rect'];tap((rect['x']+rect['width']/2,rect['y']+rect['height']/2+toolbar))
        value=wait(current,'Physical iframe tap did not open an editor')
        assert value['id']!=previous and value['session']==session and value['kind']=='web_input'
        assert value['text']==expected and value['inputType']=='EnUSPreferred'
        assert value['maxlength']==value['htmlMaxlength']==32
        selection=[value.get('selectionStart'),value.get('selectionEnd')]
        assert value.get('selectionUnit')=='utf16' and selection==read()['selection'] and selection[0]==selection[1]
        wait(lambda:permission()=='0','System keyboard did not own input')
        wait(lambda:'keyboard textarea panel observed id='+value['id'] in shell(
            'grep -F '+q(value['id'])+' /userdata/applog/YD_PEN_APP.log | tail -n 40'),
            'No request-specific textarea display evidence')
        active=value
        return value
    def key(point):
        value=current()
        assert active and value and value['id']==active['id'] and value.get('session')==session, 'Stale rotated editor'
        assert permission()=='0', 'Do not send a system key after keyboard ownership ends'
        system_key(*point)
    def terminal(status,expected):
        nonlocal active
        request=active;enabled=shell('cat '+q(work+'/weston.log')).count('Pen diagnostic touch gate: enabled reason=clear')
        key((426,24) if status=='confirmed' else (142,24))
        wait(lambda:'Pen keyboard completion id='+request['id']+' status='+status in log(),'No owned terminal receipt')
        wait(lambda:permission()=='1' and not current(),'Editor did not relinquish request/input ownership')
        wait(lambda:scene_gate_ready(shell('cat '+q(work+'/weston.log')),enabled),'Covered primary still owns input')
        state=read();validate_rotated_ime(state,width,height,toolbar,expected,state['inputs'])
        bridge=shell('grep -F '+q(request['id'])+' /userdata/applog/YD_PEN_APP.log | tail -n 80')
        assert 'keyboard global request id='+request['id'] not in bridge, 'Two backends opened'
        checks['terminals'].append(dict(id=request['id'],status=status,value=state,foreground_returned=True))
        active=None
        return state
    first=open_editor('abc')
    layout={};checks['chinese_keyboard']=layout
    type_zhong(key,capture_primary,output,reference,mode+'-ime-keyboard',layout)
    changed=wait(lambda:(state:=read()) and state['value']=='abc中' and state['inputs']>0 and state,
                 'Chinese candidate did not incrementally reach the actual iframe')
    assert changed['trusted']
    terminal('confirmed','abc中')
    second=open_editor('abc中',first['id'])
    filename=mode+'-delete-keyboard.png';capture_primary(filename)
    assert same_keys(output/filename,reference/'owned-keyboard.png'), 'Do not delete using an unknown keyboard'
    for _ in range(8):
        before=read()
        if before['value']=='':break
        key((530,962))
        after=wait(lambda:(state:=read()) and state['value']!=before['value'] and state,'Backspace did not reach iframe')
        assert after['trusted'] and after['inputs']>before['inputs'] and len(after['value'])<len(before['value'])
    assert read()['value']=='', 'Backspace did not reach empty'
    terminal('confirmed','')
    third=open_editor('',second['id'])
    key((27,778))
    candidate_image=mode+'-english-candidates.png'
    capture_primary(candidate_image)
    checks['english_candidate_snapshot']=candidate_image
    from PIL import Image
    with Image.open(output/candidate_image) as image:
        assert literal_q_candidate_matches(image.convert('RGB')), 'Unknown literal English candidate'
    checks.update(literal_q_candidate_verified=True,literal_q_region=LITERAL_Q_REGION,
        literal_q_sha256=LITERAL_Q_SHA256)
    key((27,696))  # Select the measured literal, never a predicted word via Space.
    committed_image=mode+'-english-committed.png'
    capture_primary(committed_image)
    checks['english_committed_snapshot']=committed_image
    def english_preview():
        state=read();checks['english_preview_after_commit']=state
        return state if state['value']=='q' else None
    preview=wait(english_preview,'English increment did not reach iframe')
    assert preview['trusted']
    terminal('cancelled','q')  # Current production contract retains already applied preview edits.
    assert log().count('Pen keyboard request id=')==opens+3, 'Keyboard reopened without a new physical click'
    checks.update(chinese_incremental=True,delete_to_empty=True,cancel_retains_preview=True,parent_unchanged=True)
    navigate(original)
    assert not current() and permission()=='1'
