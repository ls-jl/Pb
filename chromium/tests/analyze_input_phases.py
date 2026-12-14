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
"""Exact input/display/KMS phase trees without claiming shader/GPU evidence."""
import argparse
import csv
import io
import json
from pathlib import Path
import subprocess

from analyze_physical_scroll_trace import analyze,digest
from analyze_pipeline_trace import diagnostic_mode
from native_scroll_stalls import attribute_input_phases


def analyze_phases(receipt_path,processor):
    sources={name:digest(Path(__file__).with_name(name)) for name in
        ('analyze_input_phases.py','native_scroll_stalls.py','analyze_physical_scroll_trace.py',
         'analyze_pipeline_trace.py','native_input_pipeline.py','native_frame_trace.py')}
    joined=analyze(receipt_path,processor)
    receipt=json.loads(receipt_path.read_text())
    trial=diagnostic_mode(receipt)['performance_checks'][0]
    meta=trial['chromium_pipeline_trace']
    assert meta['input_scrolling_category'] is True
    trace=receipt_path.parent/meta['file'];assert digest(trace)==meta['sha256']
    matches=joined['rounds'][0]['input']['matches'];assert matches
    ids=','.join(str(m['event_slice']) for m in matches)
    sql="""SELECT s.id AS event,s.ts AS event_ts,s.dur AS event_dur,
      d.id AS phase,d.parent_id AS parent,d.depth-s.depth AS depth,d.name,d.ts,d.dur
      FROM slice s JOIN descendant_slice(s.id) d
      WHERE s.id IN (%s) ORDER BY s.id,d.ts,d.id""" % ids
    result=subprocess.run([str(processor),'query',str(trace),sql],capture_output=True,text=True,check=True,timeout=30)
    phases=list(csv.DictReader(io.StringIO(result.stdout)))
    for row in phases:
        for key in ('event','event_ts','event_dur','phase','parent','depth','ts','dur'):row[key]=int(row[key])
    report=attribute_input_phases(matches,phases)
    assert all(digest(Path(__file__).with_name(n))==v for n,v in sources.items()),'Analysis source changed'
    return dict(kind='exact_input_phase_tree_v1',receipt=str(receipt_path),receipt_sha256=digest(receipt_path),
        trace_sha256=digest(trace),processor_sha256=digest(processor),analysis_sources=sources,
        input_coverage=joined['rounds'][0]['input']['coverage'],query=sql,analysis=report,
        raw_phases=phases,performance_accepted=False,physical_scanout_accepted=False)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--receipt',type=Path,required=True)
    parser.add_argument('--processor',type=Path,default=Path('/srv/Pb-build/sdk/host/bin/trace_processor_shell-v55.3'))
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();report=analyze_phases(args.receipt,args.processor)
    with args.output.open('x') as f:json.dump(report,f,indent=2);f.write('\n')
    print(json.dumps(dict(events=report['analysis']['events'],phases=report['analysis']['phases']),indent=2))
