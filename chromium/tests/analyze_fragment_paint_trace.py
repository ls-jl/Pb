# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Exact-frame fragment diagnosis; nested inclusive times are never added."""
import argparse
import csv
import io
import json
from pathlib import Path
import subprocess

from analyze_main_frame_trace import trace_id,unique,union_duration
from analyze_paint_layer_trace import digest,run as analyze_layers
from miniapp_rotation_trial import verify_paint_cache_trace_archive
from native_frame_trace import distribution
from pipeline_trace import FRAGMENT_TRACE_CATEGORY

NAMES=('Pen.FragmentBlockChildren','Pen.FragmentLineBoxes','Pen.FragmentText','Pen.FragmentReplaced')
LAYER_NAMES=('Pen.PaintLayer','Pen.PaintLayerCull','Pen.PaintLayerSubsequence',
             'Pen.PaintLayerChildren','Pen.PaintLayerPhase')
LAYER_CATEGORY='disabled-by-default-blink.debug'


def analyze_fragments(rows,matches,*,paint_tree=False):
    names=NAMES+LAYER_NAMES if paint_tree else NAMES
    frames=unique(matches,lambda r:(r['upid'],r['main_id']));selected={};seen=set();outside=0
    assert len(rows)<=400000,'Unbounded paint scope trace'
    for r in rows:
        assert r['slice'] not in seen,'Repeated fragment slice';seen.add(r['slice'])
        key=(r['upid'],r['main_id'])
        if key not in frames:outside+=1;continue
        assert r['main_slice']==frames[key]['main_slice'],'Wrong main ancestor'
        assert r['kind'] in names
        assert r['category']==(LAYER_CATEGORY if r['kind'] in LAYER_NAMES else FRAGMENT_TRACE_CATEGORY)
        assert all(type(r[k]) is int and r[k]>0 for k in ('slice','ts','upid','utid','main_ts'))
        assert type(r['dur']) is int and r['dur']>=0,'Incomplete fragment scope'
        if r['kind'] in NAMES or r['kind']=='Pen.PaintLayerPhase':
            assert type(r['phase']) is int and 0<=r['phase']<=12
        else:assert r['phase'] is None,'Unexpected phase on unphased layer scope'
        assert type(r['main_dur']) is int and r['main_dur']>=0
        assert r['main_ts']<=r['ts']<=r['ts']+r['dur']<=r['main_ts']+r['main_dur'],'Fragment outside main'
        selected[r['slice']]=r
    assert selected,'No actual source-bound fragment scopes'
    groups={}
    for r in selected.values():
        parent=r['parent_fragment'];chain={r['slice']}
        while parent is not None:
            assert type(parent) is int and parent in selected and parent not in chain and len(chain)<256,'Invalid fragment ancestry'
            p=selected[parent];chain.add(parent)
            assert all(r[k]==p[k] for k in ('upid','utid','main_id','main_slice','main_ts','main_dur')),'Cross-thread/frame fragment parent'
            assert p['ts']<=r['ts'] and r['ts']+r['dur']<=p['ts']+p['dur'],'Fragment outside parent'
            parent=p['parent_fragment']
        groups.setdefault((r['upid'],r['main_id']),[]).append(r)
    per_main=[]
    for (upid,identity),values in groups.items():
        assert len({r['utid'] for r in values})==1
        children={r['slice']:[] for r in values}
        for r in values:
            if r['parent_fragment'] is not None:children[r['parent_fragment']].append(r)
        own={};cpu={};cpu_status='complete'
        for r in values:
            nested=children[r['slice']]
            spans=sorted((c['ts'],c['ts']+c['dur']) for c in nested)
            assert all(spans[i-1][1]<=spans[i][0] for i in range(1,len(spans))),'Overlapping fragment siblings'
            own[r['slice']]=r['dur']-sum(end-start for start,end in spans)
            assert own[r['slice']]>=0
            valid=all(type(v.get('thread_ts')) is int and v['thread_ts']>=0 and
                type(v.get('thread_cpu')) is int and 0<=v['thread_cpu']<=v['dur'] for v in [r,*nested])
            if not valid:
                cpu_status='unknown';continue
            cpu_spans=sorted((c['thread_ts'],c['thread_ts']+c['thread_cpu']) for c in nested)
            if any(start<r['thread_ts'] or end>r['thread_ts']+r['thread_cpu'] for start,end in cpu_spans) or \
                    any(cpu_spans[i-1][1]>cpu_spans[i][0] for i in range(1,len(cpu_spans))):
                cpu_status='unknown';continue
            value=r['thread_cpu']-sum(end-start for start,end in cpu_spans)
            if not 0<=value<=own[r['slice']]:cpu_status='unknown'
            else:cpu[r['slice']]=value
        roots=sorted((r['ts'],r['ts']+r['dur']) for r in values if r['parent_fragment'] is None)
        assert all(roots[i-1][1]<=roots[i][0] for i in range(1,len(roots))),'Overlapping fragment roots'
        total=union_duration([(r['ts'],r['ts']+r['dur']) for r in values])
        assert total==sum(own.values()),'Exclusive fragment wall accounting lost work'
        if cpu_status=='complete':
            root_cpu=sorted((r['thread_ts'],r['thread_ts']+r['thread_cpu']) for r in values if r['parent_fragment'] is None)
            if any(root_cpu[i-1][1]>root_cpu[i][0] for i in range(1,len(root_cpu))):cpu_status='unknown'
        inclusive={name:union_duration([(r['ts'],r['ts']+r['dur']) for r in values if r['kind']==name])/1e6
            for name in names if any(r['kind']==name for r in values)}
        exclusive={name:sum(own[r['slice']] for r in values if r['kind']==name)/1e6 for name in inclusive}
        exclusive_cpu=None if cpu_status!='complete' else {
            name:sum(cpu[r['slice']] for r in values if r['kind']==name)/1e6 for name in inclusive}
        per_main.append(dict(upid=upid,main_id=identity,cohort=frames[(upid,identity)]['terminal'],
            scopes=len(values),fragment_union_ms=total/1e6,inclusive_union_ms=inclusive,
            exclusive_wall_ms=exclusive,exclusive_cpu_ms=exclusive_cpu,cpu_status=cpu_status))
    return dict(selected_main_frames=len(frames),observed_main_frames=len(groups),scope_count=len(selected),
        outside_selected_events=outside,per_main=per_main,
        inclusive_union_ms={name:distribution([r['inclusive_union_ms'][name] for r in per_main if name in r['inclusive_union_ms']])
            for name in names if any(name in r['inclusive_union_ms'] for r in per_main)},
        exclusive_wall_ms={name:distribution([r['exclusive_wall_ms'][name] for r in per_main if name in r['exclusive_wall_ms']])
            for name in names if any(name in r['exclusive_wall_ms'] for r in per_main)},
        cpu_complete_frames=sum(r['cpu_status']=='complete' for r in per_main),
        limits=['Source-bound synchronous slice ancestry on the exact selected main thread/frame.',
                'Exclusive instrumented wall conserves the fragment union; uninstrumented work is not assigned.',
                'Families/phases overlap inclusively; their quantiles must not be added as a fake frame budget.',
                'CPU is unknown for any missing/inconsistent subtree counter. Instrumentation is not a speedup or performance pass.',
                'Combined paint-tree mode excludes child layer and fragment scopes from each other; fragment-only mode does not.',
                'Exclusive time still includes uninstrumented work, trace overhead and descheduling; it is not an isolated function CPU cost.'])


def run(receipt_path,archive,processor,*,paint_tree=False):
    receipt=json.loads(receipt_path.read_text());assert digest(archive)==receipt['archive_sha256']
    metadata=json.loads((archive.parent/'package-receipt.json').read_text())
    patch=verify_paint_cache_trace_archive(archive,metadata,'0450-opt-in-fragment-paint-stage-trace.patch')
    result=analyze_layers(receipt_path,archive,processor,foreground_costs=True)
    for output in result['rounds']:
        mode=next(r for r in receipt['modes'] if r['mode']==output['mode'])
        trial=next(r for r in mode['performance_checks'] if r['round']==output['round'])
        meta=trial['chromium_pipeline_trace']
        assert meta.get('paint_fragment_category')==FRAGMENT_TRACE_CATEGORY and meta.get('paint_fragment_category_registered') is True
        path=receipt_path.parent/meta['file']
        names=','.join("'"+name+"'" for name in (NAMES+LAYER_NAMES if paint_tree else NAMES))
        sql=f"""SELECT s.id AS slice,s.name AS kind,s.category,s.ts,s.dur,s.thread_ts,s.thread_dur AS thread_cpu,
          t.upid,t.utid,m.id AS main_slice,m.ts AS main_ts,m.dur AS main_dur,
          extract_arg(m.arg_set_id,'main_frame_pipeline.main_frame_id') AS main_id,
          extract_arg(s.arg_set_id,'debug.phase') AS phase,
          (SELECT a.id FROM ancestor_slice(s.id) a WHERE a.name IN ({names}) ORDER BY a.depth DESC LIMIT 1) AS parent_fragment
          FROM slice s JOIN ancestor_slice(s.id) m ON m.name='ProxyMain::BeginMainFrame'
          JOIN thread_track tt ON tt.id=s.track_id JOIN thread t ON t.utid=tt.utid
          JOIN process p ON p.upid=t.upid WHERE p.name='Renderer' AND s.name IN ({names}) ORDER BY s.ts"""
        raw=subprocess.run([str(processor),'query',str(path),sql],check=True,capture_output=True,text=True,timeout=60)
        rows=[]
        for v in csv.DictReader(io.StringIO(raw.stdout)):
            row={k:v[k] for k in ('kind','category')}
            for k in ('slice','ts','dur','thread_ts','thread_cpu','upid','utid','main_slice','main_ts','main_dur','phase','parent_fragment'):
                row[k]=None if v[k] in ('','[NULL]') else int(v[k])
            row['main_id']=trace_id(v['main_id']);rows.append(row)
        output['paint_tree' if paint_tree else 'paint_fragments']=analyze_fragments(rows,output['matches'],paint_tree=paint_tree)
    result.update(kind='id_joined_fragment_paint_trace',fragment_patch_sha256=patch,fragment_analysis_sha256=digest(Path(__file__)))
    result['combined_paint_tree']=paint_tree
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--receipt',type=Path,required=True)
    parser.add_argument('--archive',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--processor',type=Path,default=Path('/srv/Pb-build/sdk/host/bin/trace_processor_shell-v55.3'))
    parser.add_argument('--paint-tree',action='store_true',help='Attribute layer and fragment scopes in one exclusive ancestry tree; no new capture')
    args=parser.parse_args();result=run(args.receipt,args.archive,args.processor,paint_tree=args.paint_tree)
    with args.output.open('x') as out:json.dump(result,out,indent=2);out.write('\n')
    key='paint_tree' if args.paint_tree else 'paint_fragments'
    print(json.dumps([dict(mode=r['mode'],round=r['round'],**{k:v for k,v in r[key].items() if k!='per_main'}) for r in result['rounds']],indent=2))
