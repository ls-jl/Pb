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
"""Intersect exact joined input phases with owned GPU stalls; never infer causality."""
from native_frame_trace import distribution


def _phase_index(matches, phases):
    events={};seen=set();groups={};by_event={}
    for event in matches:
        key=event['event_slice']
        assert type(key) is int and key>=0 and key not in events,'Repeated input identity'
        assert type(event['generated_ns']) is int and type(event['kms_ns']) is int
        assert 0<event['generated_ns']<=event['kms_ns']
        events[key]=event;by_event[key]=[]
    assert events,'No verified input/native joins'
    for phase in phases:
        key=phase['event'];assert key in events,'Unknown input phase owner'
        assert all(type(phase[k]) is int for k in ('phase','event_ts','event_dur','ts','dur'))
        event=events[key]
        assert phase['phase']>=0 and phase['event_ts']==event['generated_ns']
        assert phase['event_dur']>=0 and phase['dur']>=0
        assert phase['event_ts']<=phase['ts']<=phase['ts']+phase['dur']<=phase['event_ts']+phase['event_dur']
        identity=(key,phase['phase'])
        assert identity not in seen,'Repeated phase identity'
        seen.add(identity);by_event[key].append(phase)
        groups.setdefault((event['type'],phase['name']),[]).append(phase['dur']/1e6)
    assert all(by_event.values()),'Missing input phase tree'
    return events,by_event,groups


def attribute_scroll_stalls(matches, phases, stalls):
    events,by_event,groups=_phase_index(matches,phases)
    assert all(type(event['gpu_upid']) is int and event['gpu_upid']>0 for event in events.values())
    seen_stalls=set()
    for stall in stalls:
        assert all(type(stall[k]) is int for k in ('id','ts','dur','gpu_upid'))
        assert stall['id']>=0 and stall['ts']>0 and stall['dur']>0 and stall['gpu_upid']>0
        assert stall['id'] not in seen_stalls,'Repeated GPU stall identity'
        seen_stalls.add(stall['id'])
    rows=[]
    for key,event in events.items():
        intersections=[]
        for stall in stalls:
            if stall['gpu_upid']!=event['gpu_upid']:continue
            begin=max(event['generated_ns'],stall['ts'])
            end=min(event['kms_ns'],stall['ts']+stall['dur'])
            if begin>=end:continue
            overlaps=[]
            for phase in by_event[key]:
                first=max(begin,phase['ts']);last=min(end,phase['ts']+phase['dur'])
                if first<last:overlaps.append(dict(phase=phase['phase'],name=phase['name'],overlap_ms=(last-first)/1e6))
            intersections.append(dict(stall=stall['id'],overlap_ms=(end-begin)/1e6,phases=overlaps))
        rows.append(dict(event_slice=key,type=event['type'],display_id=event['display_id'],
            native_serial=event['native_serial'],generated_ns=event['generated_ns'],kms_ns=event['kms_ns'],
            input_to_kms_ms=(event['kms_ns']-event['generated_ns'])/1e6,stall_intersections=intersections))
    return dict(events=len(rows),events_overlapping_owned_gpu_stall=sum(bool(r['stall_intersections']) for r in rows),
        unique_presented_frames=len({r['native_serial'] for r in rows}),
        phases=[dict(type=kind,phase=name,timing=distribution(values)) for (kind,name),values in sorted(groups.items())],
        rows=sorted(rows,key=lambda r:r['input_to_kms_ms'],reverse=True),
        limits=['Phase scopes nest and overlap; neither durations nor independent quantiles may be added.',
            'Same-process temporal overlap is not a dependency edge or proof of exclusive CPU/GPU cost.',
            'Multiple inputs may coalesce into one presented frame; both counts remain explicit.',
            'Only exact input/display/native joins are used; missing/unassigned inputs stay in the parent report.'])


def _union_ns(intervals):
    total=0;until=0
    for first,last in sorted(intervals):
        total+=max(0,last-max(until,first));until=max(until,last)
    return total


def attribute_input_phases(matches,phases):
    """Per-event phase unions, with actual tree ancestry and no GPU inference."""
    assert len(matches)<=10000 and len(phases)<=300000,'Unbounded phase input'
    events,by_event,_=_phase_index(matches,phases)
    owners={}
    for p in phases:
        assert p['phase'] not in events,'Nested joined input root'
        assert owners.get(p['phase'],p['event'])==p['event'],'Phase has multiple input owners'
        owners[p['phase']]=p['event']
    groups={};rows=[]
    for key,event in events.items():
        tree={p['phase']:p for p in by_event[key]};bounds={}
        for p in tree.values():
            assert type(p['name']) is str and 0<len(p['name'])<=256,'Invalid phase name'
            assert type(p['parent']) is int and type(p['depth']) is int and 1<=p['depth']<=64
            assert p['phase']!=key and p['parent']!=p['phase'],'Invalid phase ancestry'
            if p['depth']==1:
                assert p['parent']==key,'Missing direct event owner'
            else:
                assert p['parent'] in tree,'Missing ancestor phase'
                parent=tree[p['parent']]
                assert parent['depth']==p['depth']-1,'Non-contiguous phase ancestry'
                assert parent['ts']<=p['ts']<=p['ts']+p['dur']<=parent['ts']+parent['dur'],'Phase escapes its parent'
            bounds.setdefault(p['name'],[]).append((p['ts'],p['ts']+p['dur']))
        root=by_event[key][0]
        assert all(p['event_dur']==root['event_dur'] for p in tree.values()),'Conflicting event root duration'
        union=_union_ns([(p['ts'],p['ts']+p['dur']) for p in tree.values()])
        assert 0<=union<=root['event_dur']
        phase_union={name:_union_ns(spans)/1e6 for name,spans in bounds.items()}
        for name,value in phase_union.items():groups.setdefault((event['type'],name),[]).append(value)
        rows.append(dict(event_slice=key,type=event['type'],display_id=event['display_id'],native_serial=event['native_serial'],
            input_to_kms_ms=(event['kms_ns']-event['generated_ns'])/1e6,root_wall_ms=root['event_dur']/1e6,
            event_end_to_kms_ms=(event['kms_ns']-event['generated_ns']-root['event_dur'])/1e6,
            phase_union_ms=union/1e6,unscoped_root_ms=(root['event_dur']-union)/1e6,
            phases=phase_union,phase_count=len(tree)))
    return dict(events=len(rows),unique_presented_frames=len({r['native_serial'] for r in rows}),
        phases=[dict(type=kind,phase=name,event_count=len(values),timing=distribution(values)) for (kind,name),values in sorted(groups.items())],
        rows=rows,gpu_stalls_inspected=False,performance_accepted=False,
        limits=['Each phase name is unioned within an event before computing distributions; distinct phases can still overlap.',
            'Root/phase durations are logical wall time, not CPU execution or proven causal dependencies.',
            'The signed event-end-to-KMS interval is not clamped; feedback and KMS observations are different boundaries.',
            'No GPU/shader stall query is performed; unavailable GPU timing is not zero.',
            'Exact joined/coalesced input and presented-frame counts remain separate; unmatched events stay in the parent report.'])
