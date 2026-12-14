# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Require actual callbacks for the still-bound owned driver, not a zero sysfs exit."""
import re


def kernel_faults(lines):
    return [line for line in lines if re.search(
        r'\b(?:WARNING:|BUG:|Oops:|underflow\b|Unbalanced\b|GPU fault\b)|'
        r'\b(?:GPU|mali)\b.*(?:timed out|timeout|reset failed)',line,re.I)]


def verify_callbacks(lines, trial, stage='devices'):
    assert stage in ('devices','deep'), 'Unknown PM stage'
    assert re.fullmatch('[0-9a-f]{16}',trial), 'Invalid owned trial identity'
    prefix='pen-mali-'+trial+' ff320000.gpu: '
    events=[]
    selected=[]
    for line in lines:
        if prefix not in line:continue
        text=line.split(prefix,1)[1]
        if 'kbase_device_suspend' not in text and 'kbase_device_resume' not in text:continue
        match=re.fullmatch(r'(calling )?kbase_device_(suspend|resume)\+0x[0-9a-f]+/0x[0-9a-f]+ '
            r'\[bifrost_kbase\](?: @ [0-9]+, parent: platform| returned ([-0-9]+) after [0-9]+ usecs)',text)
        assert match, 'Unrecognized GPU PM callback evidence'
        if match[1]:
            assert match[3] is None, 'Malformed GPU PM entry'
            events.append('enter-'+match[2])
        else:
            assert match[3]=='0', 'GPU PM callback failed'
            events.append('return-'+match[2])
        selected.append(line)
    assert events==['enter-suspend','return-suspend','enter-resume','return-resume'], 'Missing/reordered/duplicate bound GPU PM callbacks'
    if stage=='devices':
        assert any('PM: suspend debug: Waiting for ' in line for line in lines), 'Missing kernel PM devices-test boundary'
    else:
        assert not any('PM: suspend debug:' in line for line in lines), 'Debug PM is not physical sleep'
    return dict(callbacks=selected,driver_callbacks_verified=True,physical_suspend_accepted=False)


def verify_deep_evidence(lines,trial,result,before,after):
    evidence=verify_callbacks(lines,trial,'deep')
    assert type(result) is dict and set(result)=={'attempted','kernel_returned','restored','rtc_fired','suspended_ns'}, 'Invalid native deep receipt'
    assert all(result[key] is True for key in ('attempted','kernel_returned','restored','rtc_fired')), 'Missing native deep/RTC evidence'
    assert type(result['suspended_ns']) is int and 1000000000<=result['suspended_ns']<=30000000000, 'No bounded physical sleep clock interval'
    assert all(type(value) is int and value>=0 for value in (*before,*after)) and \
        len(before)==len(after)==2 and after==(before[0]+1,before[1]), 'Kernel suspend counters did not advance cleanly'
    def index(marker):
        rows=[n for n,line in enumerate(lines) if marker in line]
        assert len(rows)==1, 'Missing/duplicate deep phase: '+marker
        return rows[0]
    sequence=[index('PM: suspend entry (deep)'),lines.index(evidence['callbacks'][1]),
        index('Disabling non-boot CPUs ...'),index('Enabling non-boot CPUs ...'),
        lines.index(evidence['callbacks'][2]),index('PM: suspend exit')]
    assert sequence==sorted(set(sequence)), 'Deep phases are not ordered'
    return dict(evidence,physical_sleep_observed=True,bound_idle_deep_cycle_verified=True,
        suspended_ns=result['suspended_ns'])
