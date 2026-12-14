# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Explicit owned-mailbox fault injection; never used by the MiniApp/runtime.

The caller must first establish real native focus and a verified physical edit.
These checks do not simulate a late UI callback or supply successful input.
"""
import json
import re
import shlex
import time
import uuid


def stale_plan(request, old, sequence):
    assert str(uuid.UUID(request['id'])) == request['id']
    assert str(uuid.UUID(old['id'])) == old['id'] and old['id'] != request['id']
    session = request['session']
    assert re.fullmatch('[0-9a-f]{32}', session) and old['session'] == session
    assert type(sequence) is int and 0 < sequence < 1073741824
    foreign = ('0' if session[0] != '0' else '1') + session[1:]
    canary = 'fixture-stale-must-not-apply'
    def payload(id, owner, number): return dict(id=id, session=owner, sequence=number, text=canary)
    return [
        dict(kind='completed_request', name=old['id']+'.update', claimed=False,
             payload=payload(old['id'], session, 1073741824)),
        *[dict(kind='foreign_session'+suffix, name=request['id']+suffix, claimed=True,
               payload=payload(request['id'], foreign, 1073741824)) for suffix in ('.update', '.ok', '.cancel')],
        dict(kind='duplicate_sequence', name=request['id']+'.update', claimed=True,
             payload=payload(request['id'], session, sequence)),
    ]


def check_stale_responses(shell, adb, read_page, read_log, wait, request, old, work, remote, output):
    q = shlex.quote
    assert work.endswith('/data/browser/chromium') and remote.startswith('/userdisk/pen-second-sku-')
    before = read_page()
    assert before['ime']['trusted'] and before['ime']['inputs'] > 0
    matches = re.findall(r'Pen keyboard verified id='+re.escape(request['id'])+r' sequence=(\d+) terminal=0', read_log())
    assert matches, 'A real current-request native edit must precede protocol faults'
    sequence = int(matches[-1])
    cases = stale_plan(request, old, sequence)
    current = work+'/keyboard/requests/current.json'
    responses = work+'/keyboard/responses/'

    def unchanged():
        value = json.loads(shell('cat '+q(current)))
        assert value['id'] == request['id'] and value['session'] == request['session'], 'Stale response replaced the live request'
        assert shell('cat '+q(work+'/input-enabled')) == '0', 'Stale response ended input ownership'
        state = read_page()
        for key in ('value', 'inputs', 'selection'):
            assert state['ime'][key] == before['ime'][key], 'Stale response changed focused input: '+key
        if before.get('imeParent') is not None:
            for key in ('value', 'inputs'):
                assert state['imeParent'][key] == before['imeParent'][key], 'Stale response changed iframe parent'
        assert 'Pen keyboard completion id='+request['id'] not in read_log(), 'Stale response completed the live request'

    unchanged()
    evidence = []
    for index, case in enumerate(cases):
        unchanged()
        target = responses+case['name']
        temporary = target+'.fault-test'
        assert shell('test ! -e '+q(target)+' -a ! -e '+q(target+'.reading')+' -a ! -e '+q(temporary)+' && echo FREE') == 'FREE'
        source = output/('stale-response-'+str(index)+'.json')
        source.write_text(json.dumps(case['payload'])+'\n'); source.chmod(0o600)
        staged = remote+'/stale-response.json'
        adb('push', source, staged)
        command = 'cp '+q(staged)+' '+q(temporary)+' && chmod 600 '+q(temporary)+' && mv '+q(temporary)+' '+q(target)+' && echo PUBLISHED'
        assert shell(command) == 'PUBLISHED', 'Protocol fault publication failed'
        if case['claimed']:
            wait(lambda: shell('test ! -e '+q(target)+' -a ! -e '+q(target+'.reading')+' && echo CLAIMED') == 'CLAIMED',
                 'Receiver did not consume '+case['kind'])
            if case['kind'] == 'foreign_session.update':
                wait(lambda: 'Pen keyboard rejected stale response id='+request['id'] in read_log(), 'No native session-rejection evidence')
        else:
            time.sleep(.4)
            assert shell('test -f '+q(target)+' && echo UNCLAIMED') == 'UNCLAIMED', 'Receiver claimed a completed request ID'
        time.sleep(.25)
        unchanged()
        if not case['claimed']: shell('rm '+q(target))  # Only this probe's completed-ID file.
        evidence.append(dict(kind=case['kind'], claimed=case['claimed'], focused_input_unchanged=True,
                             current_request_alive=True))
    return dict(kind='owned_file_protocol_faults', current_request=request['id'], completed_request=old['id'],
                real_edit_sequence_before=sequence, cases=evidence, late_ui_callback_accepted=False)
