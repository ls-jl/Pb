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
"""Worker phase attribution, not input authority or physical latency proof."""
import json
import re
from native_frame_trace import distribution

PHASES=('sent_ns','received_ns','mapped_ns','synced_ns','scanned_ns','ended_ns','completed_ns','observed_ns')
LABELS=('send_to_receive','validate_map','sync_start','scan','sync_end','unmap_close','reply_to_parent')


def read_alpha_trace(log,started=None,stopped=None):
    metas=[json.loads(row) for row in re.findall(r'Pen alpha timing meta: (\{[^\n]+\})$',log,re.M)]
    if started is not None:metas=[m for m in metas if m.get('trace_ns')==started]
    rows=[json.loads(row) for row in re.findall(r'Pen alpha timing row: (\{[^\n]+\})$',log,re.M)]
    if not metas:
        assert not any(started is None or r.get('trace_ns')==started for r in rows),'Orphan alpha rows'
        return None
    assert len(metas)==1,'Ambiguous alpha window'
    meta=metas[0]
    for name in ('version','trace_ns','stopped_ns','count','dropped','invalid'):
        assert type(meta[name]) is int and 0<=meta[name]<2**64
    assert meta['version']==2 and 1000<=meta['trace_ns']<=meta['stopped_ns']
    assert stopped is None or meta['stopped_ns']==stopped
    assert meta['dropped']==meta['invalid']==0 and meta['count']<=512,'Incomplete alpha trace'
    rows=[r for r in rows if r.get('trace_ns')==meta['trace_ns']]
    assert len(rows)==meta['count'] and [r['index'] for r in rows]==list(range(meta['count']))
    previous,sequence=meta['trace_ns'],0
    for row in rows:
        for name in ('sequence','expired',*PHASES):
            assert type(row[name]) is int and 0<=row[name]<2**64
        values=[row[name] for name in PHASES]
        assert values==sorted(values) and values[0]>=1000,'Reversed alpha phase'
        assert previous<=row['observed_ns']<=meta['stopped_ns'] and row['sequence']>sequence
        budget=200000000 if row['sequence']==1 else 30000000
        assert row['expired'] in (0,1) and row['expired']==int(row['observed_ns']-row['sent_ns']>=budget)
        cpu=row['cpu_ns']
        assert cpu is None or type(cpu) is int and 0<=cpu<2**64-1 and cpu<=row['completed_ns']-row['received_ns']
        previous,sequence=row['observed_ns'],row['sequence']
    return {**meta,'records':rows}


def analyze_alpha_trace(trace):
    rows=[r for r in trace['records'] if r['sent_ns']>=trace['trace_ns']]
    def metric(values):return distribution([value/1e6 for value in values]) if values else None
    phases={label:metric([r[b]-r[a] for r in rows]) for a,b,label in zip(PHASES,PHASES[1:],LABELS)}
    known=[r for r in rows if r['cpu_ns'] is not None]
    return dict(samples=len(rows),leading_requests=len(trace['records'])-len(rows),
        expired=sum(r['expired'] for r in rows),cpu_known=len(known),cpu_unknown=len(rows)-len(known),
        phases=phases,roundtrip=metric([r['observed_ns']-r['sent_ns'] for r in rows]),
        worker_wall=metric([r['completed_ns']-r['received_ns'] for r in rows]),
        worker_cpu=metric([r['cpu_ns'] for r in known]),
        worker_non_cpu_wall=metric([r['completed_ns']-r['received_ns']-r['cpu_ns'] for r in known]),
        limits=['Phase values are wall time; CPU overlaps wall and percentiles are not additive.',
            'Send-to-receive and reply-to-parent combine IPC, syscall and process scheduling; they do not isolate each cause.',
            'Non-CPU worker wall includes blocking/preemption, not scheduler latency alone.',
            'Metadata never authorizes input; software observations are not physical input-to-pixel proof.'])
