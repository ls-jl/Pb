# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Correlate completed native stages, never infer pixels or renderer submission time."""
import math


def distribution(values):
    assert values and all(isinstance(value,(int,float)) and math.isfinite(value) for value in values)
    ordered=sorted(values)
    return {'samples':len(values),'min_ms':ordered[0],'p50_ms':ordered[len(ordered)//2],
        'p95_ms':ordered[min(len(ordered)-1,math.floor(len(ordered)*.95))],
        'p99_ms':ordered[min(len(ordered)-1,math.floor(len(ordered)*.99))],'max_ms':ordered[-1]}


def checked_trace_records(trace,accelerated):
    assert trace['version']==1 and trace['capacity']==1024 and trace['gpu'] is accelerated
    assert trace['overwritten']==trace['clock_errors']==0 and 0<=trace['incomplete']<=1
    begin,end=trace['started_ns'],trace['stopped_ns']
    assert isinstance(begin,int) and isinstance(end,int) and 0<begin<end
    records=trace['records'];assert 100<=len(records)<=1024
    order=('repaint_ns','render_done_ns','fence_armed_ns','fence_ready_ns',
        'atomic_begin_ns','atomic_done_ns','finish_ns')
    previous_serial=previous_client=0
    for row in records:
        assert isinstance(row['serial'],int) and previous_serial<row['serial']<=2**32-1
        assert isinstance(row['client_serial'],int) and row['client_serial']>=previous_client
        timestamps=[row[key] for key in order]
        assert all(isinstance(value,int) and begin<=value<=end for value in timestamps)
        assert timestamps==sorted(timestamps),'Native stages are not chronological'
        assert (row['client_serial']==0)==(row['client_ns']==0)
        assert not row['client_ns'] or begin<=row['client_ns']<=row['repaint_ns']
        assert isinstance(row['target_ns'],int) and row['target_ns']>=0
        if not accelerated:assert row['render_done_ns']==row['fence_armed_ns']==row['fence_ready_ns']
        previous_serial=row['serial'];previous_client=row['client_serial']
    return records


def analyze_trace(trace,snapshots,accelerated):
    records=checked_trace_records(trace,accelerated)
    first,last=snapshots[0],snapshots[-1]
    expected=last['commits']-first['commits'];assert expected>=100
    chosen=[(i,row) for i,row in enumerate(records) if first['sampled_ns']<row['atomic_done_ns']<=last['sampled_ns']]
    assert len(chosen)==expected,'Trace does not cover the complete measured KMS window'
    assert chosen[0][0]>0,'Missing presentation history before active window'
    stages={name:[] for name in ('renderer_call','buffer_fence_setup','fence_callback_delay','atomic',
        'post_atomic_finish','repaint_to_present','between_finish_and_repaint','presentation_interval')}
    client_to_repaint=[];client_to_present=[];target_delta=[];tails=[];repeated=coalesced=0
    pairs={'renderer_call':('repaint_ns','render_done_ns'),
        'buffer_fence_setup':('render_done_ns','fence_armed_ns'),
        'fence_callback_delay':('fence_armed_ns','fence_ready_ns'),
        'atomic':('atomic_begin_ns','atomic_done_ns'),
        'post_atomic_finish':('atomic_done_ns','finish_ns'),
        'repaint_to_present':('repaint_ns','atomic_done_ns')}
    for index,row in chosen:
        old=records[index-1]
        assert old['serial']+1==row['serial'],'Incomplete frame in the active window'
        for name,(left,right) in pairs.items():stages[name].append((row[right]-row[left])/1e6)
        idle=(row['repaint_ns']-old['finish_ns'])/1e6
        assert idle>=0,'Overlapping backend frame cycles'
        interval=(row['atomic_done_ns']-old['atomic_done_ns'])/1e6
        assert interval>0
        stages['between_finish_and_repaint'].append(idle);stages['presentation_interval'].append(interval)
        if row['target_ns']:target_delta.append((row['repaint_ns']-row['target_ns'])/1e6)
        fresh=row['client_serial'] and row['client_serial']!=old['client_serial']
        if fresh:
            client_to_repaint.append((row['repaint_ns']-row['client_ns'])/1e6)
            client_to_present.append((row['atomic_done_ns']-row['client_ns'])/1e6)
            coalesced+=max(0,row['client_serial']-old['client_serial']-1)
        else:repeated+=1
        if interval>50:
            tails.append({'serial':row['serial'],'interval_ms':interval,'idle_ms':idle,
                'renderer_ms':stages['renderer_call'][-1],'atomic_ms':stages['atomic'][-1],
                'client_serial_delta':row['client_serial']-old['client_serial'],
                'observed_client_gap_ms':(row['client_ns']-old['client_ns'])/1e6 if fresh and old['client_ns'] else None})
    assert client_to_present,'No root-sized client commits observed in the active window'
    result={'frames':expected,'stages':{key:distribution(value) for key,value in stages.items()},
        'observed_client_to_repaint':distribution(client_to_repaint),
        'observed_client_to_present':distribution(client_to_present),
        'repaint_target_delta':distribution(target_delta) if target_delta else None,
        'repeated_client_frames':repeated,'unpresented_commit_serials':coalesced,
        'tail_count':len(tails),'tail_examples':tails[:128],
        'limits':['Client time is compositor receipt of the latest root-sized desktop commit, not Blink/Viz submission or evdev input.',
            'Selected commit metadata is frozen at repaint; serial gaps are not reconstructed as individual source timings.',
            'Repaint targets are translated from the Weston presentation clock to monotonic time with a <=1ms sampling-span gate.',
            'Fence delay includes event-loop wakeup; setup includes buffer import. Renderer call is not total GPU execution.',
            'KMS completion is not camera/photodiode or per-pixel presentation evidence.'], 'verified':True}
    return result
