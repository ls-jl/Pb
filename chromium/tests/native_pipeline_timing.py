# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Explicit Chromium flow IDs and callback owners, never nearest-time guesses."""
from native_frame_trace import distribution
from native_input_pipeline import join_display_presentations, POST, FINISH
from pipeline_trace import analyze_gpu_task_timings

GENERATE='STEP_GENERATE_COMPOSITOR_FRAME'
AGGREGATE='STEP_SURFACE_AGGREGATION'
RECORD='STEP_BACKEND_SEND_BUFFER_SWAP'
NONPRODUCING={'STEP_DID_NOT_PRODUCE_COMPOSITOR_FRAME','STEP_DID_NOT_PRODUCE_FRAME'}

def analyze_fence_handoffs(events,frames,host_upid):
    queued,waiting,reply,sent,received=('Pen.Wayland'+name for name in
        ('FenceQueued','FenceWait','FenceReply','CommitSend','CommitReceive'))
    direct='Pen.WaylandFenceDirect'
    names={queued,waiting,reply,sent,received,direct};by_frame={};expected={str(row['display']):row for row in frames}
    assert expected and len(expected)==len(frames) and type(host_upid) is int and host_upid>0
    for event in events:
        identity=str(event['display'])
        if identity not in expected:continue
        row=expected[identity];name=event['name'];state=by_frame.setdefault(identity,{})
        assert name in names and name not in state,'Duplicate/unknown frame handoff event'
        assert type(event['frame']) is int and event['frame']==row['backend'],'Wrong backend frame ID'
        assert type(event['ts']) is int and event['ts']>0
        assert type(event['upid']) is int and event['upid']==(host_upid if name==received else row['gpu_upid']), 'Wrong handoff process'
        state[name]=event
    assert set(by_frame)==set(expected),'Missing selected handoff frames'
    metrics={key:[] for key in ('worker_queue','fence_wait_wall','fence_wait_cpu','reply_queue',
        'reply_to_send','post_to_send','send_to_receive','receive_to_record')}
    waited=zero=cpu_missing=cpu_inconsistent=0
    for identity,row in expected.items():
        state=by_frame[identity]
        assert {sent,received}<=state.keys(),'Missing send/receive handoff'
        assert type(row['gpu_upid']) is int and row['gpu_upid']>0 and row['gpu_upid']!=host_upid
        order=[row['gpu_post_submit_ns'],state[sent]['ts'],state[received]['ts'],row['record_ns']]
        assert all(type(value) is int and value>0 for value in order) and order==sorted(order),'Reversed frame handoff'
        for key,value in (('post_to_send',order[1]-order[0]),('send_to_receive',order[2]-order[1]),('receive_to_record',order[3]-order[2])):
            metrics[key].append(value/1e6)
        if {queued,waiting,reply}&state.keys():
            assert direct not in state,'Conflicting direct and fence paths'
            assert {queued,waiting,reply}<=state.keys(),'Incomplete fence wait path'
            wait=state[waiting]
            assert all(type(wait[key]) is int and wait[key]>=0 for key in ('dur','fences'))
            timeline=[order[0],state[queued]['ts'],wait['ts'],wait['ts']+wait['dur'],state[reply]['ts'],order[1]]
            assert timeline==sorted(timeline),'Reversed fence/reply handoff'
            for key,value in (('worker_queue',timeline[2]-timeline[1]),('fence_wait_wall',wait['dur']),
                    ('reply_queue',timeline[4]-timeline[3]),('reply_to_send',timeline[5]-timeline[4])):
                metrics[key].append(value/1e6)
            if type(wait.get('cpu')) is not int:cpu_missing+=1
            elif not 0<=wait['cpu']<=wait['dur']:cpu_inconsistent+=1
            else:metrics['fence_wait_cpu'].append(wait['cpu']/1e6)
            waited+=1;zero+=wait['fences']==0
        else:
            assert direct in state and order[0]<=state[direct]['ts']<=order[1],'Missing explicit direct-path evidence'
    return dict(frames=len(frames),wait_frames=waited,direct_frames=len(frames)-waited,zero_fence_wait_frames=zero,
        fence_cpu_missing_frames=cpu_missing,fence_cpu_inconsistent_frames=cpu_inconsistent,
        stages={key:distribution(values) if values else None for key,values in metrics.items()},
        limits=['Both display trace ID and backend frame ID plus source process must agree.',
            'Fence wait wall time includes blocking and descheduling, not just GPU execution.',
            'Missing/inconsistent thread CPU samples are counted, not clamped or substituted for wall time.',
            'An explicit direct-path marker is required when no fence task is observed; partial traces fail.'])

def analyze_dispatch_tasks(spans,selected,tasks):
    """Clip observed task scopes to ID-matched GPU/browser handoff windows."""
    expected=set(map(str,selected));matched={};metrics={key:[] for key in
        ('gpu_post_scope','handoff_signed','observed_browser_task_overlap','unaccounted_handoff')}
    assert expected and len(expected)==len(selected)
    for span in spans:
        identity=str(span['display'])
        if identity not in expected:continue
        assert identity not in matched,'Duplicate handoff scope for selected display'
        assert span['gpu_upid']!=span['host_upid'] and all(type(span[key]) is int and span[key]>0
            for key in ('gpu_upid','host_upid','track','post','post_end','host_begin','record','host_end'))
        assert span['post']<=span['post_end'] and span['post']<=span['host_begin']<=span['record']<=span['host_end']
        first,last=span['post_end'],span['host_begin'];intervals=[]
        for task in tasks:
            if task['track']!=span['track']:continue
            assert all(type(task[key]) is int and task[key]>0 for key in ('start','end')) and task['start']<=task['end']
            begin,end=max(first,task['start']),min(last,task['end'])
            if begin<end:intervals.append((begin,end))
        # Epoll/native handlers may nest inside RunTask; use the interval union.
        covered=0;until=first
        for begin,end in sorted(intervals):
            covered+=max(0,end-max(begin,until));until=max(until,end)
        gap=last-first
        for key,value in zip(metrics,(span['post_end']-span['post'],gap,covered,max(0,gap)-covered)):
            metrics[key].append(value/1e6)
        matched[identity]=span
    assert set(matched)==expected,'Handoff scopes do not cover selected frames'
    return dict(frames=len(matched),overlapping_gpu_host_scopes=sum(value<0 for value in metrics['handoff_signed']),
        stages={key:distribution(values) for key,values in metrics.items()},
        limits=['Scopes are joined by display ID and real trace ancestry, not nearest timestamps.',
            'Unaccounted time can include untraced work, IPC and descheduling; it is not proven idle or GPU time.',
            'Task overlap is wall-clock coverage, not additive CPU time or a performance acceptance result.'])


def analyze_pipeline(graphics,records,gpu_tasks,callbacks):
    native,offset=join_display_presentations(graphics,records)
    surfaces={};displays={};record_processes={};nonproducing={};nonproducing_counts={}
    for event in graphics:
        if event['step'] in NONPRODUCING:
            assert event.get('surface') is not None and event.get('display') is None, \
                'Nonproducing lifecycle marker has the wrong ID domain'
            assert type(event['ts']) is int and event['ts']>0,'Invalid lifecycle timestamp'
            # These are BeginFrame lifecycle attempts, not unique produced-frame
            # stages. Preserve repeated observations without using them in joins.
            nonproducing.setdefault((str(event['surface']),event['step']),[]).append(event['ts'])
            nonproducing_counts[event['step']]=nonproducing_counts.get(event['step'],0)+1
            continue
        for key,store in (('surface',surfaces),('display',displays)):
            if event.get(key) is None:continue
            frame=store.setdefault(str(event[key]),{})
            assert event['step'] not in frame,'Duplicate pipeline stage'
            frame[event['step']]=event['ts']
            if key=='display' and event['step']==AGGREGATE:frame['surfaces']=event.get('aggregated',[])
            if key=='display' and event.get('backend') is not None:frame['backend']=event['backend']
            if key=='display' and event['step']=='STEP_BUFFER_SWAP_POST_SUBMIT':frame['gpu_upid']=event.get('upid')
            if key=='display' and event['step']==RECORD:record_processes[str(event[key])]=event.get('upid')
    processes={record_processes[key] for key in native}
    assert len(processes)==1 and next(iter(processes)) is not None,'Missing unique Wayland record process'
    process=next(iter(processes));created={};done={};waits=[]
    for event in callbacks:
        if event['upid']!=process:continue
        assert type(event['owner']) is int and type(event['ts']) is int and event['ts']>0
        name=event['name']
        if name=='WaitForFrameCallback':waits.append(event);continue
        store=created if name=='CreateFrameCallback' else done
        assert name in ('CreateFrameCallback','HandleFrameCallback')
        assert event['owner'] not in store,'Ambiguous callback owner within the browser process'
        store[event['owner']]=event['ts']
    metrics={name:[] for name in ('generate_to_submit','submit_to_receive','receive_to_draw','draw_to_swap_request',
        'swap_request_to_gpu_post_submit','gpu_post_submit_to_record','record_to_playback','playback_to_native_receipt',
        'generate_to_kms','record_to_kms')}
    matches=[];callback_delays=[];post_callback=[];callback_waiting=unknown=0
    for identity,row in native.items():
        frame=displays[identity]
        sources=[surfaces[key] for key in frame['surfaces'] if key in surfaces and GENERATE in surfaces[key]]
        assert len(sources)==1,'Missing/ambiguous renderer surface for selected display frame'
        source=sources[0]
        ordered=[source[GENERATE],source['STEP_SUBMIT_COMPOSITOR_FRAME'],source['STEP_RECEIVE_COMPOSITOR_FRAME'],
            frame['STEP_DRAW_AND_SWAP'],frame['STEP_SEND_BUFFER_SWAP'],frame['STEP_BUFFER_SWAP_POST_SUBMIT'],
            frame[RECORD],frame[POST],row['client_ns'],row['atomic_done_ns']]
        assert all(type(value) is int and value>0 for value in ordered) and ordered==sorted(ordered),'Nonchronological matched pipeline'
        assert row['client_ns']<=frame[FINISH]
        for name,left,right in zip(list(metrics)[:8],ordered[:8],ordered[1:9]):metrics[name].append((right-left)/1e6)
        metrics['generate_to_kms'].append((ordered[-1]-ordered[0])/1e6)
        metrics['record_to_kms'].append((ordered[-1]-frame[RECORD])/1e6)
        observed=[event for event in waits if frame[RECORD]<=event['ts']<=frame[POST]]
        wait_ms=None
        if observed:
            callback_waiting+=1;owners={event['owner'] for event in observed}
            if len(owners)!=1 or next(iter(owners)) not in done or next(iter(owners)) not in created:unknown+=1
            else:
                owner=next(iter(owners));first=min(event['ts'] for event in observed)
                delta=(frame['backend']-owner)&0xffffffff
                assert 0<delta<2**31 and created[owner]<=first<=done[owner]<=frame[POST],'Invalid callback wait association'
                wait_ms=(done[owner]-first)/1e6
                callback_delays.append(wait_ms);post_callback.append((frame[POST]-done[owner])/1e6)
        matches.append(dict(display=identity,backend=frame['backend'],native_serial=row['serial'],
            gpu_upid=frame.get('gpu_upid'),gpu_post_submit_ns=ordered[5],record_ns=frame[RECORD],
            generated_ns=ordered[0],client_ns=row['client_ns'],kms_ns=row['atomic_done_ns'],
            observed_callback_wait=bool(observed),verified_callback_wait_ms=wait_ms))
    gpu=analyze_gpu_task_timings(gpu_tasks,list(native)) if gpu_tasks else None
    return dict(frames=len(native),serial_offset=offset,stages={name:distribution(values) for name,values in metrics.items()},
        nonproducing_lifecycle=dict(events=sum(nonproducing_counts.values()),by_step=nonproducing_counts,
            repeated_id_steps=[dict(surface=surface,step=step,count=len(times),timestamps_ns=sorted(times))
                for (surface,step),times in sorted(nonproducing.items()) if len(times)>1]),
        gpu_tasks=gpu,callback_gate=dict(observed_wait_frames=callback_waiting,unknown_wait_frames=unknown,
            wait=distribution(callback_delays) if callback_delays else None,
            after_callback_to_playback=distribution(post_callback) if post_callback else None),matches=matches,
        limits=['Generate excludes prior main-thread JS/layout and hardware input.',
            'Flow IDs plus one verified backend/native serial relation associate frames; no nearest-timestamp substitution.',
            'A callback wait is attributed only with an explicit wait and its matching create/done owner.',
            'Repeated nonproducing lifecycle markers are counted separately, never substituted for produced-frame stages.',
            'GPU dependency-ready and KMS completion are not shader execution or physical pixel timestamps.'])
