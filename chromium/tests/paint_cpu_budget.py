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
"""Exact-main-frame coarse CPU accounting; never repair invalid trace clocks."""
from collections import Counter
from analyze_main_frame_trace import MAIN,PHASES,DRAW,ABORT,trace_id
from native_frame_trace import distribution


def budget_query(main_ids):
    assert main_ids and len(main_ids)<=10000
    assert all(type(value) is int and value>0 for value in main_ids)
    assert len(set(main_ids))==len(main_ids)
    selected=','.join(map(str,main_ids))
    # This standard recursive SQL also executes against the host SQLite fixture.
    # No nearest-time match or CPU counter from another thread is introduced.
    return f"""WITH RECURSIVE tree(main_slice,slice,depth) AS (
      SELECT id,id,0 FROM slice WHERE id IN ({selected})
      UNION ALL SELECT tree.main_slice,s.id,tree.depth+1 FROM tree
        JOIN slice s ON s.parent_id=tree.slice WHERE tree.depth<256
    ) SELECT tree.main_slice,tree.depth,s.id AS slice,s.parent_id,s.name AS kind,
      s.category,s.track_id,s.ts,s.dur,s.thread_ts,s.thread_dur AS thread_cpu,
      t.upid,t.utid,p.name AS process,
      extract_arg(s.arg_set_id,'main_frame_pipeline.main_frame_id') AS main_id
      FROM tree JOIN slice s ON s.id=tree.slice
      LEFT JOIN thread_track tt ON tt.id=s.track_id LEFT JOIN thread t ON t.utid=tt.utid
      LEFT JOIN process p ON p.upid=t.upid ORDER BY tree.main_slice,tree.depth,s.ts,s.id
      LIMIT 300001"""


def decode_budget_rows(rows):
    output=[]
    for row in rows:
        value={key:row[key] for key in ('kind','category','process')}
        for key in ('main_slice','depth','slice','parent_id','track_id','ts','dur','thread_ts','thread_cpu','upid','utid'):
            value[key]=None if row[key] in ('','[NULL]',None) else int(row[key])
        value['main_id']=None if row['main_id'] in ('','[NULL]',None) else trace_id(str(row['main_id']))
        output.append(value)
    return output


def _clock(row):
    begin,cpu=row['thread_ts'],row['thread_cpu']
    if begin is None or cpu is None:return 'missing',None
    if type(begin) is not int or type(cpu) is not int or begin<0 or not 0<=cpu<=row['dur']:
        return 'inconsistent',None
    return 'complete',(begin,begin+cpu)


def _distribution(values):
    return distribution(values) if values else None


def analyze_budget(rows,matches):
    assert rows and len(rows)<=300000,'Missing or unbounded main-frame CPU tree'
    assert matches and len(matches)<=10000
    assert all(all(type(row[key]) is int and row[key]>0 for key in ('main_slice','upid','main_id'))
        and row['terminal'] in (DRAW,ABORT,None) for row in matches),'Invalid selected frame identity or terminal'
    frames={row['main_slice']:row for row in matches}
    assert len(frames)==len(matches),'Duplicate selected main frame'
    assert len({(row['upid'],row['main_id']) for row in matches})==len(matches)
    trees={identity:{} for identity in frames};seen=set()
    for row in rows:
        assert row['main_slice'] in frames,'Foreign CPU tree'
        assert type(row['slice']) is int and row['slice']>0 and row['slice'] not in seen,'Repeated CPU scope'
        seen.add(row['slice'])
        assert all(type(row[key]) is int for key in ('ts','dur','depth','track_id','upid','utid'))
        assert row['ts']>0 and row['dur']>=0 and 0<=row['depth']<256,'Incomplete or cyclic CPU tree'
        trees[row['main_slice']][row['slice']]=row
    per_main=[]
    for identity,match in frames.items():
        tree=trees[identity];root=tree.get(identity)
        assert root and root['kind']==MAIN and root['process']=='Renderer' and root['depth']==0
        assert root['upid']==match['upid'] and root['main_id']==match['main_id'],'Wrong main-frame identity'
        for row in tree.values():
            assert (row['upid'],row['utid'],row['track_id'])==(root['upid'],root['utid'],root['track_id']), \
                'CPU scope escaped its main thread'
            if row is root:continue
            parent=tree.get(row['parent_id'])
            assert parent and row['depth']==parent['depth']+1,'Missing or cyclic parent'
            assert parent['ts']<=row['ts'] and row['ts']+row['dur']<=parent['ts']+parent['dur'],'Scope outside parent'
        main_status,main_span=_clock(root)
        main_cpu=None if main_span is None else main_span[1]-main_span[0]
        phases={}
        for kind in PHASES:
            candidates=[row for row in tree.values() if row['kind']==kind]
            if kind=='Paint':assert all(row['category']=='devtools.timeline' for row in candidates),'Foreign Paint category'
            outer=[]
            for row in candidates:
                parent=row
                while parent['slice']!=identity:
                    parent=tree[parent['parent_id']]
                    if parent['kind']==kind:break
                else:
                    outer.append(row)
                    continue
                if parent['kind']!=kind:outer.append(row)
            outer.sort(key=lambda row:(row['ts'],row['slice']))
            assert all(a['ts']+a['dur']<=b['ts'] for a,b in zip(outer,outer[1:])),'Overlapping outer phase siblings'
            wall=sum(row['dur'] for row in outer) if outer else None
            statuses=[_clock(row) for row in outer]
            status='not-observed' if not outer else 'missing' if any(s=='missing' for s,_ in statuses) else (
                'inconsistent' if any(s!='complete' for s,_ in statuses) else main_status)
            cpu=None
            if status=='complete':
                spans=sorted(span for _,span in statuses)
                if any(a[1]>b[0] for a,b in zip(spans,spans[1:])):status='overlapping-clock'
                elif any(begin<main_span[0] or end>main_span[1] for begin,end in spans):status='outside-main-clock'
                else:cpu=sum(end-begin for begin,end in spans)
            phases[kind]=dict(root_scopes=len(outer),nested_scopes=len(candidates)-len(outer),
                nested_clock_statuses=dict(Counter(_clock(row)[0] for row in candidates if row not in outer)),
                wall_ms=None if wall is None else wall/1e6,cpu_status=status,
                cpu_ms=None if cpu is None else cpu/1e6,
                non_cpu_ms=None if cpu is None else (wall-cpu)/1e6)
        paint=phases['Paint'];paired=main_cpu is not None and paint['cpu_status']=='complete'
        per_main.append(dict(upid=match['upid'],main_id=match['main_id'],main_slice=identity,
            cohort='drawn' if match['terminal']==DRAW else 'aborted' if match['terminal']==ABORT else 'no-terminal',
            main_wall_ms=root['dur']/1e6,main_cpu_status=main_status,
            main_cpu_ms=None if main_cpu is None else main_cpu/1e6,
            phases=phases,paint_pair_complete=paired,
            outside_paint_cpu_ms=None if not paired else main_cpu/1e6-paint['cpu_ms']))
    phase_summary={}
    for kind in PHASES:
        values=[row['phases'][kind] for row in per_main]
        valid=[row for row in values if row['cpu_status']=='complete']
        phase_summary[kind]=dict(status_counts=dict(Counter(row['cpu_status'] for row in values)),
            wall_all_observed=_distribution([row['wall_ms'] for row in values if row['wall_ms'] is not None]),
            wall_with_cpu=_distribution([row['wall_ms'] for row in valid]),
            cpu=_distribution([row['cpu_ms'] for row in valid]),non_cpu=_distribution([row['non_cpu_ms'] for row in valid]))
    cohorts={}
    for cohort in ('drawn','aborted','no-terminal'):
        selected=[row for row in per_main if row['cohort']==cohort]
        paired=[row for row in selected if row['paint_pair_complete']]
        cohorts[cohort]=dict(frames=len(selected),paired_frames=len(paired),
            unknown_paint_frames=len(selected)-len(paired),
            paired_main_cpu=_distribution([row['main_cpu_ms'] for row in paired]),
            paired_paint_cpu=_distribution([row['phases']['Paint']['cpu_ms'] for row in paired]),
            paired_outside_paint_cpu=_distribution([row['outside_paint_cpu_ms'] for row in paired]))
    return dict(frames=len(per_main),per_main=per_main,phases=phase_summary,cohorts=cohorts,
        limits=['Exact process/thread/main-frame IDs and actual parent chains, never nearest-time matching.',
            'Only outer same-kind scopes are summed; different lifecycle phase budgets overlap and are not additive.',
            'Nested counter statuses remain reported but cannot override a separately valid coarse outer measurement.',
            'Missing/invalid/out-of-parent CPU clocks stay unknown; no clamping or repair of older rejected reports.',
            'Paired main-minus-Paint CPU uses the same complete frames, not subtraction of independent quantiles.',
            'Non-CPU wall is not a measured GPU, I/O or scheduler wait. Trace overhead and physical latency remain unmeasured.'])
