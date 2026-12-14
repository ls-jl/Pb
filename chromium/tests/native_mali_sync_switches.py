# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 Pb 设备验收步骤及结果统计，不含外部网页、脚本片段及输入数据。
# Only Pb device trial sequencing and metrics, excluding external pages, embedded snippets and input data.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Bounded observation of the effective fixed GPU experiment switches.

Chromium can expose a process-title command line and copy GL switches in both
upstream and embedder hooks. Identical duplicates retain the same last-wins
value. Conflicts, absent values and unexpected overrides are not a baseline.
Only allowlisted switch values are returned, never URLs or the full command.
"""
import re
import math


def _values(command,name):
    pattern=r'(?:^|[\s\x00])--'+name+r'(?:=([^\s\x00]*))?(?=[\s\x00]|$)'
    return re.findall(pattern,command)


def _baseline(command, timing):
    if type(command) is not str or not command or len(command)>65536:
        raise ValueError('Invalid bounded GPU command observation')
    def values(name):return _values(command,name)
    roles=values('type');features=values('enable-angle-features');experiments=values('pen-webgl-sync-experiment')
    diagnostics=bool(re.search(r'(?:^|[\s\x00])--pen-diagnostics(?=[\s\x00]|$)',command))
    expected='webglDrawMemoryBarrier'+(',penWebglSyncTiming' if timing else '')
    clocks=values('pen-webgl-sync-timing')
    if not (roles and all(v=='gpu-process' for v in roles) and diagnostics and features and
            all(v==expected for v in features) and experiments and
            all(v=='baseline' for v in experiments) and not values('disable-angle-features') and
            (bool(clocks) is timing) and all(v=='' for v in clocks)):
        raise ValueError('GPU observation does not prove the fixed conservative baseline')
    return dict(baseline_forced=True,angle_features=features,experiments=experiments,
                identical_angle_copies=len(features),gpu_role=True,diagnostics=True,timing=timing)


def baseline_switches(command):
    return _baseline(command,False)


def timing_switches(command):
    """Timed conservative policy, never a sample of the uninstrumented default."""
    return _baseline(command,True)


def sync_timing_records(text):
    """Parse only the timer's exact scalar schema; never return general logs."""
    if type(text) is not str or len(text)>1024*1024:
        raise ValueError('Invalid bounded timing report')
    fields=('context','interval_ns','draws','clock_errors','prepare_calls',
            'prepare_ns','prepare_max_ns','native_calls','native_ns','native_max_ns',
            'barrier_calls','barrier_ns','barrier_max_ns')
    pattern='Pen WebGL sync: '+' '.join(key+r'=([0-9]{1,20})' for key in fields)
    rows=[]
    for line in text.splitlines(keepends=True):
        if not line.startswith('Pen WebGL sync:') or not line.endswith('\n'):
            continue
        match=re.fullmatch(pattern,line.rstrip('\r\n'))
        if not match:
            raise ValueError('Malformed timing record')
        row=dict(zip(fields,map(int,match.groups())))
        if any(value>2**64-1 for value in row.values()) or not all(
                row[key]>0 for key in ('context','interval_ns','draws')) or row['clock_errors']:
            raise ValueError('Invalid timing identity/clock')
        for phase in ('prepare','native','barrier'):
            calls,total,maximum=(row[phase+suffix] for suffix in ('_calls','_ns','_max_ns'))
            if calls>row['draws'] or maximum>total or (not calls and (total or maximum)):
                raise ValueError('Inconsistent timing counters')
        if row['barrier_calls']>row['native_calls']:
            raise ValueError('Barrier without a native draw')
        rows.append(row)
    return rows


def timing_interval_within(record, window_start, previous_poll):
    """Conservatively admit a whole interval without censoring slow intervals.

    A newly observed publication happened after the prior poll. Subtract its
    measured duration from that lower bound, not from a guessed 2s cadence.
    Durations bridge the device/host clocks; their absolute epochs never mix.
    """
    if any(type(value) not in (int,float) or not math.isfinite(value)
           for value in (window_start,previous_poll)):
        raise ValueError('Invalid host observation clock')
    duration=record.get('interval_ns')
    if type(duration) is not int or not 0<duration<=2**64-1:
        raise ValueError('Invalid device interval duration')
    return previous_poll-duration/1e9>=window_start


def driver_default_switches(command):
    """Untimed native policy: no enable/disable feature overrides of any kind."""
    if type(command) is not str or not command or len(command)>65536:
        raise ValueError('Invalid bounded GPU command observation')
    roles=_values(command,'type');experiments=_values(command,'pen-webgl-sync-experiment')
    diagnostics=bool(re.search(r'(?:^|[\s\x00])--pen-diagnostics(?=[\s\x00]|$)',command))
    if not (roles and all(v=='gpu-process' for v in roles) and diagnostics and experiments and
            all(v=='driver-default' for v in experiments) and
            not _values(command,'enable-angle-features') and not _values(command,'disable-angle-features') and
            not re.search(r'(?:^|[\s\x00])--pen-webgl-sync-timing(?:[=\s\x00]|$)',command)):
        raise ValueError('GPU observation does not prove the untimed driver-default policy')
    return dict(baseline_forced=False,angle_overrides=False,experiments=experiments,
                gpu_role=True,diagnostics=True,timing=False)
