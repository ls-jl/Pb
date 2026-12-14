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
"""Compare sealed native GPU revisions, recomputing metrics from raw observations."""
import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
import statistics
import zipfile

from collect_gpu_scope import validate
from native_performance_checks import memory_results,summarize_commits


def digest(stream):
    return hashlib.file_digest(stream,'sha256').hexdigest()


def package_inputs(archive):
    receipt=json.loads(archive.with_name('package-receipt.json').read_text())
    with archive.open('rb') as stream:assert digest(stream)==receipt['archive_sha256']
    with zipfile.ZipFile(archive) as sealed:
        raw=sealed.read('assets/browser-runtime/runtime-manifest.json')
        assert hashlib.sha256(raw).hexdigest()==receipt['runtime_manifest_sha256']
        runtime=json.loads(raw)
        files={row['path']:row['sha256'] for row in runtime['files']}
        with sealed.open('assets/browser-runtime/pen_browser') as stream:assert digest(stream)==files['pen_browser']
    return receipt,runtime,files


def normalized_helper_toolchain(runtime):
    toolchain=copy.deepcopy(runtime['helper_toolchain'])
    first=toolchain['commands'][0]
    output=Path(first[first.index('-o')+1])
    assert output.parts[-4:]==('gpu','mali','lib','libpen-mali-gbm-compat.so')
    stage=output.parents[3]
    assert stage.name.startswith('pen-m150-'+runtime['unstripped_content_sha256'][:12]+'-') and stage.name.endswith('.staging')
    # Only this revision's generated staging root differs; flags, SDK and source paths do not.
    prefix=str(stage)+'/'
    def normalize(argument):
        for option in ('','-L'):
            if argument.startswith(option+prefix):return option+'<RUNTIME-STAGING>/'+argument[len(option+prefix):]
        return argument
    toolchain['commands']=[[normalize(argument) for argument in command] for command in toolchain['commands']]
    return toolchain


def summarize_trial(trial):
    assert trial['sampling']=='full' and trial['manual_start']
    assert not any(key in trial for key in ('frame_trace','chromium_pipeline_trace','frame_trace_summary'))
    assert trial['workload']=={'kind':'webgl-mixed','durationMs':60000,'drawCalls':64,'textureBytes':16384,'canvas2d':True}
    result=trial['result']
    assert result['workload']==trial['workload'] and 60000<=result['elapsedMs']<61000 and result['dpr']==1
    assert len(trial['samples'])>=20 and trial['samples'][-1]['at']-trial['samples'][0]['at']>=54
    assert trial['renderer']['compositing']=='enabled' and 'Mali' in trial['renderer']['gl_renderer']
    assert trial['renderer']['features']['rasterization']=='enabled_force'
    validate(trial['mali_scope']['processes'],'scoped')
    assert trial['webgl_pixels']['error']==0 and trial['webgl_scanout']['error']==0
    measured=copy.deepcopy(trial)
    memory_results(measured,trial['commit_snapshots'][0]['clock_ticks'])
    presentation=summarize_commits(trial['commit_snapshots'])
    memory=measured['memory']
    assert memory['min_available_mib']>=80 and memory['peak_pss_plus_swap_pss_mib']<=640
    return {'page_fps':result['updateFps'],'page_p95_ms':result['intervalP95'],
        'kms_fps':presentation['kms_commit_fps'],'kms_p95_ms':presentation['interval_p95_ms'],
        'stable_pss_swap_mib':statistics.median((s['pss_kb']+s['swap_pss_kb'])/1024 for s in trial['samples']),
        'peak_pss_swap_mib':memory['peak_pss_plus_swap_pss_mib'],
        'cpu_one_core_percent':memory['cpu_one_core_percent']}


def summarize_receipt(receipt,package):
    assert receipt['archive_sha256']==package['archive_sha256']
    assert receipt['restored'] and not receipt['owned_modules_remaining']
    assert receipt['outcome']=='verified-four-direction-native-gpu'
    assert [mode['mode'] for mode in receipt['modes']]==['native','rotate90','rotate180','rotate270']
    values={}
    for mode in receipt['modes']:
        if mode['mode'] not in ('native','rotate90'):continue
        runs=mode['performance_checks']
        assert [run['round'] for run in runs]==[0,1,2]
        cohorts=[{(pid,p['birth'],p['role']) for pid,p in run['samples'][0]['processes'].items()
            if p['role'] in ('browser','renderer','gpu','weston')} for run in runs]
        assert all(cohort==cohorts[0] for cohort in cohorts),'Core process changed between warm rounds'
        expected=(960,222) if mode['mode']=='native' else (266,880)
        assert all((run['result']['width'],run['result']['height'])==expected for run in runs)
        summaries=[summarize_trial(run) for run in runs]
        values[mode['mode']]={key:(max if key=='peak_pss_swap_mib' else statistics.median)(row[key] for row in summaries)
            for key in summaries[0]}
    return values


def compare_metrics(baseline,candidate):
    assert baseline.keys()==candidate.keys()=={'native','rotate90'}
    output={}
    for mode,old in baseline.items():
        new=candidate[mode]
        changes={key:100*(new[key]/old[key]-1) for key in old if key!='cpu_one_core_percent'}
        assert all(math.isfinite(value) and old[key]>0 and new[key]>0 for key,value in changes.items())
        gates={key:changes[key]>=-5 if key.endswith('_fps') else changes[key]<=5 for key in changes}
        gates['local_30fps_floor']=new['page_fps']>=27
        gates['local_kms_30fps_floor']=new['kms_fps']>=27
        output[mode]={'baseline':old,'candidate':new,'change_percent':changes,'gates':gates,'passed':all(gates.values())}
    return {'layouts':output,'passed':all(row['passed'] for row in output.values()),
        'limits':['Three same-installation warm windows per layout; no cold-start or real-game claim.',
            'KMS completion is not physical scanout/input-latency proof; memory excludes unaccounted kernel/driver bytes.']}


def compare(baseline_archive,candidate_archive,baseline_receipt,candidate_receipt):
    old,old_runtime,old_files=package_inputs(baseline_archive)
    new,new_runtime,new_files=package_inputs(candidate_archive)
    excluded={'archive_sha256','runtime_manifest_sha256'}
    assert {k:v for k,v in old.items() if k not in excluded}=={k:v for k,v in new.items() if k not in excluded},'Package settings/source inputs differ'
    for key in ('revision','args_sha256'):
        assert old_runtime['source'][key]==new_runtime['source'][key],'Engine baseline/build arguments differ'
    assert normalized_helper_toolchain(old_runtime)==normalized_helper_toolchain(new_runtime),'Helper compiler/flags differ'
    for key in ('engine_toolchain','helper_inputs','launcher_inputs','memory_policy','media_inputs',
            'direct_mpp_inputs','runtime_features','gpu_library_scope','session_policy','shared_memory_backend','mpp_backend',
            'mpp_cpu_output','mpp_cpu_cacheable','distribution_variant','audio_mixer_policy'):
        assert old_runtime[key]==new_runtime[key],'Runtime configuration differs: '+key
    excluded_files={'pen_browser','elf-verification.json','runtime-manifest.json'}
    assert {k:v for k,v in old_files.items() if k not in excluded_files}=={k:v for k,v in new_files.items() if k not in excluded_files}
    assert old_files['pen_browser']!=new_files['pen_browser'],'Revision comparison requires different engines'
    assert baseline_receipt['performance_inputs']==candidate_receipt['performance_inputs'],'Served fixtures differ'
    assert set(baseline_receipt['performance_inputs'])=={
        'rotation-seat.html','rotation-webgl.js','compare-scroll.html','native-webgl-performance.html'}
    result=compare_metrics(summarize_receipt(baseline_receipt,old),summarize_receipt(candidate_receipt,new))
    result['archives']={'baseline':old['archive_sha256'],'candidate':new['archive_sha256']}
    result['engine_elfs']={'baseline':old_files['pen_browser'],'candidate':new_files['pen_browser']}
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('baseline-archive','candidate-archive','baseline-receipt','candidate-receipt','output'):
        parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args()
    result=compare(args.baseline_archive,args.candidate_archive,json.loads(args.baseline_receipt.read_text()),json.loads(args.candidate_receipt.read_text()))
    with args.output.open('x') as stream:json.dump(result,stream,indent=2);stream.write('\n')
    print(json.dumps(result,indent=2))
