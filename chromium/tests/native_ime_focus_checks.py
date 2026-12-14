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
"""Actual focus/target replacement while the external framework IME is open."""
import json
import re
import shlex
import time

from native_ime_limit_checks import scene_gate_ready
from miniapp_rotation_trial import raw_point


def run_ime_focus_checks(endpoint,shell,inject,work,session,evidence,publish_peer):
    from cdp_client import Client,get_json
    q=shlex.quote
    page=next(item for item in get_json(endpoint+'/json/list') if item['type']=='page')
    client=Client(page['webSocketDebuggerUrl'])
    checks=[];evidence['ime_focus_checks']=checks
    pending=None
    def read():return client.call('Runtime.evaluate',{'expression':'window.nativeFocusProbe?.()','returnByValue':True})['result'].get('value')
    def wait(predicate,label):
        deadline=time.monotonic()+12
        while time.monotonic()<deadline:
            result=predicate()
            if result:return result
            time.sleep(.1)
        raise AssertionError(label)
    def log():return shell('cat '+q(work+'/chromium.log'))
    def gate_log():return shell('cat '+q(work+'/weston.log'))
    def permission():return shell('cat '+q(work+'/input-enabled')).strip()
    def request():
        raw=shell('cat '+q(work+'/keyboard/requests/current.json')+' 2>/dev/null || true').strip()
        value=json.loads(raw) if raw else None
        return value if value and value.get('session')==session and value.get('kind')=='web_input' else None
    def tap(rect):
        x,y=raw_point(rect['x']+rect['width']/2,rect['y']+rect['height']/2+44,960,266,270,(113,378,0,960))
        inject(f'tap {x} {y}')
    def terminal(identifier):
        rows=re.findall('Pen keyboard completion id='+re.escape(identifier)+r' status=(\w+) reason=(\w+)',log())
        return rows[-1] if rows else None
    try:
        for index,kind in enumerate(('focus-replaced','focus-removed')):
            before=wait(lambda:(v:=read()) and v['kind']==kind and v,'Focus fixture not ready')
            assert (before['width'],before['height'])==(960,222) and before['value']=='abc' and before['other']=='next'
            opens=log().count('Pen keyboard request id=');enabled=gate_log().count('Pen diagnostic touch gate: enabled reason=clear')
            tap(before['rect']);pending=wait(request,'No original focused-field request')
            old=pending;assert old['text']=='abc'
            wait(lambda:permission()=='0','Original system IME did not open')
            wait(lambda:read()['focusedOther'],'Page did not replace the focused node')
            ended=wait(lambda:terminal(old['id']),'Original request did not terminate after focus replacement')
            assert ended[0]=='superseded',ended
            if permission()=='0':inject('tap 148 925')
            wait(lambda:permission()=='1','Old input UI did not naturally close')
            wait(lambda:scene_gate_ready(gate_log(),enabled),'Old keyboard still owns primary visibility')
            value=read();assert value['detached']==bool(index) and value['inputs']==value['otherInputs']==0,value
            assert log().count('Pen keyboard request id=')==opens+1,'Script focus reopened the keyboard without a fresh touch'
            enabled=gate_log().count('Pen diagnostic touch gate: enabled reason=clear')
            tap(value['otherRect']);pending=wait(request,'A fresh touch could not open the replacement control')
            assert pending['id']!=old['id'] and pending['text']=='next'
            wait(lambda:permission()=='0','Replacement keyboard did not open')
            # Valid session but obsolete request ID: neither update nor final
            # text may reach the new focused node. This is a negative peer only.
            for suffix in ('.update','.ok'):
                publish_peer(old,suffix,{'session':session,'sequence':999,'text':'must-not-be-applied'})
            time.sleep(.6)
            active=request();assert active and active['id']==pending['id'] and terminal(pending['id']) is None
            assert read()['other']=='next' and read()['otherInputs']==0,'Old request reply changed the new target'
            inject('tap 225 912');inject('tap 339 64')
            confirmed=wait(lambda:terminal(pending['id']),'Replacement natural confirm did not finish')
            assert confirmed[0]=='confirmed',confirmed
            wait(lambda:permission()=='1','Replacement IME did not return foreground')
            wait(lambda:scene_gate_ready(gate_log(),enabled),'Replacement scene input authority not restored')
            value=read();assert value['other']=='nextq' and value['otherInputs']==1 and value['otherTrusted'],value
            assert value['value']=='abc' and value['inputs']==0,'Old field was edited after supersession'
            assert log().count('Pen keyboard request id=')==opens+2
            checks.append({'kind':kind,'superseded':ended,'old_id':old['id'],'new_id':pending['id'],
                'old_reply_ignored':True,'fresh_natural_confirm':confirmed,'observation':value,
                'negative_protocol_peer_only':True,'auto_reopened':False})
            pending=None
            if index==0:inject('tap 257 760')
    finally:
        if pending and permission()=='0':inject('tap 148 925')
        client.close()
