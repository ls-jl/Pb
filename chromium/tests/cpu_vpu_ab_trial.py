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
"""Three alternating fresh-app CPU/VPU trials; never a default-mode promotion."""
import argparse
import hashlib
import json
from pathlib import Path
import statistics
import subprocess
import sys
from native_media_cpu import summarize_video_intervals
from miniapp_rotation_trial import verify_launch_archive

parser=argparse.ArgumentParser()
parser.add_argument('--serial',required=True)
parser.add_argument('--off-runtime',required=True,type=Path)
parser.add_argument('--on-runtime',required=True,type=Path)
parser.add_argument('--off-archive',required=True,type=Path)
parser.add_argument('--on-archive',required=True,type=Path)
parser.add_argument('--fixture-directory',required=True,type=Path)
parser.add_argument('--output',required=True,type=Path)
args=parser.parse_args()
assert not args.output.exists()
manifests={};packages={};files={}
for mode in ('off','on'):
    runtime=getattr(args,mode+'_runtime').resolve(strict=True)
    archive=getattr(args,mode+'_archive').resolve(strict=True)
    packages[mode]=json.loads((archive.parent/'package-receipt.json').read_text())
    verify_launch_archive(archive,packages[mode])
    subprocess.run([sys.executable,str(Path(__file__).parents[1]/'verify_runtime.py'),str(runtime)],check=True,stdin=subprocess.DEVNULL)
    manifests[mode]=json.loads((runtime/'runtime-manifest.json').read_text())
    assert manifests[mode]['mpp_cpu_cacheable']==(mode=='on')
    assert packages[mode]['appid']=='8001237796221269' and packages[mode]['mpp_cpu_cacheable']==(mode=='on')
    assert packages[mode]['gpu_mode']=='off' and packages[mode]['mpp_cpu_output']
    with archive.open('rb') as stream:assert hashlib.file_digest(stream,'sha256').hexdigest()==packages[mode]['archive_sha256']
    assert packages[mode]['test_url']=='http://192.168.100.110:49153/media-seat.html?mode=local&color=1'
    files[mode]={entry['path']:entry['sha256'] for entry in manifests[mode]['files']}
differences={name for name in files['off'].keys()|files['on'].keys() if files['off'].get(name)!=files['on'].get(name)}
assert differences=={'mpp-cpu-cacheable'},'A/B payloads differ beyond the requested allocator policy'
assert packages['off']['source_inputs']==packages['on']['source_inputs']
args.output.mkdir(parents=True,mode=0o700)
report={'kind':'cpu-vpu-alternating-three-pair-trial','payload_differences':sorted(differences),'runs':[],'verified':False}
def save(): (args.output/'summary.json').write_text(json.dumps(report,indent=2)+'\n')
save()
for index in range(1,4):
    for mode in ('off','on'):
        name=str(index)+'-'+mode;directory=args.output/name
        command=[sys.executable,str(Path(__file__).with_name('miniapp_session_trial.py')),
            '--serial',args.serial,'--archive',str(getattr(args,mode+'_archive')),'--output',str(directory),
            '--touch-actions','--cpu-vpu-actions','--cpu-vpu-timing','--cpu-vpu-ram-shm','--cpu-vpu-cacheable',mode,
            '--media-actions','local','--mpp-actions','--media-color-actions',
            '--media-fixture-directory',str(args.fixture_directory),'--rounds','1','--require-orderly-stop']
        with (args.output/(name+'.log')).open('w') as log:
            result=subprocess.run(command,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT)
        assert result.returncode==0,'Failed trial retained: '+name
        receipt=json.loads((directory/'receipt.json').read_text())
        assert receipt['restored'] and receipt['outcome']=='verified-native-cpu-lifecycle'
        assert receipt['cpu_vpu_cacheable_requested']==(mode=='on') and receipt['cpu_vpu_ram_shm_verified']
        assert receipt['cpu_vpu_header_check']['verified'] and receipt['cpu_vpu_checks']['verified']
        samples=receipt['cpu_vpu_profile']
        row={'name':name,'mode':mode,'video':summarize_video_intervals(receipt['media_checks']['frame_intervals']),
            'cpu_one_core_percent':sum(row['cpu_one_core_percent'] for row in receipt['cpu_vpu_profile_summary']['processes']),
            'snapshot_pss_swap_max_kb':max(row['pss_kb']+row['swap_pss_kb'] for row in samples),
            'ready_seconds':receipt['rounds'][0]['ready_seconds'],
            'copy_ms':receipt['cpu_vpu_copy_timings']['mean_ms'],
            'header_error':receipt['cpu_vpu_header_check']['max_error']}
        report['runs'].append(row);save()
        print(json.dumps(row),flush=True)
medians={}
for mode in ('off','on'):
    rows=[row for row in report['runs'] if row['mode']==mode]
    medians[mode]={key:statistics.median(values) for key,values in {
        'fps':[row['video']['fps'] for row in rows],
        'p95_ms':[row['video']['interval_p95_ms'] for row in rows],
        'cpu_one_core_percent':[row['cpu_one_core_percent'] for row in rows],
        'snapshot_pss_swap_max_kb':[row['snapshot_pss_swap_max_kb'] for row in rows],
        'ready_seconds':[row['ready_seconds'] for row in rows],
        'copy_ms':[row['copy_ms']['copy_ms'] for row in rows]}.items()}
report['medians']=medians;a,b=medians['off'],medians['on']
report['gates']={'fps':b['fps']>=a['fps']*.95,'p95':b['p95_ms']<=a['p95_ms']*1.05,
    'snapshot_memory':b['snapshot_pss_swap_max_kb']<=a['snapshot_pss_swap_max_kb']*1.05,
    'ready':b['ready_seconds']<=a['ready_seconds']*1.10,
    'cpu_improvement':b['cpu_one_core_percent']<a['cpu_one_core_percent'],
    'copy_improvement':b['copy_ms']<a['copy_ms']}
report['verified']=all(report['gates'].values())
report['limits']=['Single SKU/native direction/local controlled H264, not a game/heavy-page matrix.',
    'Two process-memory snapshots per run do not capture a continuous peak.',
    'Video callbacks and native first-UI ready are not physical panel FPS or page time-to-interactive.',
    'Alternating runs retain OS caches; no system cache or frequency changes are made.',
    'Experimental policy stays opt-in even when this bounded comparison passes.']
save();assert report['verified'],report['gates']
print(json.dumps({'medians':medians,'gates':report['gates']}),flush=True)
