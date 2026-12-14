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
"""Natural system-keyboard confirmations on nontrivial native focus targets."""
import json
import re
import shlex
import time

CASES = (('password','alpha'), ('textarea','line one\nline two'),
         ('contenteditable','first second'), ('closed-shadow','shadow'))

def has_keyboard_hide_evidence(log,request_id,backend):
    return bool(re.search(r'keyboard backend ready backend='+re.escape(backend)+
        r' evidence=page_hide id='+re.escape(request_id)+r'(?:\s|$)',log))


def official_handoff_observation(rows, request_id, current_id, input_enabled):
    """Report independent sides of one native handoff without retaining editor text."""
    owner = re.escape(request_id) + r'(?=\s|$)'
    def last(pattern):
        matches = re.findall(pattern, rows)
        return matches[-1] if matches else None
    return {
        'mailbox': 'unknown' if current_id is None else 'retired' if current_id == '' else
                   'pending' if current_id == request_id else 'replaced',
        'input': {'1': 'browser', '0': 'withheld'}.get(input_enabled, 'unknown'),
        'panel_seen': bool(re.search(r'keyboard textarea panel observed id=' + owner, rows)),
        'page_hide': last(r'keyboard backend ready backend=(textarea|global) evidence=page_hide id=' + owner),
        'response': last(r'keyboard (confirmed|cancelled) id=' + owner +
                         r' backend=(?:textarea|global) kind=\w+ sequence=\d+'),
        'completion': last(r'keyboard completion id=' + owner +
                           r' status=(confirmed|cancelled|failed|superseded)(?=\s|$)'),
    }


def official_handoff_finished(observation, expected):
    return (expected in ('confirmed', 'cancelled') and observation['response'] == expected and
            observation['completion'] == expected and observation['mailbox'] == 'retired' and
            observation['input'] == 'browser')


def validate_control(value, kind, original):
    assert value['kind'] == kind and value['value'] == original+'q', value
    assert value['trusted'] and value['inputs'] > 0, 'No trusted native edit'
    assert (value['width'], value['height']) == (960,222), 'Unexpected content geometry'
    if kind == 'password': assert value['selected'], 'Interior-selection fixture never activated'
    if kind == 'contenteditable': assert value['richPreserved'], 'Native edit destroyed unchanged rich-text markup'


def validate_cancel(before, after):
    assert (after['kind'], after['value'], after['inputs']) == (before['kind'], before['value'], before['inputs']), 'Global cancel changed the page'
    assert after['trusted'] and (after['width'], after['height']) == (960,222)
    if 'richPreserved' in before:
        assert after['richPreserved'] == before['richPreserved'], 'Cancel changed rich-text markup'


def run_ime_controls_checks(endpoint, shell, inject, work, session, evidence, publish_stale=None,backend='global',preview_cancel='',stale_session=''):
    from cdp_client import Client, get_json
    q = shlex.quote
    checks = evidence.setdefault('ime_controls_checks', [])
    def wait(predicate, label, seconds=12):
        deadline = time.monotonic()+seconds
        while time.monotonic() < deadline:
            result = predicate()
            if result: return result
            time.sleep(.15)
        raise AssertionError(label)
    page = next(item for item in get_json(endpoint+'/json/list') if item['type'] == 'page')
    client = Client(page['webSocketDebuggerUrl'])
    open_request = None
    assert backend in ('global','textarea','auto')
    def wait_keyboard(active):
        wait(lambda:shell('cat '+q(work+'/input-enabled')).strip()=='0','IME did not own foreground')
        if backend=='global':return
        expected='global' if backend=='auto' else 'textarea'
        def shown():
            log=shell('grep -F '+q(active['id'])+' /userdata/applog/YD_PEN_APP.log | tail -n 20')
            if has_keyboard_hide_evidence(log,active['id'],expected):
                if backend=='auto' and 'keyboard global request id='+active['id'] not in log:return None
                return log
            native=shell('grep -F '+q(active['id'])+' '+q(work+'/chromium.log')+' | tail -n 8')
            assert 'Pen keyboard completion id='+active['id']+' status=' not in native,'Keyboard completed without request-specific display evidence'
            return None
        log=wait(shown,'No request-specific keyboard display evidence; do not inject keys into a bare browser')
        evidence.setdefault('ime_backend_visibility',[]).append({'id':active['id'],'backend':expected,'page_hide':True,
            'textarea_probe_failed':'keyboard textarea probe timeout id='+active['id'] in log})
        if backend=='auto':
            assert 'keyboard global request id='+active['id'] in log
            if len(evidence['ime_backend_visibility'])==1:
                assert 'preferred=textarea' in log and 'keyboard textarea probe timeout id='+active['id'] in log
            else:assert 'preferred=global' in log and 'keyboard textarea request id='+active['id'] not in log
    def read():
        return client.call('Runtime.evaluate', {'expression':'window.nativeImeProbe?.()',
            'returnByValue':True})['result'].get('value')
    try:
        cases=(('preview-cancel','abc'),) if preview_cancel else CASES
        for index, (kind, original) in enumerate(cases):
            before = wait(lambda: (value:=read()) and value['kind'] == kind and value,
                          'Owned IME fixture not ready: '+kind)
            assert before['value'] == original and before['inputs'] == 0
            log = shell('cat '+q(work+'/chromium.log'))
            opens = log.count('Pen keyboard request id=')
            inject('tap 257 510')
            def request():
                raw = shell('cat '+q(work+'/keyboard/requests/current.json')+' 2>/dev/null || true').strip()
                if not raw: return None
                current = json.loads(raw)
                return current if current.get('session') == session and current.get('kind') == 'web_input' else None
            active = wait(request, 'No native keyboard request for '+kind)
            open_request = active
            assert active['text'] == original, 'Native surrounding text did not match synthetic fixture: '+kind
            wait_keyboard(active)
            if preview_cancel:
                assert publish_stale and backend=='global' and preview_cancel in ('restore','keep')
                focused=read();assert focused['selection']==[1,2] and focused['selected'],focused
                gate_before=shell('cat '+q(work+'/weston.log')).count('Pen diagnostic touch gate: enabled reason=clear')
                publish_stale(active,'.update',{'session':session,'sequence':1,'text':original+'q'})
                wait(lambda:read()['value']==original+'q' and ('Pen keyboard verified id='+active['id']+' sequence=1 terminal=0') in
                     shell('cat '+q(work+'/chromium.log')),'Native incremental preview was not applied/verified')
                preview_value=read()
                assert preview_value['trusted'] and preview_value['inputs']==1 and preview_value['selection']==[4,4],preview_value
                inject('tap 148 925')
                wait(lambda:('Pen keyboard completion id='+active['id']+' status=cancelled') in shell('cat '+q(work+'/chromium.log')) and
                     shell('cat '+q(work+'/input-enabled')).strip()=='1','Natural preview Cancel did not complete/return foreground')
                from native_ime_limit_checks import scene_gate_ready
                wait(lambda:scene_gate_ready(shell('cat '+q(work+'/weston.log')),gate_before),'Cancelled preview did not release scene authority')
                after=read();open_request=None
                result={'request_id':active['id'],'before':focused,'preview':preview_value,'after':after,
                    'incremental_protocol_peer':True,'natural_cancel':True,'textarea_backend_accepted':False,'expected':preview_cancel}
                evidence['ime_preview_cancel']=result
                assert after['trusted'],'Cancellation left an untrusted diagnostic edit'
                if preview_cancel=='restore':
                    assert after['value']==original,'Cancelled incremental preview changed the original field: '+str(result)
                    assert after['selection']==[1,2],'Cancelled preview lost the original native selection: '+str(result)
                    assert after['trusted'] and after['inputs']>preview_value['inputs'],'No trusted native rollback edit'
                else:
                    assert (after['value'],after['selection'],after['inputs'])==(preview_value['value'],preview_value['selection'],preview_value['inputs']),result
                assert shell('cat '+q(work+'/chromium.log')).count('Pen keyboard request id=')==opens+1
                result['verified']=True
                return
            if publish_stale and index == 0:
                stale = stale_session or ('0'*32 if session != '0'*32 else '1'*32)
                assert re.fullmatch(r'[0-9a-f]{32}',stale) and stale!=session
                for suffix, payload in (('.cancel', {'session':stale,'sequence':1}),
                    ('.ok', {'sequence':1,'text':'must-not-be-applied'}),
                    ('.update', {'session':stale,'sequence':999,'text':'must-not-be-applied'})):
                    publish_stale(active,suffix,payload)
                paths = [q(work+'/keyboard/responses/'+active['id']+suffix) for suffix in ('.cancel','.ok','.update')]
                wait(lambda:shell('test ! -e '+' -a ! -e '.join(paths)+' && echo consumed').strip() == 'consumed',
                     'Negative replies were not consumed')
                time.sleep(.2)
                still_active = request()
                assert still_active and still_active['id'] == active['id'], 'Stale reply ended the active keyboard request'
                assert read()['value'] == original, 'Stale reply changed the active field'
                current = shell('cat '+q(work+'/chromium.log'))
                assert 'Pen keyboard completion id='+active['id'] not in current, 'Stale terminal completed the current request'
                assert ('Pen keyboard rejected stale response id='+active['id']) in current, 'No native rejection evidence'
                evidence['ime_stale_replies'] = {'mismatched_update_and_cancel':True,'missing_session_confirm':True,
                    'active_request_preserved':True,'field_unchanged':True,'negative_protocol_peer_only':True}
                if stale_session:evidence['ime_stale_replies']['actual_previous_home_session']=stale_session
            time.sleep(1)
            inject('tap 225 912')  # Synthetic Q on the actual system keyboard.
            inject('tap 339 64')   # Natural confirm; no terminal protocol peer.
            def completed():
                current = shell('cat '+q(work+'/chromium.log'))
                return ('Pen keyboard completion id='+active['id']+' status=confirmed') in current and \
                    shell('cat '+q(work+'/input-enabled')).strip() == '1'
            wait(completed, 'Natural IME confirmation/foreground return failed: '+kind)
            open_request = None
            value = read()
            evidence.setdefault('ime_control_observations', []).append(
                {'kind':kind,'request_id':active['id'],'confirmed':value})
            validate_control(value,kind,original)
            confirmed_id = active['id']
            inject('tap 257 510')
            active = wait(request, 'No new keyboard request for cancel: '+kind)
            open_request = active
            assert active['id'] != confirmed_id and active['text'] == original+'q'
            wait_keyboard(active)
            time.sleep(1)
            inject('tap 225 912')
            inject('tap 148 925')
            def cancelled():
                current = shell('cat '+q(work+'/chromium.log'))
                return ('Pen keyboard completion id='+active['id']+' status=cancelled') in current and \
                    shell('cat '+q(work+'/input-enabled')).strip() == '1'
            wait(cancelled, 'Natural cancel/foreground return failed: '+kind)
            open_request = None
            cancelled_id = active['id']
            validate_cancel(value,read())
            deleted = None
            expected_opens = opens+2
            if kind == 'contenteditable':
                inject('tap 257 510')
                active = wait(request, 'No rich-text keyboard request for deletion')
                open_request = active
                assert active['text'] == original+'q'
                wait_keyboard(active)
                time.sleep(1)
                inject('tap 225 56')  # Physical Backspace, preserving unchanged markup.
                inject('tap 339 64')
                wait(completed, 'Rich-text deletion/foreground return failed')
                open_request = None
                deleted = read()
                assert deleted['value'] == original and deleted['richPreserved'] and deleted['trusted'], deleted
                assert deleted['inputs'] > value['inputs'], 'Deletion did not dispatch a trusted native edit'
                expected_opens += 1
            time.sleep(.5)
            assert shell('cat '+q(work+'/chromium.log')).count('Pen keyboard request id=') == expected_opens, 'Keyboard reopened without a new tap'
            assert not shell('cat '+q(work+'/keyboard/requests/current.json')+' 2>/dev/null || true').strip()
            checks.append({'kind':kind,'confirmed_id':confirmed_id,'cancelled_id':cancelled_id,
                           'natural_confirm':True,'natural_cancel_unchanged':True,
                           'synthetic_fixture':value,'rich_delete':deleted,
                           'one_open_per_activation':True,'foreground_returned':True})
            if backend=='auto':
                learned=json.loads(shell('cat '+q(work+'/keyboard/backend.json')))
                assert learned['backend']=='global' and learned['evidence'] in ('page_hide','confirmed','cancelled')
                evidence['ime_learned_backend']=learned
            if index + 1 < len(CASES): inject('tap 257 760')
    finally:
        if open_request and shell('cat '+q(work+'/input-enabled')).strip() == '0':
            # Failure must not leave the real input app in foreground. This is
            # a physical Cancel, not a permission-file override or remote ACK.
            inject('tap 148 925')
            evidence['ime_controls_failure_cancel'] = open_request['id']
        client.close()
