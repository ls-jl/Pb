#!/usr/bin/env python3
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Sequential cold-profile A/B; keep failed/trace runs out of promotion decisions."""
import argparse
import json
from pathlib import Path
import statistics
import subprocess
import sys

parser=argparse.ArgumentParser()
parser.add_argument('--serial',required=True)
parser.add_argument('--host',required=True)
parser.add_argument('--runtime',required=True)
parser.add_argument('--wpe',required=True)
parser.add_argument('--output',type=Path,required=True)
parser.add_argument('--analyze-only',action='store_true')
args=parser.parse_args()
if args.analyze_only:
    if not args.output.is_dir(): parser.error('Missing completed matrix directory')
else:
    args.output.mkdir(parents=True,exist_ok=False)
results={}
for variant,policy,compiler in [('baseline','baseline','4-2'),('balanced-4-2','balanced','4-2'),
                                ('balanced-2-1','balanced','2-1'),('balanced-1-1','balanced','1-1')]:
    results[variant]={}
    for workload in ('scroll','compile','game'):
        directory=args.output/(args.output.name+'-'+variant+'-'+workload)
        command=[sys.executable,str(Path(__file__).with_name('compare_latest.py')),
            '--serial',args.serial,'--host',args.host,'--chromium',args.runtime,'--wpe',args.wpe,
            '--output',str(directory),'--trials','3','--paths','chromium-gpu','--workload',workload,
            '--memory-policy',policy,'--compiler-profile',compiler,
            '--acknowledge-no-sandbox','--acknowledge-miniapp-pause']
        if not args.analyze_only: subprocess.run(command,check=True)
        rows=[json.loads(path.read_text()) for path in directory.glob('chromium-required-*.json')]
        if len(rows)!=3 or any(row.get('error') or row.get('diagnostic_trace') for row in rows):
            raise SystemExit('Invalid performance group: '+str(directory))
        group={key:statistics.median(row['summary'][key] for row in rows) for key in
               ('peak_pss_mib','active_median_pss_mib','peak_swap_pss_mib','cpu_one_core_percent')}
        group.update(fps=statistics.median(row['finish']['data']['updateFps'] for row in rows),
            p95=statistics.median(row['finish']['data']['intervalP95'] for row in rows),
            ready_ms=statistics.median((row['start']['at']-row['launched_at'])*1000-3000 for row in rows),
            resident_and_swap_peak=statistics.median(max((sample['pss_kb']+sample['swap_pss_kb'])/1024
                for sample in row['samples']) for row in rows))
        group['cpu_freq_khz']=sorted({sample.get('cpu_freq_khz') for row in rows for sample in row['samples']},key=str)
        results[variant][workload]=group
        (args.output/'progress.json').write_text(json.dumps(results,indent=2))

eligible={}
for variant,groups in results.items():
    if variant=='baseline':continue
    failures=[]
    for workload,group in groups.items():
        baseline=results['baseline'][workload]
        for name,passed in [
            ('fps',group['fps']>=baseline['fps']*.95),
            ('p95',group['p95']<=baseline['p95']*1.05),
            ('startup',group['ready_ms']<=baseline['ready_ms']*1.10),
            ('memory',group['peak_pss_mib']<=baseline['peak_pss_mib']*1.05),
            ('combined_memory',group['resident_and_swap_peak']<=baseline['resident_and_swap_peak']*1.05)]:
            if not passed:failures.append(workload+':'+name)
        if group.get('cpu_freq_khz')!=baseline.get('cpu_freq_khz'):
            failures.append(workload+':power_state_mismatch')
    eligible[variant]={'passed':not failures,'failures':failures}
winner='balanced-4-2'
passing=[variant for variant,decision in eligible.items() if decision['passed']]
if passing:
    best=min(passing,key=lambda variant:results[variant]['compile']['peak_pss_mib'])
    reference=results['balanced-4-2']['compile']['peak_pss_mib']
    if results[best]['compile']['peak_pss_mib']<=reference*.97:
        winner=best
    else:
        # Below 3% memory delta, choose materially faster; ties retain upstream.
        speed=lambda variant:sum(results[variant][w]['fps']/results['baseline'][w]['fps']
                                  for w in ('scroll','compile','game'))/3
        fastest=max(passing,key=speed)
        if not eligible['balanced-4-2']['passed'] or speed(fastest)>speed('balanced-4-2')*1.01:
            winner=fastest
else:
    winner='baseline'
report={'results':results,'gates':eligible,'selected':winner,
        'compiler_profile':'4-2' if winner=='baseline' else winner.removeprefix('balanced-'),
        'accepted':False,'limits':['Single SKU; these are JS updates, not physical presentation FPS.',
                                  'Ready latency is the controlled page callback proxy, not native touch readiness.',
                                  'No automatic manifest promotion; pressure acceptance is separate.']}
(args.output/'selection.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
