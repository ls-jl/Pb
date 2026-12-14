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
"""Actual pending Profile failure crossed with owned primary renderer loss."""
import re
import shlex
import time

from miniapp_rotation_trial import raw_point
from native_process_sample import sample_processes,stat_identity
from native_profile_transition_checks import held_writer


def run_profile_crash_checks(endpoint,shell,inject,work,runtime,remote,helper,session,evidence,serial,output,capture):
    from cdp_client import Client,get_json
    q=shlex.quote
    result={};evidence['profile_renderer_failure']=result
    def wait(predicate,label):
        deadline=time.monotonic()+12
        while time.monotonic()<deadline:
            value=predicate()
            if value:return value
            time.sleep(.05)
        raise AssertionError(label)
    def log():return shell('cat '+q(work+'/chromium.log'))
    def tap(x,y):
        x,y=raw_point(x,y,960,266,270,(113,378,0,960));inject(f'tap {x} {y}')
    def read():
        pages=[p for p in get_json(endpoint+'/json/list') if p['type']=='page']
        assert len(pages)==1
        client=Client(pages[0]['webSocketDebuggerUrl'])
        try:return client.call('Runtime.evaluate',{'expression':'window.dataProbe?.()','returnByValue':True})['result'].get('value')
        finally:client.close()
    def core(sample):
        return {p['role']:[int(pid),p['birth']] for pid,p in sample['processes'].items()
            if p['role'] in ('browser','weston','gpu')}
    def query(sql):return shell('sqlite3 -readonly '+q(work+'/chromium/browser.sqlite3')+' '+q(sql)).strip()
    initial=wait(lambda:(v:=read()) and v.get('ready') and v,'Local Profile fixture did not become ready')
    assert query("SELECT value FROM meta WHERE key='active_profile_id'")=='1'
    assert re.findall(r'Pen session loaded profile=(\d+) tabs=',log())==['1']
    before=sample_processes(shell,runtime)
    renderers=[(pid,p) for pid,p in before['processes'].items() if p['role']=='renderer']
    assert len(renderers)==1
    pid,renderer=renderers[0]
    assert pid.isdecimal() and int(pid)>1
    assert shell('readlink /proc/'+pid+'/exe').strip()==runtime+'/pen_browser'
    assert re.search(r'(?:^|\s)--type=renderer(?:\s|$)',shell("tr '\\000' ' ' < /proc/"+pid+'/cmdline'))
    assert stat_identity(shell('cat /proc/'+pid+'/stat'))['birth']==renderer['birth']
    result.update(renderer_pid=int(pid),renderer_birth=renderer['birth'],core_before=core(before))
    tap(920,22);tap(427,195);time.sleep(.2)
    marker='Pen restart pending code=75';offset=len(log())
    with held_writer(shell,work,runtime,remote,helper,serial,output,'renderer-crash',evidence,wait) as release:
        tap(480,164)
        wait(lambda:marker in log()[offset:],'No actual pending Profile selection')
        assert stat_identity(shell('cat /proc/'+pid+'/stat'))['birth']==renderer['birth']
        assert shell('readlink /proc/'+pid+'/exe').strip()==runtime+'/pen_browser'
        shell('kill -KILL '+pid)
        wait(lambda:'Pen list panel=10 ' in log()[offset:].split(marker,1)[-1],
            'Busy Profile transaction did not cancel its pending restart')
        release()
    assert query("SELECT value FROM meta WHERE key='active_profile_id'")=='1'
    assert query('PRAGMA quick_check')=='ok'
    assert shell('cat '+q(work+'/browser-ready')).strip()==session
    tap(920,22);time.sleep(.5);capture('profile-failed-renderer-stopped')
    def controls():
        rows=re.findall(r'Pen renderer recovery layout retry=([\d,]+) home=([\d,]+)',log()[offset:])
        return rows[-1] if rows else None
    recovery=wait(controls,'Failed Profile selection lost native renderer recovery')
    x,y,w,h=map(int,recovery[0].split(','));assert w>=44 and h>=36
    tap(x+w/2,44+y+h/2)
    restored=wait(lambda:(v:=read()) and v.get('ready') and v,'Native Retry after failed Profile switch did not recover')
    assert restored['url']==initial['url']
    after=sample_processes(shell,runtime)
    assert core(before)==core(after),'Failure recovery restarted a healthy core process'
    assert not any(p['birth']==renderer['birth'] and pnum==pid for pnum,p in after['processes'].items())
    assert re.findall(r'Pen session loaded profile=(\d+) tabs=',log())==['1']
    assert query("SELECT value FROM meta WHERE key='active_profile_id'")=='1'
    assert query('SELECT count(*) FROM tabs WHERE profile_id=1')=='1'
    capture('profile-failed-renderer-recovered')
    result.update(core_after=core(after),active_profile=1,no_stale_restart=True,native_retry=True,verified=True)
