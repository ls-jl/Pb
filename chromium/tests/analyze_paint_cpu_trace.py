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
"""Add coarse CPU budgets to the unchanged exact-frame reader, offline only."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import subprocess

from analyze_main_frame_trace import analyze as reference_analyze
from paint_cpu_budget import budget_query,decode_budget_rows,analyze_budget


def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def analyze(receipt_path,processor,layer_window=False,main_tasks=False):
    assert type(main_tasks) is bool,'Main-task CPU partitions require an explicit boolean'
    sources={name:digest(Path(__file__).with_name(name)) for name in
        ('analyze_paint_cpu_trace.py','paint_cpu_budget.py','analyze_main_frame_trace.py')+
        (('main_task_budget.py',) if main_tasks else ())}
    reference=reference_analyze(receipt_path,processor,layer_window=layer_window)
    receipt=json.loads(receipt_path.read_text())
    trials={(mode['mode'],trial['round']):trial for mode in receipt['modes']
        for trial in mode.get('performance_checks',[])}
    budgets=[]
    for result in reference['rounds']:
        assert result['paint_recording_category'],'CPU Paint accounting requires actual Paint reporter scopes'
        trial=trials[(result['mode'],result['round'])];meta=trial['chromium_pipeline_trace']
        path=(receipt_path.parent/meta['file']).resolve(strict=True)
        assert path.is_relative_to(receipt_path.parent.resolve()) and digest(path)==meta['sha256']
        query=budget_query([row['main_slice'] for row in result['matches']])
        run=subprocess.run([str(processor),'query',str(path),query],capture_output=True,text=True,check=True,timeout=30)
        rows=decode_budget_rows(list(csv.DictReader(io.StringIO(run.stdout))))
        entry=dict(mode=result['mode'],round=result['round'],trace_sha256=meta['sha256'],
            budget=analyze_budget(rows,result['matches']))
        if main_tasks:
            from main_task_budget import analyze_main_tasks
            entry['main_tasks']=analyze_main_tasks(rows,result['matches'])
        budgets.append(entry)
    assert all(digest(Path(__file__).with_name(name))==value for name,value in sources.items())
    return dict(kind='exact_main_frame_coarse_paint_cpu',receipt_sha256=digest(receipt_path),
        processor_sha256=reference['processor_sha256'],source_sha256=sources,
        reference=reference,rounds=budgets,performance_accepted=False,
        limits=['Offline reanalysis, no new engine/device measurements or changed old clock validation.',
            'Root phase CPU is not per-layer/raster/shader CPU; physical/pacing gates remain unchanged.'])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--receipt',type=Path,required=True)
    parser.add_argument('--processor',type=Path,default=Path('/srv/Pb-build/sdk/host/bin/trace_processor_shell-v55.3'))
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--layer-window',action='store_true')
    parser.add_argument('--main-tasks',action='store_true',help='Partition actual direct child CPU without changing the default reader')
    args=parser.parse_args()
    assert args.output.parent.is_dir() and not args.output.exists() and not args.output.is_symlink()
    report=analyze(args.receipt,args.processor,args.layer_window,args.main_tasks)
    with args.output.open('x') as stream:json.dump(report,stream,indent=2);stream.write('\n')
    args.output.chmod(0o600)
    print(json.dumps(dict(output=str(args.output),sha256=digest(args.output))))
