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
"""Finite physical sleep/wake evidence, not an implicit power-management pass."""
import hashlib
import json
from pathlib import Path
import shlex
import time
import threading
from cdp_client import Client,get_json
from native_process_sample import sample_processes

SCRIPT=Path(__file__).with_name('fixtures')/'display-power.js'
POWER='/sys/class/backlight/dcs-backlight/bl_power'
KEY='/dev/input/by-path/rk805-pwrkey'


class OffStartControl:
    """Observe three off-screen startup seconds, then restore via one wake."""
    def __init__(self,shell,tool,stopped,wait=time.sleep):
        self.shell,self.tool,self.stopped,self.wait=shell,tool,stopped,wait
        self.record={'samples':[],'keys':[],'completed':False};self.thread=None
    def key(self,sleep):
        command=shlex.quote(self.tool)+' '+shlex.quote(KEY)+' '+shlex.quote(POWER)+(' --sleep' if sleep else '')
        reply=json.loads(self.shell(command));self.record['keys'].append(reply)
        assert reply['key_events'] in (0,2)
        if reply['key_events']:assert reply['released']
    def observe(self):
        try:
            for _ in range(3):
                self.wait(1)
                row={'power':self.shell('cat '+POWER),'stopped':self.stopped(),
                    'gpu':self.shell('cat /sys/devices/platform/ff320000.gpu/power/runtime_status')}
                self.record['samples'].append(row);assert row['power']=='4'
        except BaseException as error:self.record['error']=str(error)
        finally:
            try:
                self.key(False);self.record['awake']=self.shell('cat '+POWER)=='0'
                self.record['completed']=len(self.record['samples'])==3 and 'error' not in self.record and self.record['awake']
            except BaseException as error:self.record['restore_error']=str(error)
    def start(self):
        assert self.shell('cat '+POWER)=='0'
        try:
            self.key(True);assert self.shell('cat '+POWER)=='4'
        except BaseException:
            try:self.key(False)
            except BaseException as error:self.record['restore_error']=str(error)
            raise
        self.thread=threading.Thread(target=self.observe,daemon=False);self.thread.start()
    def finish(self):
        if self.thread:
            self.thread.join(timeout=90);assert not self.thread.is_alive(),'Power restoration thread did not finish'
        return self.record


def summarize(samples):
    assert [row['phase'] for row in samples]==['awake-start','awake-end','off-start','off-end','wake-end']
    assert all(row['power'] in ('0','4') for row in samples)
    assert all(row['power']=='0' for row in (samples[0],samples[1],samples[4]))
    assert samples[2]['power']==samples[3]['power']=='4'
    first,last=samples[2:4]
    if last['stopped']:
        return dict(off_outcome='owned-browser-stopped',off_raf_delta=None,off_commits_delta=None)
    assert not first['stopped'] and first['session']==last['session']
    assert first['page'] and last['page'] and first['stats'] and last['stats']
    frames=last['page']['frames']-first['page']['frames'];commits=last['stats']['commits']-first['stats']['commits']
    assert frames>=0 and commits>=0
    return dict(off_outcome='context-lost' if last['page']['contextLost'] else
        'continued-rendering' if frames>1 or commits>1 else 'retained-without-frame-progress',
        off_raf_delta=frames,off_commits_delta=commits,
        limits=['Observed short controlled window, not energy, physical visibility or universal suspend acceptance.'])


def run_checks(endpoint,fixture_url,shell,runtime,work,current,output,evidence,tool,stats,stopped):
    assert tool.startswith('/userdisk/pen-') and tool.endswith('/display-key')
    q=shlex.quote;source=SCRIPT.read_bytes()
    result=evidence.setdefault('display_power',dict(samples=[],power_keys=[],power_management_accepted=False))
    def evaluate(expression):
        pages=[p for p in get_json(endpoint+'/json/list') if p['type']=='page']
        assert len(pages)==1 and pages[0]['url']==fixture_url,'Not the owned power fixture'
        client=Client(pages[0]['webSocketDebuggerUrl'])
        try:
            value=client.call('Runtime.evaluate',dict(expression=expression,returnByValue=True))
            assert 'exceptionDetails' not in value,value.get('exceptionDetails')
            return value['result'].get('value')
        finally:client.close()
    def key(sleep):
        reply=json.loads(shell(q(tool)+' '+q(KEY)+' '+q(POWER)+(' --sleep' if sleep else '')))
        assert reply['key_events'] in (0,2)
        if reply['key_events']:assert reply['released'] is True
        result['power_keys'].append(dict(target=4 if sleep else 0,reply=reply))
        assert shell('cat '+q(POWER))==('4' if sleep else '0')
    def sample(phase):
        row=dict(phase=phase,at=time.monotonic(),power=shell('cat '+q(POWER)),stopped=stopped(),
            gpu_runtime_status=shell('cat /sys/devices/platform/ff320000.gpu/power/runtime_status'),
            drm=shell('cat /sys/kernel/debug/dri/0/state'))
        result['samples'].append(row)
        if row['stopped']:return
        row['session']=shell('cat '+q(work+'/browser-session'))
        if row['session']!=current['session']:
            row['new_session']=True;return
        try:
            row['page']=evaluate('window.penDisplayPowerProbe.sample()')
            assert row['page'] and not row['page']['error'] and row['page']['active']
            row['stats']=stats();row['resources']=sample_processes(shell,runtime)
        except Exception as error:
            if stopped():row.update(stopped=True,stopped_during_sample=True)
            else:row['error']=str(error);raise
    assert shell('cat '+q(POWER))=='0','Explicitly wake the verified device before the controlled case'
    problem=None
    try:
        evaluate(source.decode('utf-8'));result['script_sha256']=hashlib.sha256(source).hexdigest()
        time.sleep(.3);sample('awake-start');time.sleep(2);sample('awake-end')
        assert 'Mali' in result['samples'][0]['page']['renderer']
        assert result['samples'][-1]['page']['frames']>result['samples'][0]['page']['frames']
        key(True);time.sleep(1);sample('off-start');time.sleep(5);sample('off-end')
        key(False);time.sleep(2);sample('wake-end')
        result['summary']=summarize(result['samples'])
        assert SCRIPT.read_bytes()==source
        result['completed']=True
    except BaseException as error:
        result['error']=str(error);problem=error;raise
    finally:
        try:
            key(False)
            if not stopped() and shell('cat '+q(work+'/browser-session'))==current['session']:
                evaluate('window.penDisplayPowerProbe?.stop()')
        except Exception as error:
            result['restore_error']=str(error)
            if problem is None:raise
