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
"""Retain strict display joins, then add admission-aware native DOWN timing."""
import argparse
import json
from pathlib import Path
import re

from analyze_physical_scroll_trace import analyze as reference_analyze,digest
from native_contact_timing import contact_timing,first_scroll_timing
from native_gate_trace import read_gate_trace


def analyze(receipt_path,processor):
    sources={n:digest(Path(__file__).with_name(n)) for n in ('analyze_contact_trace.py',
        'native_contact_timing.py','analyze_physical_scroll_trace.py','native_gate_trace.py','native_input_pipeline.py')}
    reference=reference_analyze(receipt_path,processor)
    receipt=json.loads(receipt_path.read_text());mode=next(r for r in receipt['modes'] if r['mode']=='native')
    trial=mode['performance_checks'][0];frame=trial['frame_trace'];meta=frame['raw_gate_log']
    assert meta['session']==mode['session'] and re.fullmatch('[0-9a-f]{32}',mode['session'])
    relative=Path(meta['path']);assert not relative.is_absolute() and '..' not in relative.parts
    raw=receipt_path.parent/relative;assert not raw.is_symlink()
    path=raw.resolve(strict=True);assert path.is_relative_to(receipt_path.parent.resolve())
    assert path.stat().st_size==meta['bytes'] and 0<meta['bytes']<=4*1024**2 and digest(path)==meta['sha256']
    text=path.read_text();gate=read_gate_trace(text,frame);assert gate
    physical=trial['physical_scroll']
    assert all(frame['started_ns']<=i['native']['window_ns'][0]<i['native']['window_ns'][1]<=frame['stopped_ns']
        for i in physical['fixed_train']['host_injections'])
    contacts=contact_timing(text,physical['fixed_train']['host_injections'],physical['probe']['rows'],frame['stopped_ns'])
    starts=first_scroll_timing(contacts,reference['rounds'][0]['input']['matches'])
    assert all(digest(Path(__file__).with_name(n))==v for n,v in sources.items())
    return dict(kind='decoded_contact_down_to_first_scroll_kms',receipt_sha256=digest(receipt_path),
        processor_sha256=digest(processor),analysis_sources=sources,raw_gate_sha256=meta['sha256'],
        reference=reference,contacts=contacts,first_scroll=starts,
        performance_accepted=False,physical_scanout_accepted=False)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--receipt',type=Path,required=True)
    parser.add_argument('--processor',type=Path,default=Path('/srv/Pb-build/sdk/host/bin/trace_processor_shell-v55.3'))
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();result=analyze(args.receipt,args.processor)
    with args.output.open('x') as stream:json.dump(result,stream,indent=2);stream.write('\n')
    args.output.chmod(0o600)
    print(json.dumps(dict(path=str(args.output),sha256=digest(args.output),
        matched=result['first_scroll']['matched'],source_down=result['first_scroll']['source_down_to_first_scroll_kms'])))
