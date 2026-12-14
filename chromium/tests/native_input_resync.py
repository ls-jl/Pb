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
"""Finite real evdev-overrun control, not ordinary input-latency acceptance."""
import json
import re
import shlex
import time
from cdp_client import Client,get_json
from native_process_sample import stat_identity


def validate_fault(fault):
    assert all(fault[key] is True for key in ('complete','resumed','idle_after','axes_restored'))
    assert all(type(fault[key]) is int for key in ('frames','observer_dropped','elapsed_us','up_age_us'))
    assert fault['frames']==4096 and fault['observer_dropped']>0
    assert 0<fault['elapsed_us']<=150000 and 0<=fault['up_age_us']<=300000
    assert fault['elapsed_us']+fault['up_age_us']<450000,'Fault missed the original quiet window'


def run_checks(endpoint,url,shell,runtime,work,current,inject,capture,evidence,tool):
    q=shlex.quote
    pages=[page for page in get_json(endpoint+'/json/list') if page['type']=='page']
    assert len(pages)==1 and pages[0]['url']==url
    client=Client(pages[0]['webSocketDebuggerUrl'])
    result=evidence.setdefault('input_resync',dict(physical_overrun=True,performance_accepted=False))
    def snapshot():
        reply=client.call('Runtime.evaluate',dict(expression='({width:innerWidth,height:innerHeight,result:window.rotationResult,tl:document.getElementById("tl").getBoundingClientRect().toJSON()})',returnByValue=True))
        assert 'exceptionDetails' not in reply
        return reply['result']['value']
    def pairs():
        for _ in range(3):inject('pair',(current['width']*.35,current['height']*.5),(current['width']*.45,current['height']*.5),settle=0)
    def expect_height(height):
        deadline=time.monotonic()+3
        while True:
            value=snapshot()
            if value['height']==height:return value
            assert time.monotonic()<deadline,('Wrong viewport after physical gesture',height,value)
            time.sleep(.05)
    try:
        time.sleep(1) # Do not inherit the common fixture's earlier pair candidate.
        result['before']=snapshot();width=current['width'];height=current['height'];toolbar=current['toolbar']
        assert result['before']['width']==width and result['before']['height']==height-toolbar
        pid=shell('pidof weston');assert pid.isdecimal()
        assert shell('readlink /proc/'+pid+'/exe')==runtime+'/weston'
        owner=stat_identity(shell('cat /proc/'+pid+'/stat'))
        prefix=shell('cat '+q(work+'/weston.log'));ups=len(re.findall(r'Pen gesture decode type=3 ',prefix))
        pairs();deadline=time.monotonic()+.2
        while True:
            log=shell('cat '+q(work+'/weston.log'))
            edges=re.findall(r'Pen gesture decode type=3 .*source_us=(\d+)',log)
            if len(edges)>=ups+6:break
            assert time.monotonic()<deadline,'No actual final UP before the quiet-window fault'
        result['last_up_us']=int(edges[-1]);result['weston_owner']=dict(pid=pid,birth=owner['birth'])
        command=' '.join(q(str(part)) for part in (tool,'/dev/input/by-path/hyn_ts',pid,owner['birth'],
            runtime+'/weston',work+'/browser-session',current['session'],work+'/input-enabled',edges[-1]))
        try:result['fault']=json.loads(shell(command,timeout=5))
        except Exception as error:
            result['fault_output']=str(getattr(error,'output',''))[-4096:]
            raise
        validate_fault(result['fault'])
        time.sleep(.7)
        result['after_gap']=snapshot();capture(current['mode']+'-after-input-gap')
        assert result['after_gap']['height']==height-toolbar,'Lost evdev stream toggled toolbar from a stale quiet candidate'
        log=shell('cat '+q(work+'/weston.log'));assert log.startswith(prefix)
        result['gap_received']='Pen configured touch stream gap: SYN_DROPPED' in log[len(prefix):]
        result['resynchronized']='Pen configured touch stream resynchronized' in log[len(prefix):]
        assert result['gap_received'] and result['resynchronized'],'Native reader did not prove recovery from the actual kernel gap'
        rect=result['after_gap']['tl'];clicks=result['after_gap']['result']['clicks']
        inject('tap',(rect['x']+rect['width']/2,toolbar+rect['y']+rect['height']/2),settle=.1)
        deadline=time.monotonic()+3
        while True:
            result['fresh_click']=snapshot()
            if result['fresh_click']['result']['clicks']==clicks+['tl']:break
            assert time.monotonic()<deadline,'Fresh input did not recover after resynchronization'
            time.sleep(.05)
        assert result['fresh_click']['result']['trusted'] is True
        pairs();result['clean_hide']=expect_height(height)
        pairs();result['clean_show']=expect_height(height-toolbar)
        assert shell('cat '+q(work+'/browser-session'))==current['session']
        assert stat_identity(shell('cat /proc/'+pid+'/stat'))['birth']==owner['birth']
        result['verified']=True
    finally:client.close()
