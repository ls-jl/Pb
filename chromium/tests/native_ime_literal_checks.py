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
"""Natural global-IME confirmation must preserve JSON-shaped literal text."""
import json
import shlex
import time

from native_ime_controls_checks import has_keyboard_hide_evidence
from native_ime_limit_checks import scene_gate_ready

CASES = (('json-value', '{"value":"keep literal"}'),
         ('json-array', '[{"text":"keep array"}]'),
         ('json-terminal', '{"editConfirmed":false,"contents":"keep inner"}'),
         ('json-unicode', '{"value":"\u4e2d\U0001f600"}'))


def verify_unchanged(before, after, kind, text):
    assert before['kind']==after['kind']==kind
    assert before['value']==after['value']==text, 'Unedited literal text changed on confirmation'
    assert before['inputs']==after['inputs']==0, 'Unedited confirmation dispatched a page edit'
    assert (before['width'],before['height'])==(after['width'],after['height'])==(960,222)


def run_ime_literal_checks(endpoint,shell,inject,work,session,evidence):
    from cdp_client import Client,get_json
    page=next(p for p in get_json(endpoint+'/json/list') if p['type']=='page')
    client=Client(page['webSocketDebuggerUrl']);q=shlex.quote;pending=None
    checks=evidence.setdefault('ime_literal_checks',[])
    def read():
        return client.call('Runtime.evaluate',{'expression':'window.nativeImeProbe()',
            'returnByValue':True})['result'].get('value')
    def wait(predicate,label):
        deadline=time.monotonic()+15
        while time.monotonic()<deadline:
            value=predicate()
            if value:return value
            time.sleep(.1)
        raise AssertionError(label)
    def log():return shell('cat '+q(work+'/chromium.log'))
    def gate():return shell('cat '+q(work+'/weston.log'))
    def permission():return shell('cat '+q(work+'/input-enabled')).strip()
    def request():
        raw=shell('cat '+q(work+'/keyboard/requests/current.json')+' 2>/dev/null || true').strip()
        value=json.loads(raw) if raw else None
        return value if value and value.get('session')==session and value.get('kind')=='web_input' else None
    try:
        for index,(kind,text) in enumerate(CASES):
            before=wait(lambda:(v:=read()) and v['kind']==kind and v,'Literal fixture not ready')
            assert before['value']==text and before['inputs']==0
            assert permission()=='1'
            opens=log().count('Pen keyboard request id=')
            enabled=gate().count('Pen diagnostic touch gate: enabled reason=clear')
            inject('tap 257 510')
            pending=wait(request,'No literal native input request')
            assert pending['text']==text
            identifier=pending['id']
            def shown():
                rows=shell('grep -F '+q(identifier)+' /userdata/applog/YD_PEN_APP.log | tail -n 20')
                return permission()=='0' and has_keyboard_hide_evidence(rows,identifier,'global')
            wait(shown,'No request-specific global keyboard display; do not tap a bare browser')
            inject('tap 339 64')
            wait(lambda:'Pen keyboard completion id='+identifier+' status=confirmed' in log() and
                 permission()=='1','Natural literal confirmation did not return')
            pending=None
            wait(lambda:scene_gate_ready(gate(),enabled),'IME scene authority not released')
            after=read()
            row={'kind':kind,'request_id':identifier,'before':before,'after':after,
                 'natural_confirm':True,'protocol_peer':False}
            checks.append(row)
            verify_unchanged(before,after,kind,text)
            assert log().count('Pen keyboard request id=')==opens+1
            row['verified']=True
            if index+1<len(CASES):inject('tap 257 760')
    finally:
        if pending and permission()=='0':
            inject('tap 148 925')
            evidence['ime_literal_failure_cancel']=pending['id']
        client.close()
