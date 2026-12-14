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
"""Join renderer scheduling by actual frame IDs; no nearest-time matching."""
import argparse
import csv
import hashlib
import io
import json
import math
import re
from pathlib import Path
import subprocess

from analyze_pipeline_trace import PROCESSOR_SHA
from native_frame_trace import distribution

IMPL='Scheduler::BeginImplFrame'
SEND='SendBeginMainFrame'
MAIN='ProxyMain::BeginMainFrame'
DRAW='MainFrame.Draw'
ABORT='MainFrameAborted'
PHASES=('LocalFrameView::RunPaintLifecyclePhase','LocalFrameView::RunStyleAndLayoutLifecyclePhases',
        'LocalFrameView::RunPrePaintLifecyclePhase','CullRectUpdate',
        'LocalFrameView::pushPaintArtifactToCompositor','PaintArtifactCompositor::Update',
        'Blink.Paint.UpdateTime','PaintController::commitNewDisplayItems','Paint')
PAINT_TREE='Blink.Paint.UpdateTime'
PAINT_CHILDREN=('CullRectUpdate','PaintController::commitNewDisplayItems','Paint')


def unique(rows,key):
    output={}
    for row in rows:
        value=key(row)
        assert value not in output,'Ambiguous duplicate frame identity'
        output[value]=row
    return output


def union_duration(spans):
    merged=[]
    for start,end in sorted(spans):
        if merged and start<=merged[-1][1]:merged[-1][1]=max(end,merged[-1][1])
        else:merged.append([start,end])
    return sum(end-start for start,end in merged)


def paint_tree_breakdown(children):
    trees=[(p['ts'],p['ts']+p['dur']) for p in children if p['kind']==PAINT_TREE]
    if not trees:return None
    # Intersect before unioning: other lifecycle stages can also update culls.
    accounted=[(max(start,p['ts']),min(end,p['ts']+p['dur']))
               for start,end in trees for p in children if p['kind'] in PAINT_CHILDREN
               and start<p['ts']+p['dur'] and p['ts']<end]
    total=union_duration(trees);known=union_duration(accounted)
    assert 0<=known<=total
    return dict(total_ms=total/1e6,accounted_ms=known/1e6,unattributed_ms=(total-known)/1e6)

def analyze_cache_rows(rows,matches):
    frames=unique(matches,lambda r:(r['upid'],r['main_id']))
    assert frames and len(rows)<=300000
    searches={};results={};controllers={};outside=0;seen=set()
    for row in rows:
        assert row['slice'] not in seen,'Repeated cache trace scope'
        seen.add(row['slice'])
        key=(row['upid'],row['main_id'])
        if key not in frames:
            outside+=1;continue
        assert row['main_slice']==frames[key]['main_slice'],'Wrong cache main-frame ancestor'
        assert row['category']=='disabled-by-default-pen.paint_cache'
        assert all(type(row[k]) is int and row[k]>0 for k in ('slice','ts','upid','utid'))
        name=row['kind']
        if name=='Pen.PaintCacheController':
            assert type(row['old_items']) is int and 0<=row['old_items']<=2**32-1
            assert type(row['persistent']) is bool
            controllers.setdefault(key,[]).append(row)
        elif name=='Pen.PaintCacheSearch':
            assert type(row['dur']) is int and row['dur']>=0,'Incomplete cache search'
            assert all(type(row[k]) is int and 0<=row[k]<=2**32-1 for k in ('start_index','list_size'))
            assert row['start_index']<=row['list_size']
            searches[row['slice']]=row
        else:
            assert name=='Pen.PaintCacheSearchResult','Unknown cache diagnostic'
            parent=row['parent_search']
            assert type(parent) is int and parent>0 and parent not in results,'Ambiguous cache result'
            assert type(row['found']) is bool
            assert all(type(row[k]) is int and 0<=row[k]<=2**32-1 for k in ('scan_end','next_index'))
            results[parent]=row
    assert controllers,'No source-bound cache controller evidence in selected main frames'
    assert results.keys()==searches.keys(),'Missing or orphaned cache result'
    samples={};cpu=[];missing=inconsistent=0;hits=visited=0;largest=0
    for identity,search in searches.items():
        result=results[identity];key=(search['upid'],search['main_id'])
        assert (result['upid'],result['main_id'],result['utid'])==(*key,search['utid'])
        assert search['ts']<=result['ts']<=search['ts']+search['dur'],'Cache result outside its search'
        start,end,size=search['start_index'],result['scan_end'],search['list_size']
        assert start<=end<=size,'Invalid cache scan range'
        assert start<=result['next_index']<=size,'Invalid cache cursor range'
        if result['found']:
            assert end>start and result['next_index']<end,'Impossible cache hit range'
        else:assert end==size,'Incomplete cache miss range'
        visits=end-start;visited+=visits;largest=max(largest,visits);hits+=result['found']
        samples.setdefault(key,[]).append((search['ts'],search['ts']+search['dur'],visits))
        value=search.get('cpu')
        if value is None:missing+=1
        elif type(value) is not int or not 0<=value<=search['dur']:inconsistent+=1
        else:cpu.append(value/1e6)
    per_main=[];cohorts={}
    for key,spans in samples.items():
        wall=union_duration([(s,e) for s,e,_ in spans])/1e6
        cohort='drawn' if frames[key]['terminal']==DRAW else 'aborted' if frames[key]['terminal']==ABORT else 'unknown'
        cohorts.setdefault(cohort,[]).append(wall)
        per_main.append(dict(upid=key[0],main_id=key[1],searches=len(spans),
            controller_observed=key in controllers,visits=sum(v for _,_,v in spans),search_union_ms=wall,cohort=cohort))
    return dict(selected_main_frames=len(frames),controller_observed_main_frames=len(controllers),
        search_observed_main_frames=len(samples),outside_selected_events=outside,
        controller_events=sum(map(len,controllers.values())),searches=len(searches),hits=hits,
        misses=len(searches)-hits,display_items_visited=visited,largest_scan=largest,
        search_wall=distribution([s['dur']/1e6 for s in searches.values()]) if searches else None,
        search_cpu=distribution(cpu) if cpu else None,cpu_missing=missing,cpu_inconsistent=inconsistent,
        cohort_search_union={k:distribution(v) for k,v in cohorts.items()},per_main=per_main,
        limits=['Exact slice ancestry/process/main-frame IDs bind scopes; no nearest-time or controller-pointer matching.',
            'Visited items come from the exclusive scan end and initial index; tombstone/cacheable composition is not guessed.',
            'Controller events prove the category is active; frames lacking a controller/search stay outside per-frame search distributions.',
            'Nested search intervals are unioned per main frame; wall/CPU and different phase quantiles are not additive.',
            'Missing/inconsistent CPU stays unknown; diagnostic cost is not an untraced speedup or a unique root cause.'])


def analyze_rows(rows,phases,start,end):
    assert type(start) is int and type(end) is int and 0<start<end
    assert rows
    assert len({r['slice'] for r in rows})==len(rows),'Repeated frame scope'
    for row in rows:
        assert row['kind'] in (IMPL,SEND,MAIN,DRAW,ABORT)
        assert all(type(row[k]) is int and row[k]>=0 for k in ('ts','upid','slice'))
        assert type(row['dur']) is int and row['dur']>=0,'Incomplete frame scope'
        if row['kind']==IMPL:
            assert all(type(row[k]) is int for k in ('source','seq','frame_ns','deadline_ns','interval_ns'))
            assert row['seq']>0 and 0<row['frame_ns']<=row['deadline_ns'] and row['interval_ns']>0
        else:
            assert type(row['main_id']) is int and row['main_id']!=0
            if row['kind'] in (SEND,MAIN):assert type(row['seq']) is int and row['seq']>0
            if row['kind']==SEND:assert type(row['source']) is int
            if row['kind']==DRAW:assert type(row.get('first_draw')) is bool,'Draw lacks explicit first-attempt evidence'
    # Process identity is part of every key, including OOPIF renderer frames.
    impl=unique((r for r in rows if r['kind']==IMPL),lambda r:(r['upid'],r['source'],r['seq']))
    # DrawInternal traces the active tree again for impl-side scrolling. Only
    # its explicit newly-committed marker identifies the first draw attempt.
    draw_keys={(r['upid'],r['main_id']) for r in rows if r['kind']==DRAW}
    redraws={key:0 for key in draw_keys}
    for row in rows:
        if row['kind']==DRAW and not row['first_draw']:redraws[(row['upid'],row['main_id'])]+=1
    tables={kind:unique((r for r in rows if r['kind']==kind and (kind!=DRAW or r['first_draw'])),lambda r:(r['upid'],r['main_id']))
            for kind in (SEND,MAIN,DRAW,ABORT)}
    assert not draw_keys&tables[ABORT].keys(),'Frame both drawn and aborted'
    for row in rows:
        if row['kind']!=DRAW:continue
        key=(row['upid'],row['main_id'])
        if key in tables[MAIN]:assert row['ts']>=tables[MAIN][key]['ts'],'Draw predates its main frame'
        if key in tables[DRAW]:assert row['ts']>=tables[DRAW][key]['ts'],'Redraw predates the explicit first attempt'
    mains=[r for r in rows if r['kind']==MAIN and start<=r['ts'] and r['ts']+r['dur']<=end]
    assert mains,'No complete main frame inside the observed active window'
    samples={key:[] for key in ('impl_to_send','send_to_main','main_wall','main_cpu','deadline_remaining_at_impl',
                               'deadline_remaining_at_main','main_to_first_draw')}
    phase_samples={name:[] for name in PHASES}
    groups={name:dict(frames=0,main_wall=[],main_cpu=[],lifecycle={kind:[] for kind in PHASES},
                     paint_tree={kind:[] for kind in ('total_ms','accounted_ms','unattributed_ms')})
            for name in ('drawn','aborted','no_terminal_in_trace')}
    phase_by_main={}
    seen=set()
    for phase in phases:
        assert phase['kind'] in PHASES and phase['slice'] not in seen,'Invalid/repeated lifecycle scope'
        seen.add(phase['slice']);key=(phase['upid'],phase['main_id'])
        assert key in tables[MAIN],'Lifecycle scope lacks an exact main-frame parent'
        parent=tables[MAIN][key]
        assert type(phase['ts']) is int and type(phase['dur']) is int and phase['dur']>=0
        assert parent['ts']<=phase['ts'] and phase['ts']+phase['dur']<=parent['ts']+parent['dur']
        phase_by_main.setdefault(key,[]).append(phase)
    counts=dict(frames=len(mains),drawn=0,aborted=0,no_terminal_in_trace=0,missing_cpu=0,inconsistent_cpu=0,
                expired_at_impl=0,expired_at_main=0,redraw_events_for_selected_main=0)
    matches=[]
    for main in mains:
        key=(main['upid'],main['main_id']);assert key in tables[SEND],'Missing exact main-frame send'
        counts['redraw_events_for_selected_main']+=redraws.get(key,0)
        send=tables[SEND][key]
        assert main['seq']==send['seq'],'Main/send sequence differs'
        frame=impl.get((send['upid'],send['source'],send['seq']))
        assert frame is not None,'Missing exact source/sequence on the same renderer'
        assert frame['ts']<=send['ts']<=main['ts'],'Reversed renderer handoff'
        values=dict(impl_to_send=send['ts']-frame['ts'],send_to_main=main['ts']-send['ts'],main_wall=main['dur'],
                    deadline_remaining_at_impl=frame['deadline_ns']-frame['ts'],
                    deadline_remaining_at_main=frame['deadline_ns']-main['ts'])
        for name,value in values.items():samples[name].append(value/1e6)
        counts['expired_at_impl']+=values['deadline_remaining_at_impl']<0
        counts['expired_at_main']+=values['deadline_remaining_at_main']<0
        cpu=main.get('cpu')
        if cpu is None:counts['missing_cpu']+=1
        elif type(cpu) is not int or not 0<=cpu<=main['dur']:counts['inconsistent_cpu']+=1
        else:samples['main_cpu'].append(cpu/1e6)
        terminal=next((kind for kind in (DRAW,ABORT) if key in tables[kind]),None)
        group=groups['drawn' if terminal==DRAW else 'aborted' if terminal==ABORT else 'no_terminal_in_trace']
        group['frames']+=1;group['main_wall'].append(main['dur']/1e6)
        if type(cpu) is int and 0<=cpu<=main['dur']:group['main_cpu'].append(cpu/1e6)
        if terminal:
            event=tables[terminal][key]
            assert event['ts']>=main['ts'],'Terminal frame event predates its main frame'
            counts['drawn' if terminal==DRAW else 'aborted']+=1
            if terminal==DRAW:samples['main_to_first_draw'].append((event['ts']-main['ts'])/1e6)
        else:counts['no_terminal_in_trace']+=1
        children=phase_by_main.get(key,[])
        for name in PHASES:
            spans=[(p['ts'],p['ts']+p['dur']) for p in children if p['kind']==name]
            if spans:
                value=union_duration(spans)/1e6
                phase_samples[name].append(value);group['lifecycle'][name].append(value)
        breakdown=paint_tree_breakdown(children)
        if breakdown:
            for name,value in breakdown.items():group['paint_tree'][name].append(value)
        matches.append(dict(upid=key[0],main_id=key[1],source=send['source'],seq=send['seq'],
                            impl_slice=frame['slice'],send_slice=send['slice'],main_slice=main['slice'],terminal=terminal))
    for group in groups.values():
        for key in ('main_wall','main_cpu'):group[key]=distribution(group[key]) if group[key] else None
        group['lifecycle']={key:distribution(value) if value else None for key,value in group['lifecycle'].items()}
        group['paint_tree']={key:distribution(value) if value else None for key,value in group['paint_tree'].items()}
    return dict(**counts,stages={k:distribution(v) if v else None for k,v in samples.items()},cohorts=groups,
        lifecycle={k:distribution(v) if v else None for k,v in phase_samples.items()},matches=matches,
        limits=['Lifecycle scopes are unioned within each exact main frame; phase quantiles are not additive.',
                'PaintTree residual is per-frame interval subtraction; native Paint reporter spans include layer traversal/cache work, not only raster recording. Missing scopes stay unknown.',
                'Drawn means an explicit first DrawInternal attempt, not proof of successful submission or presentation; impl-side redraws do not create new main frames.',
                'Terminal events can be absent or outside the active window; absence is not a fabricated draw/drop.',
                'Main wall/CPU measure renderer work, not shader time or physical presentation.'])


def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def trace_id(value,exact_string=False):
    pattern=r'(0|[1-9][0-9]*)' if exact_string else r'-?(0|[1-9][0-9]*)'
    assert type(value) is str and re.fullmatch(pattern,value),'Trace lacks exact 64-bit frame identity; rebuild with patch0400'
    number=int(value)
    # Perfetto's SQL view of a typed uint64 may be a signed int64.
    if number<0:
        assert not exact_string and number>=-(1<<63)
        number+=1<<64
    assert 0<=number<(1<<64),'Frame identity overflow'
    return number


def decode_events(events):
    rows=[]
    for value in events:
        row={k:int(value[k]) for k in ('slice','ts','dur','upid')};row['kind']=value['kind']
        row['cpu']=None if value['cpu'] in ('','[NULL]') else int(value['cpu'])
        if row['kind']==IMPL:
            row.update(source=trace_id(value['impl_source64'],True),seq=trace_id(value['impl_seq64'],True))
            for field in ('frame','deadline','interval'):
                number=float(value[field+'_us']);assert math.isfinite(number)
                row[field+'_ns']=round(number*1000)
        else:
            row['main_id']=trace_id(value['main_id'])
            if row['kind']==SEND:row.update(source=trace_id(value['send_source']),seq=trace_id(value['send_seq']))
            elif row['kind']==MAIN:row['seq']=trace_id(value['main_seq'])
            elif row['kind']==DRAW:
                source=value['first_draw_source'];seq=value['first_draw_seq']
                assert (source in ('','[NULL]'))==(seq in ('','[NULL]')),'Incomplete first-draw marker'
                row['first_draw']=source not in ('','[NULL]')
                if row['first_draw']:
                    row.update(draw_source=trace_id(source),draw_seq=trace_id(seq))
                    assert row['draw_seq']>0
        rows.append(row)
    return rows


def decode_lifecycle_phases(rows,recording):
    assert type(recording) is bool
    output=[]
    for row in rows:
        assert row['kind'] in PHASES
        if row['kind']=='Paint':
            assert recording and row['category']=='devtools.timeline', 'Paint reporter was not explicitly enabled or has the wrong category'
        output.append({key:row[key] if key=='kind' else trace_id(row[key]) if key=='main_id' else int(row[key])
            for key in ('slice','kind','ts','dur','upid','main_id')})
    return output


def clip_layer_window(rows,phases,trace_end):
    """Account for open scopes at an explicitly stopped short-trace boundary."""
    assert type(trace_end) is int and trace_end>0
    assert len({row['slice'] for row in rows})==len(rows),'Repeated frame scope'
    pending=[row for row in rows if row['dur']<0]
    assert all(row['dur']==-1 and row['kind'] in (MAIN,IMPL) for row in pending),'Invalid unfinished frame scope'
    end=trace_end
    for row in pending:
        assert all(type(row[k]) is int and row[k]>=0 for k in ('ts','upid','slice'))
        if row['kind']==MAIN:
            assert type(row['main_id']) is int and row['main_id']!=0 and type(row['seq']) is int and row['seq']>0
        else:
            assert all(type(row[k]) is int for k in ('source','seq','frame_ns','deadline_ns','interval_ns'))
            assert row['seq']>0 and 0<row['frame_ns']<=row['deadline_ns'] and row['interval_ns']>0
        assert 0<row['ts']<=trace_end and trace_end-row['ts']<=1_000_000_000,'Unfinished scope is not at the bounded trace tail'
        assert not any(other['kind']==row['kind'] and other['upid']==row['upid'] and other['ts']>row['ts'] for other in rows), \
            'Unfinished frame is not the last of its kind/process'
        end=min(end,row['ts'])
    dropped={(row['upid'],row['main_id']) for row in pending if row['kind']==MAIN}
    complete=[row for row in rows if row['dur']>=0]
    retained=[row for row in phases if (row['upid'],row['main_id']) not in dropped]
    assert all(row['dur']>=0 for row in retained),'Incomplete phase inside a retained main frame'
    return complete,retained,end,dict(trace_end_ns=trace_end,selected_end_ns=end,
        unfinished_frame_scopes=[{k:row.get(k) for k in ('slice','kind','upid','main_id','ts','dur')} for row in pending],
        phases_in_unfinished_main=len(phases)-len(retained),
        scope='Explicit continuous short trace only; unfinished tail is excluded, never counted as a completed frame.')


def analyze(receipt_path,processor,layer_window=False):
    assert type(layer_window) is bool
    assert digest(processor)==PROCESSOR_SHA,'Unknown host trace processor'
    receipt=json.loads(receipt_path.read_text())
    assert receipt['restored'] and receipt['outcome']=='verified-four-direction-native-gpu'
    results=[]
    for mode in receipt['modes']:
        for trial in mode.get('performance_checks',[]):
            assert trial['sampling']=='edges' and not trial['samples']
            meta=trial['chromium_pipeline_trace']
            assert meta['main_frame_category'] and not meta['data_loss'] and meta['format']=='proto'
            recording=meta.get('paint_recording_category',False)
            assert type(recording) is bool and (not recording or all(meta.get(key) is True for key in
                ('paint_category','input_scrolling_category','main_frame_category')))
            cache_recording=meta.get('paint_cache_category',False)
            assert type(cache_recording) is bool,'Malformed cache category opt-in'
            assert not cache_recording or recording,'Cache tracing requires native Paint recording'
            if layer_window:
                assert cache_recording and meta.get('paint_layer_category')=='disabled-by-default-blink.debug'
                assert meta.get('paint_layer_window_ms')==2000 and 2000<=meta['end_requested_elapsed_ms']<=3000
            path=(receipt_path.parent/meta['file']).resolve(strict=True)
            assert path.is_relative_to(receipt_path.parent.resolve()) and not (receipt_path.parent/meta['file']).is_symlink()
            assert path.stat().st_size==meta['bytes'] and digest(path)==meta['sha256']
            def query(sql):
                value=subprocess.run([str(processor),'query',str(path),sql],capture_output=True,text=True,timeout=30,check=True)
                return list(csv.DictReader(io.StringIO(value.stdout)))
            assert not query("SELECT name,value FROM stats WHERE value>0 AND severity!='info'")
            clock=query("SELECT count(*) AS n,min(ts-clock_value) AS lo,max(ts-clock_value) AS hi FROM clock_snapshot WHERE clock_id=3 AND clock_name='MONOTONIC'")
            assert int(clock[0]['n'])>0 and int(clock[0]['lo'])==int(clock[0]['hi'])==0
            events=query("""SELECT s.id AS slice,s.name AS kind,s.ts,s.dur,s.thread_dur AS cpu,t.upid,
              extract_arg(s.arg_set_id,'debug.args.source_id64') AS impl_source64,
              extract_arg(s.arg_set_id,'debug.args.sequence_number64') AS impl_seq64,
              extract_arg(s.arg_set_id,'debug.args.frame_time_us') AS frame_us,
              extract_arg(s.arg_set_id,'debug.args.deadline_us') AS deadline_us,
              extract_arg(s.arg_set_id,'debug.args.interval_us') AS interval_us,
              extract_arg(s.arg_set_id,'main_frame_pipeline.main_frame_id') AS main_id,
              extract_arg(s.arg_set_id,'main_frame_pipeline.begin_frame_id.source_id') AS send_source,
              extract_arg(s.arg_set_id,'main_frame_pipeline.begin_frame_id.sequence_number') AS send_seq,
              extract_arg(s.arg_set_id,'debug.begin_frame_id') AS main_seq,
              extract_arg(s.arg_set_id,'main_frame_pipeline.last_begin_frame_id_during_first_draw.source_id') AS first_draw_source,
              extract_arg(s.arg_set_id,'main_frame_pipeline.last_begin_frame_id_during_first_draw.sequence_number') AS first_draw_seq
              FROM slice s JOIN thread_track tt ON tt.id=s.track_id JOIN thread t ON t.utid=tt.utid
              JOIN process p ON p.upid=t.upid WHERE p.name='Renderer' AND s.name IN
              ('Scheduler::BeginImplFrame','SendBeginMainFrame','ProxyMain::BeginMainFrame','MainFrame.Draw','MainFrameAborted') ORDER BY s.ts""")
            rows=decode_events(events)
            phase_rows=query("""SELECT d.id AS slice,d.name AS kind,d.category,d.ts,d.dur,t.upid,
              extract_arg(m.arg_set_id,'main_frame_pipeline.main_frame_id') AS main_id
              FROM slice m JOIN descendant_slice(m.id) d JOIN thread_track tt ON tt.id=m.track_id
              JOIN thread t ON t.utid=tt.utid JOIN process p ON p.upid=t.upid
              WHERE m.name='ProxyMain::BeginMainFrame' AND p.name='Renderer' AND d.name IN
              ('LocalFrameView::RunPaintLifecyclePhase','LocalFrameView::RunStyleAndLayoutLifecyclePhases',
               'LocalFrameView::RunPrePaintLifecyclePhase','CullRectUpdate',
               'LocalFrameView::pushPaintArtifactToCompositor','PaintArtifactCompositor::Update',
               'Blink.Paint.UpdateTime','PaintController::commitNewDisplayItems','Paint')
               AND (d.name!='Paint' OR d.category='devtools.timeline')""")
            phases=decode_lifecycle_phases(phase_rows,recording)
            snapshots=trial['commit_snapshots']
            end=snapshots[-1]['sampled_ns'];boundary=None
            if layer_window:
                bounds=query('SELECT end_ts FROM trace_bounds')
                assert len(bounds)==1
                rows,phases,short_end,boundary=clip_layer_window(rows,phases,int(bounds[0]['end_ts']))
                end=min(end,short_end)
            result=analyze_rows(rows,phases,snapshots[0]['sampled_ns'],end)
            if boundary:result['bounded_layer_trace']=boundary
            if cache_recording:
                assert recording and meta.get('paint_category') is True and meta.get('input_scrolling_category') is True
                cache=query("""SELECT s.id AS slice,s.name AS kind,s.category,s.ts,s.dur,s.thread_dur AS cpu,t.upid,t.utid,
                  m.id AS main_slice,extract_arg(m.arg_set_id,'main_frame_pipeline.main_frame_id') AS main_id,
                  (SELECT a.id FROM ancestor_slice(s.id) a WHERE a.name='Pen.PaintCacheSearch'
                   ORDER BY a.depth DESC LIMIT 1) AS parent_search,
                  extract_arg(s.arg_set_id,'debug.start_index') AS start_index,
                  extract_arg(s.arg_set_id,'debug.list_size') AS list_size,
                  extract_arg(s.arg_set_id,'debug.scan_end') AS scan_end,
                  extract_arg(s.arg_set_id,'debug.found') AS found,
                  extract_arg(s.arg_set_id,'debug.next_index') AS next_index,
                  extract_arg(s.arg_set_id,'debug.persistent') AS persistent,
                  extract_arg(s.arg_set_id,'debug.old_items') AS old_items
                  FROM slice s JOIN ancestor_slice(s.id) m ON m.name='ProxyMain::BeginMainFrame'
                  JOIN thread_track tt ON tt.id=s.track_id JOIN thread t ON t.utid=tt.utid
                  JOIN process p ON p.upid=t.upid WHERE p.name='Renderer' AND s.name IN
                  ('Pen.PaintCacheController','Pen.PaintCacheSearch','Pen.PaintCacheSearchResult') ORDER BY s.ts""")
                parsed=[]
                for event in cache:
                    value={k:event[k] for k in ('kind','category')}
                    for k in ('slice','ts','dur','cpu','upid','utid','main_slice','parent_search',
                            'start_index','list_size','scan_end','next_index','old_items'):
                        value[k]=None if event[k] in ('','[NULL]') else int(event[k])
                    value['main_id']=trace_id(event['main_id'])
                    for k in ('found','persistent'):
                        assert event[k] in ('','[NULL]','0','1'),'Malformed cache boolean'
                        value[k]=None if event[k] in ('','[NULL]') else event[k]=='1'
                    parsed.append(value)
                result['paint_cache']=analyze_cache_rows(parsed,result['matches'])
            results.append(dict(mode=mode['mode'],round=trial['round'],trace_sha256=meta['sha256'],paint_recording_category=recording,**result))
    assert results
    return dict(kind='id_joined_renderer_main_frame_trace',receipt_sha256=digest(receipt_path),processor_sha256=PROCESSOR_SHA,
                analysis_sha256=digest(Path(__file__)),rounds=results,performance_accepted=False,
                limits=['Explicit diagnostic overhead; no active memory/CPU resource samples or physical scanout claim.'])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--receipt',type=Path,required=True)
    parser.add_argument('--processor',type=Path,default=Path('/srv/Pb-build/sdk/host/bin/trace_processor_shell-v55.3'))
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();result=analyze(args.receipt,args.processor)
    with args.output.open('x') as stream:json.dump(result,stream,indent=2);stream.write('\n')
    print(json.dumps([{k:v for k,v in row.items() if k not in ('matches','limits')} for row in result['rounds']],indent=2))
