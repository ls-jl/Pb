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
"""One real diagnostic browser failure followed by proven consumer shutdown."""
import json
import re
import shlex
import time

from cdp_client import Client,get_json
from native_gpu_fault_control import run_actor
from native_gpu_kernel_reset_checks import validate_page,COLORS
from native_profile_geometry import ProfileGeometry
from native_renderer_evidence import observe_renderer
from native_settings_controls import SettingsControls
from gpu_module_trial import proc_birth


def verify_exit(log,session,owner,requested_stop):
    assert 'retrying CPU once' not in log,'Presented failure must not retry CPU'
    statuses=[json.loads(raw) for raw in re.findall(r'^Pen exit receipt: (\{[^\n]+\})$',log,re.MULTILINE)]
    assert len(statuses)==1 and statuses[0].get('session')==session,'Missing/duplicate/replacement supervisor exit receipt'
    status=statuses[0]
    assert status['browserMode']=='native'
    if requested_stop:
        assert (status['reason'],status['code'],status['shutdown'])==('host_stop',143,'orderly'),'Post-fault stop was not orderly'
    else:
        assert (status['reason'],status['code'],status['shutdown'])==('crash',93,'not_requested'),'No unambiguous automatic GPU fatal shutdown'
    rows=re.findall(r'^Pen generation completed: session=([^ ]+) generation=([0-9]+) browser_code=(-?[0-9]+) result=([0-9]+) presented=([01]) released=([01])$',log,re.MULTILINE)
    assert len(rows)==1 and rows[0][0]==session and rows[0][1]==owner['generation'] and rows[0][3]==str(status['code']) and rows[0][4:]==('1','1'),'Generation replaced, unpresented or unreleased'
    return status


def run_fault_checks(endpoint,shell,inject,current,evidence,capture,scope,guard,serial,executable,output,stop,stopped):
    from PIL import Image
    from miniapp_rotation_trial import scanout_point,WORK,RUNTIME
    assert serial in ('MEB0400008900794','MEA2300009007113') and current['mode']=='native'
    geometry=ProfileGeometry(current['width'],current['height'],current['rotation'],current['crop'])
    session=current['session'];work=WORK
    result=dict(verified=False,mode='diagnostic-consumed-fatal-shutdown',requests=0,recovery_accepted=False)
    evidence['diagnostic_gpu_fault']=result
    def persist():
        (output/'trial-progress.json').write_text(json.dumps(evidence,indent=2)+'\n')
    def wait(predicate,label,seconds=12):
        deadline=time.monotonic()+seconds
        while time.monotonic()<deadline:
            value=predicate()
            if value:return value
            time.sleep(.1)
        raise AssertionError(label)
    targets=[p for p in get_json(endpoint+'/json/list') if p['type']=='page']
    assert len(targets)==1 and targets[0]['url']=='http://127.0.0.1:49153/rotation-seat.html?gpu=1'
    url='http://127.0.0.1:49153/gpu-kernel-reset.html'
    client=Client(targets[0]['webSocketDebuggerUrl'])
    try:assert not client.call('Page.navigate',{'url':url}).get('errorText')
    finally:client.close()
    def evaluate(expression):
        pages=[p for p in get_json(endpoint+'/json/list') if p['type']=='page']
        assert len(pages)==1 and pages[0]['id']==targets[0]['id']
        if pages[0]['url']!=url:return None
        client=Client(pages[0]['webSocketDebuggerUrl'])
        try:
            reply=client.call('Runtime.evaluate',dict(expression=expression,returnByValue=True))
            assert not reply.get('exceptionDetails')
            return reply['result'].get('value')
        finally:client.close()
    def page():return evaluate('window.kernelResetResult?.()')
    initial=wait(lambda:(v:=page()) and (v['error'] or v['frames']>=10) and v,'No initial diagnostic GPU workload')
    controls=SettingsControls(inject,geometry)
    controls.open('appearance');controls.row('appearance',1,toggle=True);controls.close()
    controls.tap(*geometry.fixture_write())
    initial=wait(lambda:(v:=page()) and v['clicks']==1 and v,'No trusted pre-fault page input')
    viewport=(geometry.width,geometry.height-geometry.toolbar)
    validate_page(initial,initial,0,viewport,10)
    assert evaluate('window.kernelResetWitness()') is True
    live=wait(lambda:(v:=page()) and (v['error'] or v['frames']>=initial['frames']+10 and v['witnesses']==1 and v['witnessFrame']>initial['frames']) and v,'No continued pre-fault GPU readback')
    validate_page(live,initial,0,viewport,initial['frames']+10)
    guard.verify_active(session,'native');owner=guard.journal()
    mapping=scope('scoped')
    renderer=wait(lambda:observe_renderer(shell,work,session,current['owner'],mapping,'gpu'),'No actual diagnostic GPU observation')
    capture('fault-before')
    with Image.open(output/'fault-before.png') as image:
        image=image.convert('RGB')
        points=[scanout_point(x,geometry.toolbar+y,geometry.width,geometry.height,geometry.rotation) for x,y in ((48,48),(60,60),(72,72))]
        pixels=[image.getpixel(p) for p in points]
    assert all(max(abs(a-b) for a,b in zip(rgb,COLORS[0]))<=4 for rgb in pixels),'Missing actual pre-fault GPU scanout'
    fresh=wait(lambda:(v:=page()) and (v['error'] or v['frames']>=live['frames']+10) and v,'GPU stopped during pre-fault collection')
    validate_page(fresh,initial,0,viewport,live['frames']+10)
    assert fresh['clicks']==1
    assert evaluate('window.kernelResetWitness()') is True
    anchor=fresh['frames']
    fresh=wait(lambda:(v:=page()) and (v['error'] or v['witnesses']==2 and v['witnessFrame']>anchor) and v,'No last pre-fault GPU witness')
    validate_page(fresh,initial,0,viewport,anchor+1)
    guard.verify_active(session,'native');assert guard.journal()==owner
    result.update(initial=dict(page=fresh,scope=mapping,renderer=renderer,pixels=pixels),
        owner_identity={k:owner[k] for k in ('boot','session','generation','pid','birth','trial')})
    result['requests']=1;persist()
    try:
        response=run_actor(shell,executable,RUNTIME,work,owner,serial,evidence)
        result['actor']=response;guard.record_fault(response)
        result['shutdown_pending']=True;persist()
        # Do not query GL/CDP after a known failed reset or treat a retained
        # picture as recovery. Observe spontaneous shutdown, otherwise request
        # exactly one ordinary, identity-bound supervisor stop.
        deadline=time.monotonic()+10;teardown_started=False
        while time.monotonic()<deadline and not stopped(timeout=5):
            journal=guard.journal()
            assert all(journal[k]==owner[k] for k in ('boot','session','generation','pid','birth','trial'))
            assert journal.get('phase') in ('ready','removing','complete'),'Diagnostic owner retained/uncertain'
            teardown_started|=journal['phase']!='ready'
            for role in ('browser','weston'):
                rows=[p for p in mapping['processes'] if p['role']==role]
                assert len(rows)==1
                raw=shell('cat /proc/'+str(rows[0]['pid'])+'/stat 2>/dev/null || true')
                if not raw:teardown_started=True;continue
                assert proc_birth(raw)==rows[0]['birth'],'Consumer PID reused during fatal teardown'
                teardown_started|=raw.rpartition(') ')[2].split()[0] in ('Z','X','D')
            time.sleep(.1)
        requested_stop=not stopped(timeout=5)
        if requested_stop and teardown_started:
            result['automatic_teardown_pending']=True;persist()
            wait(lambda:stopped(timeout=5),'Automatic fatal teardown remains pending; no competing stop',seconds=20)
            result['automatic_teardown_pending']=False
            requested_stop=False
        result['requested_controlled_stop']=requested_stop
        if requested_stop:stop()
        wait(lambda:stopped(timeout=5),'Post-fault GPU consumers/owner still alive',seconds=20)
        log=shell('cat '+shlex.quote(work+'/chromium.log'))
        (output/'fault-terminal-chromium.log').write_text(log)
        result['exit']=verify_exit(log,session,owner,requested_stop)
        assert shell('cat '+shlex.quote(work+'/browser-session'))==session
        guard.capture_terminal()
        terminal=guard.receipt['terminal']
        assert all(terminal[k]==v for k,v in result['owner_identity'].items())
        result.update(verified=True,shutdown_pending=False,consumers_stopped=True,native_owner_terminal=terminal)
    finally:persist()
