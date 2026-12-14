#!/usr/bin/env python3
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
"""Replay trusted input joins, then inspect their actual phase trees and GPU ancestry."""
import argparse
import csv
import io
import json
from pathlib import Path
import subprocess

from analyze_physical_scroll_trace import analyze,digest,optional_id
from analyze_pipeline_trace import diagnostic_mode
from native_scroll_stalls import attribute_scroll_stalls

GPU_COMMANDS = ('RasterDecoderImpl::DoEndRasterCHROMIUM::Flush',
                'SkiaOutputSurfaceImplOnGpu::FinishPaintRenderPass')


def gpu_command_query(gpu, begin, end):
    assert all(type(value) is int and value > 0 for value in (gpu, begin, end)) and begin < end
    names = ','.join("'" + name + "'" for name in GPU_COMMANDS)
    return f"""SELECT s.id,s.name AS command,s.ts,s.dur,t.upid AS gpu_upid,t.name AS thread
      FROM slice s JOIN thread_track tt ON tt.id=s.track_id JOIN thread t ON t.utid=tt.utid
      WHERE s.name IN ({names}) AND t.upid={gpu}
      AND s.dur>=50000000 AND s.ts>={begin} AND s.ts+s.dur<={end} ORDER BY s.ts,s.id"""


def analyze_stalls(receipt_path,processor,phase='initial'):
    sources={name:digest(Path(__file__).with_name(name)) for name in
        ('analyze_scroll_stalls.py','native_scroll_stalls.py','analyze_physical_scroll_trace.py',
         'analyze_pipeline_trace.py','native_input_pipeline.py','native_frame_trace.py')}
    inputs=analyze(receipt_path,processor,phase)
    receipt=json.loads(receipt_path.read_text())
    trial=diagnostic_mode(receipt,phase)['performance_checks'][0]
    meta=trial['chromium_pipeline_trace']
    assert meta['shader_timing_category'] is True and meta['shader_category_registered'] is True
    assert meta['shader_category_name']=='disabled-by-default-skia.shaders'
    assert meta['gpu_raster_category'] is True and meta['task_timing_category'] is True
    trace=receipt_path.parent/meta['file']
    assert digest(trace)==meta['sha256']
    queries=[]
    def query(sql):
        queries.append(sql)
        result=subprocess.run([str(processor),'query',str(trace),sql],capture_output=True,text=True,check=True,timeout=30)
        return list(csv.DictReader(io.StringIO(result.stdout)))
    matches=inputs['rounds'][0]['input']['matches']
    assert matches and all(type(m['event_slice']) is int and m['event_slice']>=0 for m in matches)
    ownership=query("""SELECT t.upid,extract_arg(s.arg_set_id,'chrome_graphics_pipeline.display_trace_id') AS display
      FROM slice s JOIN thread_track tt ON tt.id=s.track_id JOIN thread t ON t.utid=tt.utid
      WHERE s.name='Graphics.Pipeline' AND
      extract_arg(s.arg_set_id,'chrome_graphics_pipeline.step')='STEP_BUFFER_SWAP_POST_SUBMIT'""")
    owners={}
    for row in ownership:
        identity=optional_id(row['display'])
        if identity is None:continue
        assert identity not in owners,'Repeated GPU post-submit identity'
        owners[identity]=int(row['upid'])
    matches=[dict(m,gpu_upid=owners[m['display_id']]) for m in matches]
    gpu={m['gpu_upid'] for m in matches};assert len(gpu)==1 and next(iter(gpu))>0
    gpu=next(iter(gpu))
    rows=query("""SELECT s.id AS event,s.ts AS event_ts,s.dur AS event_dur,
      d.id AS phase,d.name,d.ts,d.dur FROM slice s JOIN descendant_slice(s.id) d
      WHERE s.id IN (%s) ORDER BY s.id,d.ts,d.id""" % ','.join(str(m['event_slice']) for m in matches))
    for row in rows:
        for key in ('event','event_ts','event_dur','phase','ts','dur'):row[key]=int(row[key])
    begin,end=(s['sampled_ns'] for s in (trial['commit_snapshots'][0],trial['commit_snapshots'][-1]))
    stalls=query(gpu_command_query(gpu, begin, end))
    for row in stalls:
        for key in ('id','ts','dur','gpu_upid'):row[key]=int(row[key])
    children=[]
    if stalls:
        children=query("""SELECT f.id AS root,s.id,s.name,s.category,s.ts,s.dur,s.track_id=f.track_id AS same_track
          FROM slice f JOIN descendant_slice(f.id) s WHERE f.id IN (%s)
          AND s.name IN ('shader_compile','driver_compile_shader','driver_link_program','cache_hit','cache_miss')
          ORDER BY s.ts,s.id""" % ','.join(str(s['id']) for s in stalls))
        roots={s['id']:s for s in stalls};seen=set()
        for row in children:
            for key in ('root','id','ts','dur','same_track'):row[key]=int(row[key])
            root=roots[row['root']]
            identity=(row['root'],row['id'])
            assert identity not in seen and row['same_track']==1
            seen.add(identity)
            assert row['dur']>=0 and root['ts']<=row['ts']<=row['ts']+row['dur']<=root['ts']+root['dur']
            assert 'disabled-by-default-skia.shaders' in row['category'].split(',')
    report=attribute_scroll_stalls(matches,rows,stalls)
    assert all(digest(Path(__file__).with_name(name))==value for name,value in sources.items())
    return dict(kind='exact_joined_scroll_gpu_command_stall_attribution_v2',receipt_sha256=digest(receipt_path),
        trace_sha256=digest(trace),processor_sha256=digest(processor),analysis_sources=sources,
        diagnostic_phase=phase,input_coverage=inputs['rounds'][0]['input']['coverage'],gpu_upid=gpu,
        long_command_minimum_ms=50,command_names=list(GPU_COMMANDS),stalls=stalls,
        shader_descendants=children,queries=queries,analysis=report,
        performance_accepted=False,physical_scanout_accepted=False,
        limits=['Wall-clock attribution only; optional thread CPU clocks are not read, clamped or declared valid.',
            'This does not replace a rejected full pipeline report or erase a failed performance gate.',
            'Only the named raster-flush/render-pass commands >=50ms fully inside the window are selected.',
            'Shorter, other-kind or boundary-crossing commands are not asserted absent.',
            'Nested command/shader scopes can overlap and must not be summed as independent costs.'])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--receipt',type=Path,required=True)
    parser.add_argument('--processor',type=Path,default=Path('/srv/Pb-build/sdk/host/bin/trace_processor_shell-v55.3'))
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--warm-shader-restart',action='store_true')
    args=parser.parse_args()
    report=analyze_stalls(args.receipt,args.processor,'warm-restart' if args.warm_shader_restart else 'initial')
    with args.output.open('x') as stream:json.dump(report,stream,indent=2);stream.write('\n')
    print(json.dumps(dict(events=report['analysis']['events'],stalls=report['stalls'],
        events_overlapping=report['analysis']['events_overlapping_owned_gpu_stall'],sha256=digest(args.output)),indent=2))
