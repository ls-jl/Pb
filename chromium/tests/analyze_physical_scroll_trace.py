# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Correlate a bounded trusted-scroll trial by explicit display IDs, not proximity."""
import argparse
import csv
import io
import json
from pathlib import Path
import subprocess

from analyze_main_frame_trace import digest,trace_id
from analyze_pipeline_trace import PROCESSOR_SHA,diagnostic_mode
from native_frame_trace import analyze_trace
from native_input_pipeline import join_input_presentations,POST,FINISH
from native_physical_scroll import summarize_scroll,physical_scroll_geometry


def optional_id(value):
    return None if value in ('','[NULL]') else str(trace_id(value))


def decode_graphics(rows):
    output=[]
    for row in rows:
        assert row['step'] in (POST,FINISH)
        item=dict(ts=int(row['ts']),step=row['step'],display=optional_id(row['display']))
        if row['backend'] not in ('','[NULL]'):item['backend']=trace_id(row['backend'])
        output.append(item)
    return output


def decode_inputs(rows,start,end):
    assert 0<start<end
    output=[]
    for row in rows:
        timestamp=int(row['ts'])
        if not start<=timestamp<=end:continue
        assert row['type'] not in ('','[NULL]'),'Input event lacks its recorded type'
        output.append(dict(id=int(row['id']),ts=timestamp,type=row['type'],display=optional_id(row['display'])))
    return output


def analyze(receipt_path,processor,phase='initial'):
    sources={name:digest(Path(__file__).with_name(name)) for name in (
        'analyze_physical_scroll_trace.py','analyze_main_frame_trace.py','analyze_pipeline_trace.py',
        'native_input_pipeline.py','native_frame_trace.py','native_physical_scroll.py')}
    if phase=='warm-restart':sources['native_shader_cache_checks.py']=digest(Path(__file__).with_name('native_shader_cache_checks.py'))
    assert digest(processor)==PROCESSOR_SHA,'Unknown host trace processor'
    receipt=json.loads(receipt_path.read_text())
    assert receipt['restored'] and receipt['test_app_absent'] and receipt['outcome']=='verified-four-direction-native-gpu'
    mode=diagnostic_mode(receipt,phase);rounds=[]
    setup=mode['physical_scroll_setup'];assert setup['value']=='0'
    for trial in mode['performance_checks']:
        assert trial['sampling']=='edges' and not trial['samples'] and trial['memory'] is None
        physical=trial['physical_scroll'];probe=physical['probe']
        size=(probe['width'],probe['height']);geometry=physical_scroll_geometry(size)
        assert json.loads(json.dumps(geometry))==physical['geometry']==setup['geometry']
        assert physical['result']==summarize_scroll(probe,physical['result']['gestures'],size)
        assert physical['fixed_train']['gestures']==physical['result']['gestures']==12
        assert trial['workload']['kind']=='dense-touch' and trial['workload']['durationMs']==10000
        assert trial['result']['workload']==trial['workload'] and trial['final_image_pixels']
        assert max(pixel['error'] for pixel in trial['final_image_pixels'])<=8
        meta=trial['chromium_pipeline_trace']
        assert meta['format']=='proto' and not meta['data_loss'] and meta['input_scrolling_category']
        trace=(receipt_path.parent/meta['file']).resolve(strict=True)
        assert trace.is_relative_to(receipt_path.parent.resolve()) and not (receipt_path.parent/meta['file']).is_symlink()
        assert trace.stat().st_size==meta['bytes'] and digest(trace)==meta['sha256']
        def query(sql):
            result=subprocess.run([str(processor),'query',str(trace),sql],capture_output=True,text=True,timeout=30,check=True)
            return list(csv.DictReader(io.StringIO(result.stdout)))
        assert not query("SELECT name,value FROM stats WHERE value>0 AND severity!='info'"),'Lost/error trace data'
        clock=query("SELECT count(*) AS n,min(ts-clock_value) AS lo,max(ts-clock_value) AS hi FROM clock_snapshot WHERE clock_id=3 AND clock_name='MONOTONIC'")
        assert int(clock[0]['n'])>0 and int(clock[0]['lo'])==int(clock[0]['hi'])==0,'Unproven input/native clock identity'
        graphics=decode_graphics(query("""SELECT s.ts,
          extract_arg(s.arg_set_id,'chrome_graphics_pipeline.step') AS step,
          extract_arg(s.arg_set_id,'chrome_graphics_pipeline.display_trace_id') AS display,
          extract_arg(s.arg_set_id,'chrome_graphics_pipeline.backend_frame_id') AS backend
          FROM slice s WHERE s.name='Graphics.Pipeline' AND
          extract_arg(s.arg_set_id,'chrome_graphics_pipeline.step') IN
          ('STEP_BACKEND_SEND_BUFFER_POST_SUBMIT','STEP_BACKEND_FINISH_BUFFER_SWAP') ORDER BY s.ts"""))
        snapshots=trial['commit_snapshots'];start=snapshots[0]['sampled_ns'];end=snapshots[-1]['sampled_ns']
        events=decode_inputs(query("""SELECT s.id,s.ts,
          extract_arg(s.arg_set_id,'event_latency.event_type') AS type,
          extract_arg(s.arg_set_id,'event_latency.display_trace_id') AS display
          FROM slice s WHERE s.name='EventLatency' ORDER BY s.ts"""),start,end)
        native=analyze_trace(trial['frame_trace'],snapshots,True)
        records=[row for row in trial['frame_trace']['records'] if start<row['atomic_done_ns']<=end]
        assert len(records)==native['frames']
        joined=join_input_presentations(graphics,records,events)
        rounds.append(dict(round=trial['round'],trace_sha256=meta['sha256'],native=native,input=joined,
            physical=physical['result'],presentation=trial['presentation'],workload=trial['workload']))
    assert len(rounds)==1 and rounds[0]['round']==0,'Expected the explicit single ten-second trace'
    assert all(digest(Path(__file__).with_name(name))==sha for name,sha in sources.items())
    return dict(kind='explicit_input_display_native_join',receipt_sha256=digest(receipt_path),
        processor_sha256=PROCESSOR_SHA,analysis_sources=sources,rounds=rounds,diagnostic_phase=phase,performance_accepted=False,
        physical_scanout_accepted=False,limits=['Instrumented single window, not untraced performance or cross-SKU equivalence.',
            'Generation is Chromium input timing; KMS completion is not hardware interrupt or optical presentation.'])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--receipt',type=Path,required=True)
    parser.add_argument('--processor',type=Path,default=Path('/srv/Pb-build/sdk/host/bin/trace_processor_shell-v55.3'))
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--warm-shader-restart',action='store_true',help='Analyze the explicitly verified warm restart window')
    args=parser.parse_args();result=analyze(args.receipt,args.processor,'warm-restart' if args.warm_shader_restart else 'initial')
    with args.output.open('x') as stream:json.dump(result,stream,indent=2);stream.write('\n')
    print(json.dumps([{key:value for key,value in row['input'].items() if key!='matches'} for row in result['rounds']],indent=2))
