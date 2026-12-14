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
"""Signal only the observed child compositor after a real presented session."""
import json
import re
import shlex
import time
from native_session_readiness import scoped_identity


def compositor_target(owner, scope, runtime, work):
    payload=''.join(str(k)+'='+str(v)+'\n' for k,v in owner.items())
    assert scoped_identity(payload,runtime,work)==owner,'Unscoped supervisor'
    assert scope.get('scope')=='scoped','GPU scope evidence required'
    rows=[r for r in scope['processes'] if r.get('role')=='weston']
    assert len(rows)==1,'One observed compositor required'
    row=rows[0]
    assert type(row['pid']) is int and row['pid']>1
    assert type(row['birth']) is str and re.fullmatch('[0-9]+',row['birth']) and int(row['birth'])>0
    return dict(pid=str(row['pid']),birth=row['birth'],parent=owner['pid'])


def run_compositor_loss(shell,wait,work,runtime,session,owner,scope):
    assert re.fullmatch('[0-9a-f]{32}',session),'Invalid session'
    target=compositor_target(owner,scope,runtime,work);q=shlex.quote
    def read(name):return shell('cat '+q(work+'/'+name)+' 2>/dev/null || true').strip()
    assert read('browser-session')==read('browser-ready')==session,'Session must already be presented'
    assert read('gpu-profile')=='gpu','CPU fallback is not GPU loss acceptance'
    pid=target['pid']
    # Revalidate the supervisor, child executable, parent, own process group and
    # birth together immediately before signalling that one PID, never a group.
    command=' && '.join((
        'test "$(cat '+q(work+'/browser-session')+')" = '+q(session),
        'test "$(readlink /proc/'+owner['pid']+'/exe)" = '+q(runtime+'/browser-supervisor'),
        'test "$(awk \'{print $22}\' /proc/'+owner['pid']+'/stat)" = '+q(owner['starttime']),
        'test "$(readlink /proc/'+pid+'/exe)" = '+q(runtime+'/weston'),
        'test "$(awk \'{print $4 ":" $5 ":" $22}\' /proc/'+pid+'/stat)" = '+q(owner['pid']+':'+pid+':'+target['birth']),
        'kill -TERM '+pid,'echo PEN_COMPOSITOR_SIGNALLED'))
    began=time.monotonic()
    assert shell(command).strip()=='PEN_COMPOSITOR_SIGNALLED','Compositor identity changed or signal failed'
    stopped=lambda:not shell('pidof pen_browser weston browser-supervisor pen-vis-copy || true').strip()
    wait(stopped,'Compositor loss did not stop owned children',20)
    elapsed=time.monotonic()-began
    log=read('chromium.log')
    rows=[json.loads(row) for row in re.findall(r'^Pen exit receipt: (\{[^\n]+\})$',log,re.M)]
    receipts=[r for r in rows if r.get('session')==session]
    assert len(receipts)==1 and receipts[0]['reason']=='crash' and receipts[0]['code']==93,'Wrong post-presentation failure status'
    assert 'retrying CPU once' not in log and 'renderer=cpu' not in read('weston.log'),'Runtime GPU loss must not restart CPU'
    assert not re.search(r'BUG:|Assertion|layer with views still|head_list',read('weston.log')),'Compositor core teardown failed'
    for _ in range(5):
        assert stopped() and read('browser-session')==session,'A failed session restarted itself'
        time.sleep(.2)
    return dict(kind='presented-compositor-loss',signal='SIGTERM',target=target,
        cleanup_seconds=round(elapsed,3),exit_status=receipts[0],no_cpu_retry=True,
        restart_observation_seconds=1,
        limits=['Identity is rechecked immediately before kill; this is not a pidfd/public broker acceptance.',
                'Explicit compositor loss, not a DRM ownership conflict, GPU fault or performance test.'])
