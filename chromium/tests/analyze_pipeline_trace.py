#!/usr/bin/env python3
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Analyze explicit private pacing traces using the pinned host processor."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import subprocess

from native_frame_trace import analyze_trace
from native_pipeline_timing import analyze_pipeline,analyze_dispatch_tasks,analyze_fence_handoffs
from native_swap_backpressure import analyze_swap_backpressure

PROCESSOR_SHA='9370711cc6134daad77db63daf4953c75a49eab4b4a8956068f5a7ce72108adc'


def diagnostic_mode(receipt,phase='initial'):
    assert phase in ('initial','warm-restart'),'Unknown diagnostic phase'
    modes=[mode for mode in receipt['modes'] if mode['mode']=='native']
    assert len(modes)==1,'Missing or repeated initial native direction'
    if phase=='initial':return modes[0]
    from native_shader_cache_checks import validate_shader_restart
    record=receipt['shader_restart']
    assert record['requested'] is True and record['verified'] is True and record['stopped_before_restart'] is True
    validate_shader_restart(modes[0],record['warm'],record['home_exit'])
    return record['warm']


def diagnostic_trials(modes,expected_rounds):
    assert type(expected_rounds) is int and expected_rounds in (1,3),'Unsupported diagnostic round count'
    native=[mode for mode in modes if mode['mode']=='native']
    assert len(native)==1,'Missing or repeated native direction'
    trials=native[0]['performance_checks']
    assert len(trials)==expected_rounds and all(type(row['round']) is int for row in trials)
    assert [row['round'] for row in trials]==list(range(expected_rounds)),'Incomplete or reordered diagnostic rounds'
    return trials


def analyze(receipt_path,processor,require_handoffs=False,expected_rounds=3,phase='initial'):
    sources={name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
        for name in ('analyze_pipeline_trace.py','native_pipeline_timing.py','native_input_pipeline.py',
            'native_frame_trace.py','pipeline_trace.py','memory_trace.py','native_swap_backpressure.py')}
    if phase=='warm-restart':sources['native_shader_cache_checks.py']=hashlib.sha256(Path(__file__).with_name('native_shader_cache_checks.py').read_bytes()).hexdigest()
    assert hashlib.sha256(processor.read_bytes()).hexdigest()==PROCESSOR_SHA,'Unknown host trace processor'
    receipt=json.loads(receipt_path.read_text())
    assert receipt['restored'] and receipt['outcome']=='verified-four-direction-native-gpu'
    assert phase=='initial' or expected_rounds==1,'Warm shader restart requires its single diagnostic window'
    trials=diagnostic_trials([diagnostic_mode(receipt,phase)],expected_rounds)
    output=[]
    for trial in trials:
        assert trial['sampling']=='edges' and not trial['samples'],'Diagnostic trace is not active-memory/performance acceptance'
        meta=trial['chromium_pipeline_trace']
        assert meta['format']=='proto' and not meta['data_loss'] and meta.get('wayland_category') is True
        path=(receipt_path.parent/meta['file']).resolve(strict=True)
        assert path.is_relative_to(receipt_path.parent.resolve()) and not (receipt_path.parent/meta['file']).is_symlink()
        assert path.stat().st_size==meta['bytes'] and hashlib.sha256(path.read_bytes()).hexdigest()==meta['sha256']
        def query(sql):
            run=subprocess.run([str(processor),'query',str(path),sql],capture_output=True,text=True,check=True,timeout=30)
            return list(csv.DictReader(io.StringIO(run.stdout)))
        assert not query("SELECT name,value FROM stats WHERE value>0 AND severity!='info'"),'Trace processor reports lost/error data'
        clock=query("SELECT count(*) AS n,min(ts-clock_value) AS lo,max(ts-clock_value) AS hi FROM clock_snapshot WHERE clock_id=3 AND clock_name='MONOTONIC'")
        assert int(clock[0]['n'])>0 and int(clock[0]['lo'])==int(clock[0]['hi'])==0,'Native and trace clocks are not proven equivalent'
        rows=query("""SELECT s.ts,t.upid,t.utid,
          extract_arg(s.arg_set_id,'chrome_graphics_pipeline.step') AS step,
          extract_arg(s.arg_set_id,'chrome_graphics_pipeline.surface_frame_trace_id') AS surface,
          extract_arg(s.arg_set_id,'chrome_graphics_pipeline.display_trace_id') AS display,
          extract_arg(s.arg_set_id,'chrome_graphics_pipeline.backend_frame_id') AS backend,
          extract_arg(s.arg_set_id,'chrome_graphics_pipeline.aggregated_surface_frame_trace_ids[0]') AS a0,
          extract_arg(s.arg_set_id,'chrome_graphics_pipeline.aggregated_surface_frame_trace_ids[1]') AS a1,
          extract_arg(s.arg_set_id,'chrome_graphics_pipeline.aggregated_surface_frame_trace_ids[2]') AS a2,
          extract_arg(s.arg_set_id,'chrome_graphics_pipeline.aggregated_surface_frame_trace_ids[3]') AS a3
          FROM slice s LEFT JOIN thread_track tt ON tt.id=s.track_id LEFT JOIN thread t ON t.utid=tt.utid
          WHERE s.name='Graphics.Pipeline' ORDER BY s.ts""")
        def optional(value):return None if value in ('[NULL]','') else value
        graphics=[]
        for row in rows:
            graphics.append(dict(ts=int(row['ts']),step=row['step'],surface=optional(row['surface']),display=optional(row['display']),
                backend=int(row['backend']) if optional(row['backend']) is not None else None,
                upid=int(row['upid']) if optional(row['upid']) is not None else None,
                utid=int(row['utid']) if optional(row['utid']) is not None else None,
                aggregated=[row[key] for key in ('a0','a1','a2','a3') if optional(row[key]) is not None]))
        callbacks=query("""SELECT s.ts,s.name,t.upid,extract_arg(s.arg_set_id,'debug.cb_owner_frame_id') AS owner
          FROM slice s LEFT JOIN thread_track tt ON tt.id=s.track_id LEFT JOIN thread t ON t.utid=tt.utid
          WHERE s.name IN ('CreateFrameCallback','HandleFrameCallback','WaitForFrameCallback') ORDER BY s.ts""")
        for row in callbacks:
            for key in ('ts','upid','owner'):row[key]=int(row[key])
        tasks=query("""SELECT extract_arg(arg_set_id,'debug.swap_trace_id') AS swap_trace_id,
          extract_arg(arg_set_id,'debug.posted_ns') AS posted_ns,extract_arg(arg_set_id,'debug.ready_ns') AS ready_ns,
          extract_arg(arg_set_id,'debug.started_ns') AS started_ns,extract_arg(arg_set_id,'debug.swap_start_ns') AS swap_start_ns
          FROM slice WHERE name='Pen.VizGpuTaskTimings' ORDER BY ts""")
        for row in tasks:
            for key in ('posted_ns','ready_ns','started_ns','swap_start_ns'):row[key]=int(row[key])
        trace=trial['frame_trace'];snapshots=trial['commit_snapshots'];native=analyze_trace(trace,snapshots,True)
        selected=[row for row in trace['records'] if snapshots[0]['sampled_ns']<row['atomic_done_ns']<=snapshots[-1]['sampled_ns']]
        assert len(selected)==native['frames']
        joined=analyze_pipeline(graphics,selected,tasks,callbacks)
        assert joined['frames']+native['repeated_client_frames']==native['frames'],'Incomplete fresh-frame correlation'
        result=dict(round=trial['round'],trace=meta,native=native,pipeline=joined)
        throttles=query("""SELECT s.ts,t.upid,t.utid,
          extract_arg(s.arg_set_id,'debug.pending_swaps') AS pending,
          extract_arg(s.arg_set_id,'debug.max_pending_swaps') AS cap
          FROM slice s JOIN thread_track tt ON tt.id=s.track_id JOIN thread t ON t.utid=tt.utid
          WHERE s.name='Swap throttled' ORDER BY s.ts""")
        throttles=[{key:int(value) for key,value in row.items()} for row in throttles]
        result['swap_backpressure']=analyze_swap_backpressure(graphics,joined['matches'],throttles)
        handoffs=query("""SELECT s.name,s.ts,s.dur,s.thread_dur AS cpu,t.upid,
          extract_arg(s.arg_set_id,'debug.swap_trace_id') AS display,
          extract_arg(s.arg_set_id,'debug.frame_id') AS frame,
          extract_arg(s.arg_set_id,'debug.fences') AS fences
          FROM slice s JOIN thread_track tt ON tt.id=s.track_id JOIN thread t ON t.utid=tt.utid
          WHERE s.name IN ('Pen.WaylandFenceQueued','Pen.WaylandFenceWait','Pen.WaylandFenceReply',
            'Pen.WaylandCommitSend','Pen.WaylandCommitReceive','Pen.WaylandFenceDirect') ORDER BY s.ts""")
        if handoffs or require_handoffs:
            assert handoffs,'Requested frame-bound handoff events are missing'
            for row in handoffs:
                for key in ('ts','dur','upid','frame'):row[key]=int(row[key])
                if row['name']=='Pen.WaylandFenceWait':
                    row['fences']=int(row['fences'])
                    row['cpu']=None if row['cpu'] in ('[NULL]','') else int(row['cpu'])
            identities={row['display'] for row in joined['matches']}
            owners={row['upid'] for row in graphics if row['step']=='STEP_BACKEND_SEND_BUFFER_SWAP' and row['display'] in identities}
            assert len(owners)==1 and next(iter(owners)) is not None
            result['fence_handoffs']=analyze_fence_handoffs(handoffs,joined['matches'],next(iter(owners)))
        if meta.get('task_timing_category') is True:
            spans=query("""SELECT extract_arg(g.arg_set_id,'chrome_graphics_pipeline.display_trace_id') AS display,
              gt.upid AS gpu_upid,ht.upid AS host_upid,a.track_id AS track,
              g.ts AS post,g.ts+g.dur AS post_end,a.ts AS host_begin,r.ts AS record,a.ts+a.dur AS host_end
              FROM slice g JOIN slice r ON
                extract_arg(r.arg_set_id,'chrome_graphics_pipeline.display_trace_id')=
                extract_arg(g.arg_set_id,'chrome_graphics_pipeline.display_trace_id')
              JOIN ancestor_slice(r.id) a JOIN thread_track gtt ON gtt.id=g.track_id JOIN thread gt ON gt.utid=gtt.utid
              JOIN thread_track htt ON htt.id=a.track_id JOIN thread ht ON ht.utid=htt.utid
              WHERE extract_arg(g.arg_set_id,'chrome_graphics_pipeline.step')='STEP_BUFFER_SWAP_POST_SUBMIT'
                AND extract_arg(r.arg_set_id,'chrome_graphics_pipeline.step')='STEP_BACKEND_SEND_BUFFER_SWAP'
                AND a.name='WaylandBufferManagerHost::CommitOverlays' ORDER BY r.ts""")
            for row in spans:
                for key in row:
                    if key!='display':row[key]=int(row[key])
            selected_ids=[row['display'] for row in joined['matches']]
            chosen=[row for row in spans if row['display'] in selected_ids]
            assert chosen,'Missing selected handoff scopes'
            track_ids=','.join(map(str,sorted({row['track'] for row in chosen})))
            browser_tasks=query("SELECT track_id AS track,ts AS start,ts+dur AS end FROM slice "
                "WHERE category='toplevel' AND name IN ('ThreadControllerImpl::RunTask','EpollEvent') "
                f"AND track_id IN ({track_ids}) AND dur>=0 ORDER BY ts")
            browser_tasks=[{key:int(value) for key,value in row.items()} for row in browser_tasks]
            result['dispatch_tasks']=analyze_dispatch_tasks(spans,selected_ids,browser_tasks)
            gpu_ids=','.join(map(str,sorted({row['gpu_upid'] for row in chosen})))
            begin=min(row['post'] for row in chosen);end=max(row['host_end'] for row in chosen)
            workers=query("SELECT s.dur AS wall,s.thread_dur AS cpu FROM slice s "
                "JOIN thread_track tt ON tt.id=s.track_id JOIN thread t ON t.utid=tt.utid "
                "WHERE s.name='ThreadPool_RunTask' "
                "AND extract_arg(s.arg_set_id,'task.posted_from.file_name')='ui/ozone/platform/wayland/gpu/gbm_surfaceless_wayland.cc' "
                "AND extract_arg(s.arg_set_id,'task.posted_from.function_name')='Present' "
                f"AND t.upid IN ({gpu_ids}) AND s.ts>={begin} AND s.ts+s.dur<={end} AND s.dur>=0")
            from native_frame_trace import distribution
            worker_times=[{key:int(value) for key,value in row.items()} for row in workers]
            assert all(0<=row['cpu']<=row['wall'] for row in worker_times),'Invalid worker CPU timing'
            result['gpu_fence_workers']={'samples':len(workers),
                'wall':distribution([row['wall']/1e6 for row in worker_times]) if workers else None,
                'cpu':distribution([row['cpu']/1e6 for row in worker_times]) if workers else None,
                'limit':'Aggregate source-attributed tasks inside the selected window, not individually joined to frames.'}
        output.append(result)
    assert len(output)==expected_rounds and [row['round'] for row in output]==list(range(expected_rounds))
    assert all(hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()==digest
        for name,digest in sources.items()),'Analysis sources changed during recomputation'
    return dict(receipt=str(receipt_path),receipt_sha256=hashlib.sha256(receipt_path.read_bytes()).hexdigest(),
        processor_sha256=PROCESSOR_SHA,analysis_sources=sources,rounds=output,
        requested_diagnostic_rounds=expected_rounds,diagnostic_phase=phase,
        performance_accepted=False,physical_input_latency_accepted=False)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--receipt',type=Path,required=True)
    parser.add_argument('--processor',type=Path,default=Path('/srv/Pb-build/sdk/host/bin/trace_processor_shell-v55.3'))
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--require-fence-handoffs',action='store_true',help='Reject old/incomplete traces without frame-bound fence/send/receive events')
    parser.add_argument('--single-diagnostic-round',action='store_true',help='Explicit one-round stage diagnosis, never repeated performance acceptance')
    parser.add_argument('--warm-shader-restart',action='store_true',help='Select the verified same-Profile warm restart, not the initial window')
    args=parser.parse_args();result=analyze(args.receipt,args.processor,args.require_fence_handoffs,
        expected_rounds=1 if args.single_diagnostic_round else 3,phase='warm-restart' if args.warm_shader_restart else 'initial')
    with args.output.open('x') as stream:json.dump(result,stream,indent=2);stream.write('\n')
    print(json.dumps([dict(round=row['round'],frames=row['pipeline']['frames'],callback_gate=row['pipeline']['callback_gate']) for row in result['rounds']],indent=2))
