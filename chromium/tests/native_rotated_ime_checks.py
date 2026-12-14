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
"""Real framework IME interaction independent of Chromium output orientation."""
import json
import re
import shlex
import time

from native_ime_limit_checks import scene_gate_ready


def scene_admits_keyboard_touch(log,permission):
    gates=re.findall(r'Pen diagnostic touch gate: (enabled|blocked) reason=(\S+)',log)
    visibility=re.findall(r'Pen upper-plane visibility: (clear|covered|changed)\b',log)
    return permission=='1' and bool(gates) and gates[-1]==('enabled','clear') and bool(visibility) and visibility[-1]=='clear'


def validate_rotated_ime(value,width,height,toolbar,expected,inputs):
    assert value and value['value']==expected and value['inputs']==inputs,value
    assert value['trusted'],'No trusted native IME edit'
    assert (value['width'],value['height'])==(width,height-toolbar),'Wrong rotated content viewport'
    rect=value['rect']
    assert 0<=rect['x'] and 0<=rect['y'] and rect['right']<=width and rect['bottom']<=height-toolbar,rect


def run_rotated_ime_checks(mode,read_page,tap,system_key,shell,work,session,width,height,toolbar,evidence):
    q=shlex.quote
    def log():return shell('cat '+q(work+'/chromium.log'))
    def wait(predicate,label):
        deadline=time.monotonic()+12
        while time.monotonic()<deadline:
            value=predicate()
            if value:return value
            time.sleep(.1)
        raise AssertionError(mode+': '+label)
    def request():
        raw=shell('cat '+q(work+'/keyboard/requests/current.json')+' 2>/dev/null || true').strip()
        value=json.loads(raw) if raw else None
        return value if value and value.get('session')==session and value.get('kind')=='web_input' else None
    def permission():return shell('cat '+q(work+'/input-enabled')).strip()
    def read():return read_page().get('ime')
    before=read();validate_rotated_ime(before,width,height,toolbar,'abc',0)
    rect=before['rect'];point=(rect['x']+rect['width']/2,rect['y']+rect['height']/2+toolbar)
    opens=log().count('Pen keyboard request id=')
    pending=None;checks=[];evidence['rotated_ime']=checks
    try:
        for confirmed in (True,False):
            wait(lambda:scene_admits_keyboard_touch(shell('cat '+q(work+'/weston.log')),permission()),
                 'Primary visibility does not admit a keyboard activation')
            enabled=shell('cat '+q(work+'/weston.log')).count('Pen diagnostic touch gate: enabled reason=clear')
            tap(point);pending=wait(request,'No actual focused native request')
            expected='abc' if confirmed else 'abcq'
            assert pending['text']==expected and pending['maxlength']==pending['htmlMaxlength']==4
            wait(lambda:permission()=='0','Framework IME did not own foreground')
            time.sleep(1)
            system_key(225,912)  # Q, in the unchanged MiniApp/framework direction.
            system_key(*( (339,64) if confirmed else (148,925) ))
            wanted='confirmed' if confirmed else 'cancelled'
            def terminal():
                rows=re.findall('Pen keyboard completion id='+re.escape(pending['id'])+r' status=(\w+) reason=(\w+)',log())
                return rows[-1] if rows else None
            status=wait(terminal,'No natural '+wanted+' terminal')
            assert status[0]==wanted,status
            wait(lambda:permission()=='1','Framework did not return foreground')
            wait(lambda:scene_gate_ready(shell('cat '+q(work+'/weston.log')),enabled),
                 'Primary visibility still owns input; do not bypass it')
            after=read();validate_rotated_ime(after,width,height,toolbar,'abcq',1)
            checks.append({'id':pending['id'],'status':status,'value':after,
                'framework_keys_raw':True,'foreground_returned':True,'natural_terminal':True})
            pending=None
        assert log().count('Pen keyboard request id=')==opens+2,'Keyboard reopened without a new touch'
        assert not request(),'Completed request retained'
    finally:
        if pending and permission()=='0':
            system_key(148,925)
            evidence['ime_failure_natural_cancel']=pending['id']
