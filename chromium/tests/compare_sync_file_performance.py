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
"""Same-engine, native-Y07-only sync-file screen; never full migration acceptance."""
import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
import statistics
import zipfile

from compare_native_performance import package_inputs
from compare_menu_performance import helper_toolchain
from compare_dense_performance import summarize_trial

FLAG='-DPEN_WAYLAND_SYNC_FILE_EXPERIMENT'

def validate_inputs(old,new,a,b,af,bf):
    ignored={'archive_sha256','runtime_manifest_sha256'}
    assert {k:v for k,v in old.items() if k not in ignored}=={k:v for k,v in new.items() if k not in ignored}
    assert a.keys()==b.keys() and a['wayland_sync_file'] is False and b['wayland_sync_file'] is True
    assert a['distribution_variant']=='gpu-private' and a['engine']=='pen_browser'
    assert a['release_accepted'] is False and a['sandbox_accepted'] is False
    ignored={'files','helper_toolchain','launcher_inputs','wayland_sync_file'}
    assert {k:v for k,v in a.items() if k not in ignored}=={k:v for k,v in b.items() if k not in ignored},'Changed engine/platform/policy'
    x,y=copy.deepcopy(a['launcher_inputs']),copy.deepcopy(b['launcher_inputs'])
    assert x.pop('wayland_sync_file') is False and y.pop('wayland_sync_file') is True
    assert x==y,'Changed launcher source/configuration'
    x,y=helper_toolchain(a),helper_toolchain(b)
    assert not any(FLAG in command for command in x['commands'])
    changed=[command for command in y['commands'] if FLAG in command]
    assert len(changed)==1 and changed[0].count(FLAG)==1
    assert any(value.endswith('/chromium/runtime/pen-supervisor.cc') for value in changed[0])
    changed[0].remove(FLAG)
    assert x==y,'More than the explicit supervisor compile flag changed'
    assert af.keys()==bf.keys() and {key for key in af if af[key]!=bf[key]}=={'browser-supervisor'}

def summarize(receipt,package):
    assert receipt['archive_sha256']==package['archive_sha256'] and package['gpu_mode']=='auto'
    assert receipt['device_profile']=='y07' and receipt['restored'] and receipt['test_app_absent']
    assert not receipt['owned_modules_remaining'] and receipt['kernel_taint']=='0'
    assert receipt['crash_counter_before']==receipt['crash_counter_after']
    assert receipt['loopback_fixture_stopped'] and receipt['device_fixture']['deadline_seconds']==600
    assert receipt['outcome']=='verified-four-direction-native-gpu'
    assert [mode['mode'] for mode in receipt['modes']]==['native','rotate90','rotate180','rotate270']
    assert [mode['mode'] for mode in receipt['modes'] if mode.get('performance_checks')]==['native']
    exit_status=receipt['performance_home_exit']
    assert (exit_status['reason'],exit_status['code'],exit_status['shutdown'])==('host_stop',143,'orderly')
    mode=receipt['modes'][0]
    assert (*mode['panel'],mode['toolbar_height'],mode['output_rotation'])==(568,1210,80,180)
    trials=mode['performance_checks'];assert [trial['round'] for trial in trials]==[0,1,2]
    cohorts=[{(pid,p['birth'],p['role']) for pid,p in trial['samples'][0]['processes'].items()
        if p['role'] in ('browser','renderer','gpu','weston')} for trial in trials]
    assert cohorts[0] and all(cohort==cohorts[0] for cohort in cohorts)
    rows=[summarize_trial(trial,mode,True) for trial in trials]
    aggregate={key:(max if key=='peak_pss_swap_mib' else statistics.median)(row[key] for row in rows)
        for key in rows[0]}
    return dict(rounds=rows,aggregate=aggregate)

def compare_values(old,new):
    assert old.keys()==new.keys()=={'page_fps','page_p95_ms','kms_fps','kms_p95_ms',
        'stable_pss_swap_mib','peak_pss_swap_mib','cpu_one_core_percent'}
    assert all(isinstance(value,(int,float)) and math.isfinite(value) and value>0 for value in (*old.values(),*new.values()))
    changes={key:100*(new[key]/old[key]-1) for key in old if key!='cpu_one_core_percent'}
    gates={key:(value>=-5 if key.endswith('_fps') else value<=5) for key,value in changes.items()}
    gates['page_27fps_floor']=new['page_fps']>=27
    gates['kms_27fps_floor']=new['kms_fps']>=27
    return dict(change_percent=changes,gates=gates,native_warm_screen_passed=all(gates.values()),
        absolute_frame_p95_passed=new['kms_p95_ms']<=50,migration_accepted=False,
        startup_accepted=False,physical_scanout_accepted=False)

def compare(old_archive,new_archive,old_receipt,new_receipt):
    old,a,af=package_inputs(old_archive);new,b,bf=package_inputs(new_archive)
    validate_inputs(old,new,a,b,af,bf)
    for archive,files in ((old_archive,af),(new_archive,bf)):
        with zipfile.ZipFile(archive) as package,package.open('assets/browser-runtime/browser-supervisor') as stream:
            assert hashlib.file_digest(stream,'sha256').hexdigest()==files['browser-supervisor']
    for key in ('device','miniapp_pid','miniapp_birth','performance_inputs','performance_probe_inputs'):
        assert old_receipt[key]==new_receipt[key],'Different device/host/fixture/probe: '+key
    for key in ('binary_sha256','source_sha256','files','loopback_only','deadline_seconds'):
        assert old_receipt['device_fixture'][key]==new_receipt['device_fixture'][key]
    x,y=summarize(old_receipt,old),summarize(new_receipt,new)
    result=compare_values(x['aggregate'],y['aggregate'])
    result.update(baseline=x,candidate=y,archives={'baseline':old['archive_sha256'],'candidate':new['archive_sha256']},
        scope='Y07 native dense warm windows only',limits=[
            'Three untraced twenty-second programmatic-scroll windows; no hardware input or cold-start claim.',
            'Sampled PSS+SwapPss is simultaneous; kernel/driver allocations and unsampled peaks are not established.',
            'Native-only nonregression is not all-layout, media, leak or full migration acceptance.'])
    return result

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('baseline-archive','candidate-archive','baseline-receipt','candidate-receipt','output'):
        parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args()
    names=('compare_sync_file_performance.py','compare_dense_performance.py','compare_native_performance.py',
        'compare_menu_performance.py','native_performance_checks.py','comparison_metrics.py','collect_gpu_scope.py')
    sources={name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest() for name in names}
    raw={key:path.read_bytes() for key,path in (('baseline',args.baseline_receipt),('candidate',args.candidate_receipt))}
    result=compare(args.baseline_archive,args.candidate_archive,json.loads(raw['baseline']),json.loads(raw['candidate']))
    result['receipt_sha256']={key:hashlib.sha256(value).hexdigest() for key,value in raw.items()}
    assert all(hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()==value for name,value in sources.items()),'Analysis sources changed during comparison'
    result['analysis_sources']=sources
    with args.output.open('x') as stream:json.dump(result,stream,indent=2);stream.write('\n')
    print(json.dumps(result,indent=2))
