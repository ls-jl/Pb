# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Finite, read-only key/touch counts around one owned display transition."""
import json
import os
from pathlib import Path
import re
import select
import shlex
import subprocess


def typed_counts(row):
    assert row.get('kind_overflow') == 0, 'Incomplete event type accounting'
    kinds = row.get('kinds')
    assert isinstance(kinds, list) and len(kinds) <= 16, 'Missing event types'
    observed = {}
    for kind in kinds:
        assert isinstance(kind, dict) and all(type(kind.get(key)) is int for key in ('type','code','value_class','count'))
        event_type, code, state, count = (kind[key] for key in ('type','code','value_class','count'))
        assert event_type in (1,3) and 0 <= code <= 65535 and count > 0
        if event_type == 1:
            assert state in (0,1,2,3)
        elif code == 57:
            assert state in (0,1)
        else:
            assert state == -1
        key = (event_type,code,state)
        assert key not in observed, 'Duplicate event type'
        observed[key] = count
    assert sum(observed.values()) == row['meaningful'] <= row['records'], 'Inconsistent event total'
    assert sum(count for (kind,_,state),count in observed.items() if kind == 1 and state == 1) == row['keys']
    assert observed.get((3,57,1),0) == row['contacts']
    return observed


class ActivityWindow:
    def __init__(self, serial, executable, touch, touch_name, output, record, popen=subprocess.Popen):
        assert serial in ('MEA2300009007113','MEB0400008900794')
        assert executable.startswith('/userdisk/pen-rotation-') and executable.endswith('/input-activity')
        assert touch in ('/dev/input/by-path/sitronix_ts_spi','/dev/input/by-path/hyn_ts')
        assert isinstance(touch_name,str) and 0 < len(touch_name) < 128
        assert re.fullmatch('power-[1-3]',record['label'])
        self.command=['adb','-s',serial,'shell','exec '+shlex.quote(executable)+' 18 '+
            shlex.quote('rk805 pwrkey')+' /dev/input/by-path/rk805-pwrkey '+shlex.quote(touch_name)+' '+shlex.quote(touch)]
        self.output=Path(output);self.record=record;self.popen=popen;self.process=None;self.errors=None
        self.touch_name=touch_name

    def __enter__(self):
        self.errors=(self.output/(self.record['label']+'-input-activity.err')).open('x')
        os.fchmod(self.errors.fileno(),0o600)
        self.record['input_activity']=dict(state='starting',read_only=True,seconds=18)
        try:
            self.process=self.popen(self.command,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                stderr=self.errors,text=True)
            assert select.select([self.process.stdout],[],[],5)[0], 'Read-only input observer not ready'
            ready=json.loads(self.process.stdout.readline())
            assert ready.get('ready') is True and ready.get('read_only') is True and ready.get('devices')==2
            assert ready.get('accounting_version') == 2, 'Typed input observer required'
            assert type(ready.get('monotonic_ns')) is int and ready['monotonic_ns']>0
            self.record['input_activity'].update(state='observing',ready=ready)
            return self
        except BaseException:
            try:self.finish()
            except BaseException:pass
            raise

    def finish(self):
        try:
            if self.process is None:return
            # Wait for the native deadline, not a fabricated successful stop.
            # A transport/deadline error never authorizes killing another process.
            output=self.process.communicate(timeout=25)[0]
            result=json.loads(output)
            assert self.process.returncode==0 and result.get('complete') is True
            sources=result.get('sources')
            assert isinstance(sources,list) and len(sources)==2
            assert sources[0].get('name')=='rk805 pwrkey' and sources[1].get('name')==self.touch_name
            assert type(result.get('ended_ns')) is int and result['ended_ns']>self.record['input_activity'].get('ready',{}).get('monotonic_ns',0)
            expected=self.record.get('expected_power_presses',0)
            assert type(expected) is int and expected>=0
            for row in sources:
                assert all(type(row.get(key)) is int and row[key]>=0 for key in ('records','meaningful','contacts','keys','dropped'))
                assert row['dropped']==0,'Incomplete input event stream'
                typed_counts(row)
            power=typed_counts(sources[0])
            clear=(set(power) <= {(1,116,0),(1,116,1)} and power.get((1,116,0),0)==expected
                and power.get((1,116,1),0)==expected and sources[1]['meaningful']==0)
            self.record['input_activity'].update(state='complete',result=result,expected_power_presses=expected,
                no_additional_key_or_touch=clear)
        except BaseException as error:
            self.record['input_activity'].update(state='unproven',error=str(error))
            raise
        finally:
            if self.errors:self.errors.close();self.errors=None

    def __exit__(self, kind, value, trace):
        try:self.finish()
        except BaseException:
            if kind is None:raise
        if kind is None:
            assert self.record['input_activity'].get('no_additional_key_or_touch') is True, 'Additional input invalidates the controlled display trial'
        return False
