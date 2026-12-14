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
"""Attribute native menu stalls without treating traced runs as performance gates."""
from native_frame_trace import checked_trace_records,distribution
from native_menu_performance_checks import active_commits


def analyze_menu_trace(trace,bursts,accelerated):
    records=checked_trace_records(trace,accelerated)
    assert len(bursts)==6
    stages={name:[] for name in ('renderer_call','buffer_fence_setup','fence_callback_delay',
        'atomic','post_atomic_finish','repaint_to_present','between_finish_and_repaint','presentation_interval')}
    pairs={'renderer_call':('repaint_ns','render_done_ns'),
        'buffer_fence_setup':('render_done_ns','fence_armed_ns'),
        'fence_callback_delay':('fence_armed_ns','fence_ready_ns'),
        'atomic':('atomic_begin_ns','atomic_done_ns'),
        'post_atomic_finish':('atomic_done_ns','finish_ns'),
        'repaint_to_present':('repaint_ns','atomic_done_ns')}
    source_age=[];source_gaps=[];target_delta=[];tails=[]
    selected=covered=repeated=coalesced=0
    for burst in bursts:
        before,after=burst['before'],burst['after']
        assert trace['started_ns']<=before['sampled_ns']<after['sampled_ns']<=trace['stopped_ns']
        rows=[(i,row) for i,row in enumerate(records)
            if before['sampled_ns']<row['atomic_done_ns']<=after['sampled_ns']]
        assert len(rows)==after['commits']-before['commits'],'Trace/KMS coverage mismatch'
        covered+=len(rows)
        for window in active_commits(before,after,burst['timing']):
            start,end=window['start_ns'],window['end_ns']
            active=[(i,row) for i,row in rows if start<=row['atomic_done_ns']<=end]
            assert len(active)==window['completed']
            for index,row in active:
                selected+=1
                for name,(left,right) in pairs.items():stages[name].append((row[right]-row[left])/1e6)
                old=records[index-1] if index else None
                fresh=row['client_serial'] and (old is None or row['client_serial']!=old['client_serial'])
                if fresh:source_age.append((row['atomic_done_ns']-row['client_ns'])/1e6)
                else:repeated+=1
                if row['target_ns']:target_delta.append((row['repaint_ns']-row['target_ns'])/1e6)
                if old is None or old['atomic_done_ns']<start:continue
                assert old['serial']+1==row['serial'],'Incomplete native frame in active window'
                idle=(row['repaint_ns']-old['finish_ns'])/1e6
                interval=(row['atomic_done_ns']-old['atomic_done_ns'])/1e6
                assert idle>=0 and interval>0
                stages['between_finish_and_repaint'].append(idle)
                stages['presentation_interval'].append(interval)
                gap=None
                if fresh:
                    coalesced+=max(0,row['client_serial']-old['client_serial']-1)
                    if old['client_ns']:
                        gap=(row['client_ns']-old['client_ns'])/1e6
                        source_gaps.append(gap)
                if interval>50:
                    tails.append({'serial':row['serial'],'client_serial':row['client_serial'],
                        'interval_ms':interval,'idle_ms':idle,'observed_client_gap_ms':gap,
                        **{name:(row[right]-row[left])/1e6 for name,(left,right) in pairs.items()}})
    assert selected>=100 and source_age,'Insufficient native menu/source observations'
    return {'active_frames':selected,'covered_burst_frames':covered,
        'stages':{name:distribution(values) for name,values in stages.items()},
        'observed_client_to_present':distribution(source_age),
        'observed_client_gap':distribution(source_gaps) if source_gaps else None,
        'repaint_target_delta':distribution(target_delta) if target_delta else None,
        'repeated_client_frames':repeated,'unpresented_commit_serials':coalesced,
        'tail_count':len(tails),'tail_examples':sorted(tails,key=lambda row:row['interval_ms'],reverse=True)[:128],
        'limits':['Explicit native trace overhead; not an untraced FPS promotion or physical input-to-photon measurement.',
            'Client time is Weston receipt of a root-sized buffer, not Blink/Viz submission.',
            'Fence callback delay includes GPU execution and event-loop wakeup; renderer call is not total GPU work.',
            'Host sampling and snap-tail frames are excluded from active windows, not reconstructed as dropped frames.']}
