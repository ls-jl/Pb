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
"""Measured Y02 control-center roundtrip; never override input authority."""
import json
import shlex
import time


def validate_scene(scene,session,covered):
    assert scene['session']==session and scene['fresh']==1 and scene['supported']==1 and scene['complete']==1
    assert scene['keyboard']==0 and scene['focusRendered']==1
    assert scene['controlCenter']==int(covered)
    assert scene['scene']==(0 if covered else 1)
    if not covered:assert scene['foreground']==1 and scene['visible']==1


def run_checks(shell,work,current,read_page,inject,system_drag,capture,evidence):
    assert current['mode']=='native' and (current['width'],current['height'],current['rotation'])==(936,280,270)
    q=shlex.quote;session=current['session']
    result=evidence.setdefault('system_scene',dict(settings_change_requested=False,keyboard_accepted=False,restored=False))
    def wait(predicate,label):
        deadline=time.monotonic()+5
        while True:
            value=predicate()
            if value:return value
            assert time.monotonic()<deadline,label
            time.sleep(.05)
    def host(covered):
        assert shell('cat '+q(work+'/browser-session'))==session,'Browser session changed during system gesture'
        raw=shell('cat '+q(work+'/host-scene-diagnostics.json')+' 2>/dev/null || true')
        if not raw:return None
        value=json.loads(raw)
        try:validate_scene(value,session,covered)
        except AssertionError:return None
        return value
    def gate(clear):
        log=shell('cat '+q(work+'/weston.log'))
        from native_ime_limit_checks import scene_gate_ready
        if clear:return scene_gate_ready(log,0) and shell('cat '+q(work+'/input-enabled'))=='1'
        import re
        rows=re.findall(r'Pen diagnostic touch gate: (enabled|blocked) reason=(\S+)',log)
        return bool(rows) and rows[-1][0]=='blocked'
    result['before_host']=wait(lambda:host(False),'Y02 native scene not ready')
    wait(lambda:gate(True),'Y02 input not admitted before system gesture')
    before=read_page()['result'];opened=False
    try:
        opened=True
        system_drag((468,1),(468,190))
        result['covered_host']=wait(lambda:host(True),'Y02 control center was not positively observed')
        wait(lambda:gate(False),'Y02 control center did not block native webpage input')
        result['covered_page']=read_page()['result']
        assert result['covered_page']['clicks']==before['clicks'] and result['covered_page']['downs']==before['downs'], \
            'System opening gesture leaked a webpage click/down'
    finally:
        if opened and host(True):
            # Measured bottom handle is y274..279. y260 belongs to a tile,
            # not the close handle, and must never be used as a close origin.
            system_drag((468,278),(468,100))
            result['after_host']=wait(lambda:host(False),'Y02 control center did not close')
            wait(lambda:gate(True),'Y02 input did not recover after control center')
            result['restored']=True
    assert result['restored'],'Unknown system scene; do not claim restoration'
    after=read_page();result['after_page']=after['result']
    assert after['result']['clicks']==before['clicks'] and after['result']['downs']==before['downs'], \
        'System closing gesture leaked a webpage click/down'
    target=next(t for t in after['targets'] if t['id']=='tl')
    inject('tap',(target['x']+target['width']/2,target['y']+target['height']/2+current['toolbar']))
    result['fresh_click']=wait(lambda:(value:=read_page()['result'])['clicks']==before['clicks']+['tl'] and value,
        'Y02 trusted webpage input did not recover')
    assert result['fresh_click']['trusted'] is True
    capture('native-after-control-center');result['verified']=True
