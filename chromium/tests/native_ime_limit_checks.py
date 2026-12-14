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
"""Natural IME confirmation across an actual HTML maxlength boundary."""
import json
import re
import shlex
import time


def scene_gate_ready(log,previous_enables):
    states=re.findall(r'Pen diagnostic touch gate: (enabled|blocked) reason=(\S+)',log)
    return bool(states) and states[-1]==('enabled','clear') and sum(state==('enabled','clear') for state in states)>previous_enables


def validate_limit_result(result,maximum,dynamic=False):
    assert result['terminal'][0]=='confirmed',result
    assert result['request']['maxlength']==maximum,'HTML constraint was not transported to the keyboard'
    assert result['page']['value']=='abcq' and result['page']['trusted'] and result['page']['inputs']>0,result
    if dynamic:assert result['terminal'][1]=='native_limit_verified','Native used stale maxlength after the page tightened it'


def run_ime_limit_checks(endpoint,shell,inject,work,session,evidence,iframe=False,publish_peer=None):
    from cdp_client import Client,get_json
    q=shlex.quote
    page=next(item for item in get_json(endpoint+'/json/list') if item['type']=='page')
    client=Client(page['webSocketDebuggerUrl'])
    results=[];evidence['ime_limit_checks']=results
    opened=None
    def read():return client.call('Runtime.evaluate',{'expression':'window.nativeImeProbe?.()','returnByValue':True})['result'].get('value')
    def wait(predicate,label):
        deadline=time.monotonic()+12
        while time.monotonic()<deadline:
            value=predicate()
            if value:return value
            time.sleep(.1)
        raise AssertionError(label)
    try:
        def request():
            raw=shell('cat '+q(work+'/keyboard/requests/current.json')+' 2>/dev/null || true').strip()
            value=json.loads(raw) if raw else None
            return value if value and value.get('session')==session else None
        cases=(('text-limit',4,'abc',4,4),('dynamic-limit',8,'abc',8,8),
               ('over-limit',2,'abcde',-1,2),('zero-limit',0,'abc',-1,0),
               ('phone-limit',11,'1234567890',11,11),('otp-limit',6,'00000',6,6),
               ('number-unlimited',2,'1234',-1,-1))
        for index,(kind,maximum,initial,hint,html_maximum) in enumerate(cases):
            before=wait(lambda:(value:=read()) and value['kind']==kind and
                (value['width'],value['height'])==(960,222) and value,'Owned maxlength fixture/layout not ready')
            assert before['value']==initial and before['maxlength']==maximum,before
            evidence['ime_limit_last_before']=before
            if iframe:
                evidence['ime_limit_parent_geometry']=client.call('Runtime.evaluate',{'expression':
                    '({width:innerWidth,height:innerHeight,frame:document.querySelector("iframe")?.getBoundingClientRect().toJSON()})',
                    'returnByValue':True})['result'].get('value')
            assert (before['width'],before['height'])==(960,222),('Unexpected input viewport geometry',before)
            if iframe:
                assert before.get('isolatedChild') is True
                browser=Client(get_json(endpoint+'/json/version')['webSocketDebuggerUrl'])
                try:targets=browser.call('Target.getTargets')['targetInfos']
                finally:browser.close()
                children=[target for target in targets if target['type']=='iframe' and target['url'].startswith('http://localhost:49153/ime-controls.html?')]
                assert len(children)==1,'A different origin alone does not prove an OOPIF'
                evidence['ime_limit_iframe_target']=children[0]['targetId']
            opens=shell('cat '+q(work+'/chromium.log')).count('Pen keyboard request id=')
            gate_before=shell('cat '+q(work+'/weston.log')).count('Pen diagnostic touch gate: enabled reason=clear')
            inject('tap 257 510')
            opened=wait(request,'No native limit request')
            assert opened['kind']=='web_input','Limit trial did not focus the intended web control'
            assert opened['text']==initial,'Native changed the original field before opening the IME'
            result={'kind':kind,'request':{key:opened.get(key) for key in ('id','kind','maxlength','htmlMaxlength','inputType')}}
            results.append(result)
            wait(lambda:shell('cat '+q(work+'/input-enabled')).strip()=='0','IME did not own foreground')
            time.sleep(1)
            if index==1:assert read()['maxlength']==4,'Dynamic constraint did not change in the actual page'
            if index<2:inject('tap 225 912');inject('tap 225 912')
            elif index>=4:
                # This firmware keeps letters despite Number; its observed
                # 123@# row exposes digits. Restore letters before confirming.
                inject('tap 282 63');inject('tap 225 912');inject('tap 282 63')
            inject('tap 339 64')
            def terminal():
                log=shell('cat '+q(work+'/chromium.log'))
                matches=re.findall('Pen keyboard completion id='+re.escape(opened['id'])+r' status=(\w+) reason=(\w+)',log)
                return matches[-1] if matches else None
            result['terminal']=wait(terminal,'No native limit terminal')
            wait(lambda:shell('cat '+q(work+'/input-enabled')).strip()=='1','System keyboard did not return foreground')
            wait(lambda:scene_gate_ready(shell('cat '+q(work+'/weston.log')),gate_before),
                 'Visible keyboard/toast still owns input; do not bypass primary visibility')
            result['scene_input_authority_returned']=True
            result['page']=read()
            assert result['request']['htmlMaxlength']==html_maximum,'The actual HTML limit was not published'
            if index<2:validate_limit_result(result,maximum,index==1)
            elif index<4:
                assert result['request']['maxlength']==hint and result['terminal'][0]=='confirmed',result
                assert result['page']['value']==initial and result['page']['inputs']==0,'Merely opening/confirming the IME truncated existing text'
            else:
                assert result['request']['maxlength']==hint and result['request']['inputType']=='Number',result
                assert result['terminal'][0]=='confirmed' and result['page']['value']==initial+'1',result
                assert result['page']['trusted'] and result['page']['inputs']>0,result
            assert shell('cat '+q(work+'/chromium.log')).count('Pen keyboard request id=')==opens+1,'Constraint update reopened the keyboard'
            result['verified']=True;opened=None
            if index+1<len(cases):inject('tap 257 760')
        if publish_peer:
            inject('tap 257 760')
            wait(lambda:(value:=read()) and value['kind']=='unicode-replay' and value['value']=='\U0001f600' and
                 (value['width'],value['height'])==(960,222),'Unicode replay fixture not ready')
            opens=shell('cat '+q(work+'/chromium.log')).count('Pen keyboard request id=')
            gate_before=shell('cat '+q(work+'/weston.log')).count('Pen diagnostic touch gate: enabled reason=clear')
            inject('tap 257 510');opened=wait(request,'No actual focused unicode replay request')
            assert opened['maxlength']==6 and opened['htmlMaxlength']==6
            wait(lambda:shell('cat '+q(work+'/input-enabled')).strip()=='0','Replay keyboard did not own foreground')
            wanted='a\U0001f600\U0001f600x\U0001f600';accepted='a\U0001f600\U0001f600'
            for sequence in (1,2,3):
                publish_peer(opened,'.ok' if sequence==3 else '.update',
                    {'session':session,'sequence':sequence,'text':wanted})
                wait(lambda:('Pen keyboard verified id='+opened['id']+' sequence='+str(sequence)+' terminal=') in
                    shell('cat '+q(work+'/chromium.log')),'Native unicode sequence was not verified')
                value=read()
                assert value['value']==accepted and value['inputs']==1 and value['trusted'],value
            wait(lambda:('keyboard completion id='+opened['id']+' status=confirmed') in
                shell('grep -F '+q(opened['id'])+' /userdata/applog/YD_PEN_APP.log | tail -n 12'),
                'MiniApp did not acknowledge the explicit protocol-peer terminal')
            # This is not a system-keyboard text result. Naturally dismiss its
            # still-visible UI after the peer terminal has been acknowledged.
            if shell('cat '+q(work+'/input-enabled')).strip()=='0':inject('tap 148 925')
            wait(lambda:shell('cat '+q(work+'/input-enabled')).strip()=='1','Late physical Cancel did not restore foreground')
            wait(lambda:scene_gate_ready(shell('cat '+q(work+'/weston.log')),gate_before),'Replay scene authority not restored')
            assert read()['value']==accepted and read()['inputs']==1
            assert shell('cat '+q(work+'/chromium.log')).count('Pen keyboard request id=')==opens+1
            evidence['ime_limit_unicode_replay']={'request_id':opened['id'],'accepted_units':5,
                'sequences':[1,2,3],'native_inputs':1,'repeated_terminal_stable':True,
                'explicit_protocol_peer':True,'textarea_backend_accepted':False,'late_natural_cancel_ignored':True}
            opened=None
    finally:
        if opened and shell('cat '+q(work+'/input-enabled')).strip()=='0':inject('tap 148 925')
        client.close()
