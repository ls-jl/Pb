# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Source-bound, exact-main-frame PaintLayer diagnosis; inclusive phases overlap."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import subprocess

from analyze_main_frame_trace import analyze,union_duration,unique,trace_id
from native_frame_trace import distribution
from miniapp_rotation_trial import verify_paint_cache_trace_archive

NAMES=('Pen.PaintLayer','Pen.PaintLayerCull','Pen.PaintLayerSubsequence','Pen.PaintLayerChildren','Pen.PaintLayerPhase')

def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def _disjoint(spans,label):
    ordered=sorted(spans)
    assert all(ordered[i-1][1]<=ordered[i][0] for i in range(1,len(ordered))),label
    return ordered

def _foreground_costs(groups):
    per_main=[];missing=inconsistent=0
    for (upid,main_id),values in groups.items():
        layers={r['slice']:r for r in values if r['kind']=='Pen.PaintLayer'}
        children={identity:[] for identity in layers}
        for r in layers.values():
            if r['parent_layer'] is not None:children[r['parent_layer']].append(r)
        _disjoint([(r['ts'],r['ts']+r['dur']) for r in layers.values() if r['parent_layer'] is None],
            'Overlapping root layer siblings')
        self_rows=[]
        for identity,r in layers.items():
            spans=_disjoint([(child['ts'],child['ts']+child['dur']) for child in children[identity]],
                'Overlapping layer siblings')
            own=r['dur']-sum(end-start for start,end in spans)
            assert own>=0
            self_rows.append((identity,own,bool(spans)))
        total=union_duration([(r['ts'],r['ts']+r['dur']) for r in layers.values()])
        assert sum(own for _,own,_ in self_rows)==total,'Exclusive layer accounting lost work'
        foreground={r['slice']:r for r in values if r['kind']=='Pen.PaintLayerPhase' and r['phase']==5}
        statuses={}
        for identity,r in foreground.items():
            assert all(k in r for k in ('thread_ts','thread_cpu','same_phase_parent')),'Missing explicit CPU fields'
            seen={identity};parent=r['same_phase_parent']
            while parent is not None:
                assert type(parent) is int and parent in foreground and parent not in seen and len(seen)<256,'Invalid foreground ancestry'
                owner=foreground[parent];seen.add(parent)
                assert owner['ts']<=r['ts'] and r['ts']+r['dur']<=owner['ts']+owner['dur']
                parent=owner['same_phase_parent']
            stamp,cpu=r['thread_ts'],r['thread_cpu']
            status='missing' if stamp is None or cpu is None else 'complete' if (
                type(stamp) is int and stamp>=0 and type(cpu) is int and 0<=cpu<=r['dur']) else 'inconsistent'
            statuses[identity]=status;missing+=status=='missing';inconsistent+=status=='inconsistent'
        outer=[r for r in foreground.values() if r['same_phase_parent'] is None]
        spans=_disjoint([(r['ts'],r['ts']+r['dur']) for r in outer],'Overlapping outer foreground siblings')
        wall=sum(end-start for start,end in spans) if outer else None
        if foreground:assert wall==union_duration([(r['ts'],r['ts']+r['dur']) for r in foreground.values()])
        else:assert wall is None
        status='not-observed' if not outer else 'inconsistent' if any(statuses[r['slice']]=='inconsistent' for r in outer) else (
            'missing' if any(statuses[r['slice']]=='missing' for r in outer) else 'complete')
        cpu=None
        if status=='complete':
            cpu_spans=sorted((r['thread_ts'],r['thread_ts']+r['thread_cpu']) for r in outer)
            if any(cpu_spans[i-1][1]>cpu_spans[i][0] for i in range(1,len(cpu_spans))):status='overlapping-clock'
            else:
                cpu=sum(end-start for start,end in cpu_spans)
                assert 0<=cpu<=wall,'CPU exceeds the observed outer foreground wall'
        largest=max(self_rows,key=lambda r:r[1]) if self_rows else None
        per_main.append(dict(upid=upid,main_id=main_id,layer_self_ms=total/1e6,
            layer_count=len(self_rows),leaf_count=sum(not container for _,_,container in self_rows),
            leaf_self_ms=sum(own for _,own,container in self_rows if not container)/1e6,
            container_self_ms=sum(own for _,own,container in self_rows if container)/1e6,
            largest_self_layer=None if largest is None else dict(slice=largest[0],wall_ms=largest[1]/1e6,has_layer_children=largest[2]),
            outer_foreground_scopes=len(outer),foreground_wall_ms=None if wall is None else wall/1e6,
            foreground_wall_with_cpu_ms=None if cpu is None else wall/1e6,
            foreground_cpu_ms=None if cpu is None else cpu/1e6,
            foreground_non_cpu_ms=None if cpu is None else (wall-cpu)/1e6,cpu_status=status))
    metrics=('layer_self_ms','leaf_self_ms','container_self_ms','foreground_wall_ms','foreground_wall_with_cpu_ms','foreground_cpu_ms','foreground_non_cpu_ms')
    return dict(per_main=per_main,phase_cpu_missing=missing,phase_cpu_inconsistent=inconsistent,
        cpu_complete_frames=sum(r['cpu_status']=='complete' for r in per_main),
        cpu_unknown_frames=sum(r['cpu_status'] not in ('complete','not-observed') for r in per_main),
        distributions={key:distribution([r[key] for r in per_main if r[key] is not None]) if any(r[key] is not None for r in per_main) else None for key in metrics},
        limits=['Layer self wall excludes direct child layers; all self work conserves the original layer union.',
            'Only outermost same-phase scopes provide CPU; nested counters are not added. Invalid/missing outer counters make that frame CPU unknown without dropping wall.',
            'Wall minus CPU is non-running/descheduled/instrumentation time, not a measured GPU wait or shader duration.',
            'Trace overhead remains; no performance acceptance or inference of a specific text/image function.'])

def analyze_layers(rows,matches,foreground_costs=False):
    assert type(foreground_costs) is bool
    frames=unique(matches,lambda row:(row['upid'],row['main_id']));selected={};outside=0
    assert len(rows)<=300000,'Unbounded layer trace'
    for row in rows:
        key=(row['upid'],row['main_id'])
        if key not in frames:outside+=1;continue
        assert row['slice'] not in selected,'Repeated layer scope'
        assert row['kind'] in NAMES and row['category']=='disabled-by-default-blink.debug'
        assert row['main_slice']==frames[key]['main_slice'],'Wrong main-frame ancestor'
        assert all(type(row[k]) is int and row[k]>0 for k in ('slice','ts','upid','utid'))
        assert type(row['dur']) is int and row['dur']>=0,'Incomplete layer scope'
        if row['kind']=='Pen.PaintLayerPhase':assert type(row['phase']) is int and 0<=row['phase']<=12,'Invalid pinned PaintPhase'
        else:assert row['phase'] is None,'Unexpected layer phase argument'
        selected[row['slice']]=row
    assert any(row['kind']=='Pen.PaintLayerPhase' for row in selected.values()),'No actual PaintLayer phase scopes'
    groups={}
    for row in selected.values():
        parent=row['parent_layer']
        if parent is None:assert row['kind']=='Pen.PaintLayer','Phase/traversal without its actual layer ancestor'
        else:
            assert type(parent) is int and parent in selected and parent!=row['slice'],'Missing or cyclic layer ancestor'
            owner=selected[parent]
            assert owner['kind']=='Pen.PaintLayer' and all(row[k]==owner[k] for k in ('upid','utid','main_id','main_slice')),'Cross-thread/frame layer ancestor'
            assert owner['ts']<=row['ts'] and row['ts']+row['dur']<=owner['ts']+owner['dur'],'Layer child outside ancestor'
            seen={row['slice']};cursor=parent
            while cursor is not None:
                assert cursor not in seen and cursor in selected and len(seen)<256,'Cyclic or unbounded layer ancestry'
                seen.add(cursor);cursor=selected[cursor]['parent_layer']
        groups.setdefault((row['upid'],row['main_id']),[]).append(row)
    per_main=[]
    for key,values in groups.items():
        assert len({row['utid'] for row in values})==1,'Multiple paint threads inside one main frame'
        def duration(items):return union_duration([(r['ts'],r['ts']+r['dur']) for r in items])/1e6
        per_scope={name:duration([r for r in values if r['kind']==name]) for name in NAMES if any(r['kind']==name for r in values)}
        phases={phase:duration([r for r in values if r['kind']=='Pen.PaintLayerPhase' and r['phase']==phase])
            for phase in sorted({r['phase'] for r in values if r['kind']=='Pen.PaintLayerPhase'})}
        per_main.append(dict(upid=key[0],main_id=key[1],cohort=frames[key]['terminal'],scopes=len(values),
            scope_union_ms=per_scope,phase_union_ms=phases))
    result=dict(selected_main_frames=len(frames),observed_main_frames=len(groups),outside_selected_events=outside,
        scope_count=len(selected),per_main=per_main,
        scope_union_ms={name:distribution([r['scope_union_ms'][name] for r in per_main if name in r['scope_union_ms']]) for name in NAMES
            if any(name in r['scope_union_ms'] for r in per_main)},
        phase_union_ms={phase:distribution([r['phase_union_ms'][phase] for r in per_main if phase in r['phase_union_ms']])
            for phase in sorted({phase for r in per_main for phase in r['phase_union_ms']})},
        limits=['Exact main-frame/process/slice ancestry, not nearest-time correlation.',
            'Each phase is an inclusive per-main interval union; Children contains nested layers and cannot be added to other phase quantiles.',
            'Missing phases stay unobserved, not zero. PaintWithPhase includes fragment traversal/recording, not isolated GPU raster or text/image cost.',
            'Explicit tracing overhead; no performance, physical-scanout or whole-browser promotion.'])
    if foreground_costs:result['foreground_costs']=_foreground_costs(groups)
    return result

def run(receipt_path,archive,processor,foreground_costs=False):
    assert type(foreground_costs) is bool
    receipt=json.loads(receipt_path.read_text());assert digest(archive)==receipt['archive_sha256'],'Archive/actor mismatch'
    metadata=json.loads((archive.parent/'package-receipt.json').read_text())
    assert metadata['archive_sha256']==receipt['archive_sha256']
    patch=verify_paint_cache_trace_archive(archive,metadata,'0440-opt-in-paint-layer-stage-trace.patch')
    result=analyze(receipt_path,processor,layer_window=True)
    for output in result['rounds']:
        mode=next(row for row in receipt['modes'] if row['mode']==output['mode'])
        trial=next(row for row in mode['performance_checks'] if row['round']==output['round'])
        meta=trial['chromium_pipeline_trace'];assert meta.get('paint_cache_category') is True
        assert meta.get('paint_layer_window_ms')==2000 and 2000<=meta['end_requested_elapsed_ms']<=3000,'Unbound detailed trace window'
        assert meta.get('paint_layer_category')=='disabled-by-default-blink.debug','Layer category was not explicitly enabled'
        path=receipt_path.parent/meta['file']
        extra="""s.thread_ts,s.thread_dur AS thread_cpu,
          (SELECT a.id FROM ancestor_slice(s.id) a WHERE a.name='Pen.PaintLayerPhase'
           AND extract_arg(a.arg_set_id,'debug.phase')=extract_arg(s.arg_set_id,'debug.phase')
           ORDER BY a.depth DESC LIMIT 1) AS same_phase_parent,""" if foreground_costs else ''
        sql="SELECT "+extra+"""s.id AS slice,s.name AS kind,s.category,s.ts,s.dur,t.upid,t.utid,
          m.id AS main_slice,extract_arg(m.arg_set_id,'main_frame_pipeline.main_frame_id') AS main_id,
          (SELECT a.id FROM ancestor_slice(s.id) a WHERE a.name='Pen.PaintLayer' ORDER BY a.depth DESC LIMIT 1) AS parent_layer,
          extract_arg(s.arg_set_id,'debug.phase') AS phase
          FROM slice s JOIN ancestor_slice(s.id) m ON m.name='ProxyMain::BeginMainFrame'
          JOIN thread_track tt ON tt.id=s.track_id JOIN thread t ON t.utid=tt.utid
          JOIN process p ON p.upid=t.upid WHERE p.name='Renderer' AND s.name IN
          ('Pen.PaintLayer','Pen.PaintLayerCull','Pen.PaintLayerSubsequence','Pen.PaintLayerChildren','Pen.PaintLayerPhase') ORDER BY s.ts"""
        response=subprocess.run([str(processor),'query',str(path),sql],capture_output=True,text=True,timeout=30,check=True)
        rows=[]
        for record in csv.DictReader(io.StringIO(response.stdout)):
            row={key:record[key] for key in ('kind','category')}
            for key in ('slice','ts','dur','upid','utid','main_slice','parent_layer','phase'):
                row[key]=None if record[key] in ('','[NULL]') else int(record[key])
            row['main_id']=trace_id(record['main_id'])
            if foreground_costs:
                for key in ('thread_ts','thread_cpu','same_phase_parent'):
                    row[key]=None if record[key] in ('','[NULL]') else int(record[key])
            rows.append(row)
        output['paint_layers']=analyze_layers(rows,output['matches'],foreground_costs)
    result.update(kind='id_joined_paint_layer_trace',layer_patch_sha256=patch,layer_analysis_sha256=digest(Path(__file__)))
    return result

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--receipt',type=Path,required=True);parser.add_argument('--archive',type=Path,required=True)
    parser.add_argument('--processor',type=Path,default=Path('/srv/Pb-build/sdk/host/bin/trace_processor_shell-v55.3'))
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--foreground-costs',action='store_true',help='Explicit exclusive-layer and complete outer-phase CPU attribution; no device access')
    args=parser.parse_args()
    result=run(args.receipt,args.archive,args.processor,args.foreground_costs)
    with args.output.open('x') as stream:json.dump(result,stream,indent=2);stream.write('\n')
    print(json.dumps([dict(mode=row['mode'],round=row['round'],**{
        k:({a:b for a,b in v.items() if a!='per_main'} if k=='foreground_costs' else v)
        for k,v in row['paint_layers'].items() if k!='per_main'})
        for row in result['rounds']],indent=2))
