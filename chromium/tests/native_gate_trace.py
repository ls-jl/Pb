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
"""Correlate real event-loop gate spans, not causal or physical-presentation proof."""
import json
import re
from native_frame_trace import checked_trace_records, distribution

VISIBILITY_PHASES=('snapshot','import','map','sync_start','scan','sync_end','close')


def read_visibility_cost(log,gate):
    metas=[json.loads(row) for row in re.findall(r'Pen visibility cost meta: (\{[^\n]+\})$',log,re.M)]
    selected=[row for row in metas if row.get('trace_ns')==gate['started_ns']]
    rows=[json.loads(row) for row in re.findall(r'Pen visibility cost row: (\{[^\n]+\})$',log,re.M)]
    rows=[row for row in rows if row.get('trace_ns')==gate['started_ns']]
    if not selected and not rows:return None
    assert len(selected)==1,'Missing/repeated visibility cost metadata'
    meta=selected[0]
    for key in ('version','trace_ns','samples','clock_errors','fault_samples','minor_faults','major_faults'):
        assert type(meta[key]) is int and 0<=meta[key]<2**64
    assert meta['version']==1 and meta['clock_errors']==0,'Invalid visibility profile clock'
    count=meta['samples'];assert count<=gate['count'] and meta['fault_samples']<=count
    if 'copy_results' in meta:
        assert type(meta['copy_results']) is int and 0<=meta['copy_results']<=count
    states=meta['states']
    assert type(states) is list and len(states)==5 and all(type(v) is int and 0<=v<=count for v in states)
    assert sum(states)==count
    assert meta['fault_samples'] or meta['minor_faults']==meta['major_faults']==0
    assert len(rows)==len(VISIBILITY_PHASES) and [row['phase'] for row in rows]==list(range(len(VISIBILITY_PHASES)))
    phases={};total=0
    for row,name in zip(rows,VISIBILITY_PHASES):
        assert all(type(row[key]) is int and 0<=row[key]<2**64 for key in ('phase','total_us','max_us'))
        assert row['max_us']<=row['total_us']<=row['max_us']*count
        total+=row['total_us']
        phases[name]=dict(total_ms=row['total_us']/1000,mean_ms=row['total_us']/count/1000 if count else None,
            max_ms=row['max_us']/1000 if count else None)
    elapsed=sum(row['visibility_ns'] for row in gate['records'])//1000
    assert total<=elapsed,'Visibility costs exceed actual measured checks'
    return dict(**meta,phases=phases,elapsed_ms=elapsed/1000,unattributed_ms=(elapsed-total)/1000,
        minor_faults_per_observed_sample=meta['minor_faults']/meta['fault_samples'] if meta['fault_samples'] else None,
        limits=['Whole explicit trace, not just the active presentation window; mean/max are not P95.',
            'Thread fault deltas cover the complete alpha scan; fault counts alone do not identify their time cost.',
            'Fresh plane checks, imports, paired CPU sync and complete alpha coverage are unchanged.'])

def read_gate_trace(log, frame):
    metadata=[json.loads(row) for row in re.findall(r'Pen gate trace meta: (\{[^\n]+\})$',log,re.M)]
    if not metadata:return None  # Older platform: missing evidence, never a gate pass.
    selected=[row for row in metadata if row.get('started_ns')==frame['started_ns']]
    assert len(selected)==1,'Missing or repeated input-gate trace metadata'
    meta=selected[0]
    rows=[json.loads(row) for row in re.findall(r'Pen gate trace row: (\{[^\n]+\})$',log,re.M)]
    rows=[row for row in rows if row.get('trace_ns')==meta['started_ns']]
    gate=validate_gate_trace({**meta,'records':rows},frame)
    costs=read_visibility_cost(log,gate)
    if costs is not None:gate['visibility_cost']=costs
    from native_alpha_trace import read_alpha_trace
    alpha=read_alpha_trace(log,gate['started_ns'],gate['stopped_ns'])
    if alpha is not None:gate['alpha_timing_trace']=alpha
    return gate


def validate_gate_trace(gate,frame):
    assert type(gate['version']) is int and gate['version']==1
    assert gate['started_ns']==frame['started_ns'] and gate['stopped_ns']==frame['stopped_ns']
    for field in ('dropped','clock_errors','count'):
        assert type(gate[field]) is int and gate[field]>=0
    assert gate['dropped']==gate['clock_errors']==0,'Incomplete or invalid input-gate trace'
    assert gate['count']<=512
    skips=gate.get('idle_skips')
    assert skips is None or type(skips) is int and 0<=skips<2**32
    assert gate['count'] or skips,'No recorded gate checks or explicit idle-skip evidence'
    rows=gate['records']
    assert len(rows)==gate['count'] and [r['index'] for r in rows]==list(range(gate['count']))
    previous=gate['started_ns']
    for row in rows:
        assert row['trace_ns']==gate['started_ns']
        assert all(type(row[key]) is int and 0<=row[key]<2**64 for key in
            ('begin_ns','end_ns','visibility_ns','source','state','allowed'))
        assert previous<=row['begin_ns']<=row['end_ns']<=gate['stopped_ns']
        assert row['visibility_ns']<=row['end_ns']-row['begin_ns']
        assert row['source'] in (1,2,3,4) and row['state'] in range(6) and row['allowed'] in (0,1)
        previous=row['end_ns']
    return gate


def analyze_gate_trace(gate, frame, snapshots, accelerated):
    validate_gate_trace(gate,frame)
    records=checked_trace_records(frame,accelerated)
    first,last=snapshots[0]['sampled_ns'],snapshots[-1]['sampled_ns']
    spans=[row for row in gate['records'] if row['begin_ns']<last and row['end_ns']>first]
    assert spans or gate.get('idle_skips'),'No input-gate observation in measured KMS window'
    pairs=[(old,row) for old,row in zip(records,records[1:]) if first<row['atomic_done_ns']<=last]
    assert len(pairs)==snapshots[-1]['commits']-snapshots[0]['commits']
    intervals=[]
    for old,row in pairs:
        left,right=old['atomic_done_ns'],row['atomic_done_ns']
        overlap=sum(max(0,min(right,g['end_ns'])-max(left,g['begin_ns'])) for g in spans)/1e6
        intervals.append(dict(serial=row['serial'],interval_ms=(right-left)/1e6,gate_overlap_ms=overlap))
    tails=[row for row in intervals if row['interval_ms']>50]
    return dict(checks=len(spans),idle_skips_in_trace=gate.get('idle_skips'),sources={name:sum(row['source']==source for row in spans)
        for source,name in ((1,'timer'),(2,'evdev'),(3,'gesture'),(4,'completion'))},
        check_duration=distribution([(row['end_ns']-row['begin_ns'])/1e6 for row in spans]) if spans else None,
        visibility_duration=distribution([row['visibility_ns']/1e6 for row in spans]) if spans else None,
        frames=len(pairs),slow_frames=len(tails),slow_frames_with_gate=sum(row['gate_overlap_ms']>0 for row in tails),
        all_frames_with_gate=sum(row['gate_overlap_ms']>0 for row in intervals),
        max_frame_gate_overlap_ms=max(row['gate_overlap_ms'] for row in intervals),tail_examples=tails[:128],
        verified=True,limits=['Temporal overlap is correlation, not proof that visibility causes a late frame.',
            'Gate duration includes permission/scene IO and visibility; visibility duration includes CPU access/synchronization.',
            'KMS software completion and stopped pixels do not measure physical input or panel latency.'])
