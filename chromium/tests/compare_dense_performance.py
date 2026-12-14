# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Same-SKU sealed dense-page regression for the isolated menu-pages change."""
import argparse
import copy
import json
from pathlib import Path
import statistics

from compare_native_performance import package_inputs, compare_metrics
from compare_menu_performance import validate_inputs
from native_performance_checks import memory_results, summarize_commits
from miniapp_rotation_trial import scanout_point


def summarize_trial(trial,mode,accelerated):
    assert trial['sampling']=='full' and trial['manual_start']
    assert not any(key in trial for key in ('frame_trace','frame_trace_summary','chromium_pipeline_trace'))
    workload=trial['workload'];result=trial['result']
    assert workload['kind']=='dense' and workload['durationMs']==20000
    assert (workload['cards'],workload['uniqueImages'],workload['decodedImages'])==(480,96,480)
    assert result['workload']==workload and 20000<=result['elapsedMs']<21000 and result['dpr']==1
    width,height=mode['panel'];toolbar=mode['toolbar_height']
    assert (result['width'],result['height'])==(width,height-toolbar)
    assert abs(result['updateFps']-result['updates']*1000/result['elapsedMs'])<1e-6
    assert trial['samples'][-1]['at']-trial['samples'][0]['at']>=16
    assert trial['headroom_kb'] and min(trial['headroom_kb'])>=80*1024
    assert trial['renderer']['compositing']==('enabled' if accelerated else 'disabled_software')
    if accelerated:
        from collect_gpu_scope import validate
        assert 'Mali' in trial['renderer']['gl_renderer']
        validate(trial['mali_scope']['processes'],'scoped')
    samples=result['photoSamples'];pixels=trial['final_image_pixels']
    assert samples and len(samples)==len(pixels)
    for sample,pixel in zip(samples,pixels):
        assert tuple(pixel['point'])==scanout_point(round(sample['x']),round(sample['y']+toolbar),width,height,mode['output_rotation'])
        assert pixel['expected']==sample['rgb'] and len(pixel['actual'])==len(pixel['expected'])==3
        error=max(abs(a-b) for a,b in zip(pixel['actual'],pixel['expected']))
        assert pixel['error']==error and error<=8,'Stopped dense frame has unpainted/mismatched image cells'
    measured=copy.deepcopy(trial)
    memory_results(measured,trial['commit_snapshots'][0]['clock_ticks'])
    presentation=summarize_commits(trial['commit_snapshots'])
    assert presentation['covered_seconds']>=16
    memory=measured['memory'];assert memory['min_available_mib']>=80
    series=trial['samples']+[edge['sample'] for edge in trial['edge_samples']]
    peak=max((row['pss_kb']+row['swap_pss_kb'])/1024 for row in series)
    assert peak<=640
    return dict(page_fps=result['updateFps'],page_p95_ms=result['intervalP95'],
        kms_fps=presentation['kms_commit_fps'],kms_p95_ms=presentation['interval_p95_ms'],
        stable_pss_swap_mib=statistics.median((row['pss_kb']+row['swap_pss_kb'])/1024 for row in trial['samples']),
        peak_pss_swap_mib=peak,cpu_one_core_percent=memory['cpu_one_core_percent'])


def summarize_receipt(receipt,package):
    assert receipt['archive_sha256']==package['archive_sha256'] and receipt['device_profile']=='y07'
    assert receipt['restored'] and receipt['test_app_absent'] and not receipt['owned_modules_remaining']
    assert receipt['kernel_taint']=='0' and receipt['crash_counter_before']==receipt['crash_counter_after']
    assert receipt['loopback_fixture_stopped'] and receipt['device_fixture']['deadline_seconds']==600
    accelerated=package['gpu_mode']=='auto'
    assert receipt['outcome']=='verified-four-direction-native-'+('gpu' if accelerated else 'cpu')
    assert [row['mode'] for row in receipt['modes']]==['native','rotate90','rotate180','rotate270']
    home=receipt['performance_home_exit']
    assert home['reason']=='host_stop' and home['code']==143 and home['shutdown']=='orderly'
    output={}
    for mode in receipt['modes'][:2]:
        expected=(568,1210,80,180) if mode['mode']=='native' else (1210,568,44,270)
        assert (*mode['panel'],mode['toolbar_height'],mode['output_rotation'])==expected
        trials=mode['performance_checks'];assert [trial['round'] for trial in trials]==[0,1,2]
        cohorts=[{(pid,value['birth'],value['role']) for pid,value in trial['samples'][0]['processes'].items()
            if value['role'] in ('browser','renderer','weston','gpu')} for trial in trials]
        assert cohorts[0] and all(value==cohorts[0] for value in cohorts),'Warm-round core process changed'
        rows=[summarize_trial(trial,mode,accelerated) for trial in trials]
        output[mode['mode']]={key:(max if key=='peak_pss_swap_mib' else statistics.median)(row[key] for row in rows)
                             for key in rows[0]}
    return output


def compare(old_archive,new_archive,old_receipt,new_receipt):
    old,old_runtime,old_files=package_inputs(old_archive)
    new,new_runtime,new_files=package_inputs(new_archive)
    validate_inputs(old,new,old_runtime,new_runtime,old_files,new_files,source_change='menu-pages')
    for key in ('device','miniapp_pid','miniapp_birth','performance_inputs','performance_probe_inputs'):
        assert old_receipt[key]==new_receipt[key],'Unmatched device/host/probe: '+key
    for key in ('binary_sha256','source_sha256','files','loopback_only','deadline_seconds'):
        assert old_receipt['device_fixture'][key]==new_receipt['device_fixture'][key],'Different loopback fixture: '+key
    result=compare_metrics(summarize_receipt(old_receipt,old),summarize_receipt(new_receipt,new))
    result.update(archives=dict(baseline=old['archive_sha256'],candidate=new['archive_sha256']),
        source_change='menu-pages',scope='Y07 dense native/landscape warm-page regression, not full migration acceptance')
    result['limits']+=['Three 20-second dense programmatic-scroll windows per layout; not hardware touch latency.',
        'Sampled active/edge peak is not cold-load peak or a continuous allocator/kernel measurement.',
        'The frozen complete-UI control does not substitute for the original Content Shell migration baseline.']
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('baseline-archive','candidate-archive','baseline-receipt','candidate-receipt','output'):
        parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args()
    result=compare(args.baseline_archive,args.candidate_archive,json.loads(args.baseline_receipt.read_text()),json.loads(args.candidate_receipt.read_text()))
    with args.output.open('x') as stream:json.dump(result,stream,indent=2);stream.write('\n')
    print(json.dumps(result,indent=2))
