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
import copy
import unittest

from native_pipeline_timing import analyze_pipeline, analyze_dispatch_tasks, analyze_fence_handoffs, GENERATE, AGGREGATE, RECORD, POST, FINISH
from analyze_pipeline_trace import diagnostic_trials


class PipelineTimingTests(unittest.TestCase):
    def test_explicit_diagnostic_rounds_never_accept_missing_or_reordered_repeats(self):
        def modes(rounds):return [{'mode':'rotate90'},{'mode':'native','performance_checks':[{'round':r} for r in rounds]}]
        for rounds in ([0],[0,1,2]):
            self.assertEqual(diagnostic_trials(modes(rounds),len(rounds)),[{'round':r} for r in rounds])
        for rounds,count in (([0],3),([0,1,2],1),([1],1),([0,0,2],3),([0,2,1],3),
                ([0,1],3),([False],1),([0],True),([0],2)):
            with self.subTest(rounds=rounds,count=count),self.assertRaises(AssertionError):
                diagnostic_trials(modes(rounds),count)
        for value in ([],[{'mode':'native','performance_checks':[]},{'mode':'native','performance_checks':[]}],
                [{'mode':'rotate90','performance_checks':[{'round':0}]}]):
            with self.subTest(modes=value),self.assertRaises(AssertionError):diagnostic_trials(value,1)

    def fence_data(self):
        frame=dict(display='-42',backend=100,gpu_upid=2,gpu_post_submit_ns=10,record_ns=110)
        events=[dict(name=name,display='-42',frame=100,ts=ts,dur=0,cpu=0,upid=2) for name,ts in
            (('Pen.WaylandFenceQueued',20),('Pen.WaylandFenceReply',80),('Pen.WaylandCommitSend',90))]
        events.extend([dict(name='Pen.WaylandFenceWait',display='-42',frame=100,ts=30,dur=40,cpu=5,upid=2,fences=1),
            dict(name='Pen.WaylandCommitReceive',display='-42',frame=100,ts=100,dur=0,cpu=0,upid=1)])
        return events,[frame]

    def test_fence_handoff_has_exact_frame_and_process_ownership(self):
        result=analyze_fence_handoffs(*self.fence_data(),1)
        self.assertEqual(result['frames'],1);self.assertEqual(result['wait_frames'],1)
        for key,expected in (('worker_queue',10),('fence_wait_wall',40),('fence_wait_cpu',5),
                ('reply_queue',10),('reply_to_send',10),('send_to_receive',10),('receive_to_record',10)):
            self.assertEqual(result['stages'][key]['p95_ms'],expected/1e6)
        self.assertEqual(result['zero_fence_wait_frames'],0)
        events,frames=self.fence_data();events=[event for event in events if 'Fence' not in event['name']]
        with self.assertRaises(AssertionError):analyze_fence_handoffs(events,frames,1)
        events.append(dict(name='Pen.WaylandFenceDirect',display='-42',frame=100,ts=20,dur=0,cpu=0,upid=2))
        result=analyze_fence_handoffs(events,frames,1)
        self.assertEqual(result['wait_frames'],0);self.assertIsNone(result['stages']['worker_queue'])
        self.assertEqual(result['stages']['send_to_receive']['p95_ms'],10/1e6)

    def test_fence_handoff_refuses_partial_waits_wrong_ids_processes_and_reversed_time(self):
        original=self.fence_data();cases=[]
        for index in range(len(original[0])):
            value=copy.deepcopy(original);value[0].pop(index);cases.append(value)
        for index,key,value in ((0,'frame',99),(1,'upid',3),(2,'ts',115),(3,'dur',-1),
                (3,'fences',-1),(4,'upid',2),(4,'display','-43')):
            data=copy.deepcopy(original);data[0][index][key]=value;cases.append(data)
        data=copy.deepcopy(original);data[0].append(data[0][0]);cases.append(data)
        for values in cases:
            with self.subTest(values=values),self.assertRaises(AssertionError):analyze_fence_handoffs(*values,1)

    def test_unusable_cpu_samples_do_not_fabricate_cpu_time_or_drop_wall_frames(self):
        for cpu,key in ((None,'fence_cpu_missing_frames'),(99,'fence_cpu_inconsistent_frames'),
                (-1,'fence_cpu_inconsistent_frames')):
            events,frames=self.fence_data();events[3]['cpu']=cpu
            result=analyze_fence_handoffs(events,frames,1)
            self.assertEqual(result[key],1)
            self.assertIsNone(result['stages']['fence_wait_cpu'])
            self.assertEqual(result['frames'],1)
            self.assertEqual(result['stages']['fence_wait_wall']['samples'],1)
            self.assertEqual(result['stages']['fence_wait_wall']['p95_ms'],40/1e6)

    def test_dispatch_clips_and_unions_nested_tasks_without_claiming_cpu_or_idle(self):
        span=dict(display='frame',gpu_upid=1,host_upid=2,track=3,post=10,post_end=20,host_begin=100,record=110,host_end=120)
        tasks=[dict(track=3,start=5,end=30),dict(track=3,start=25,end=45),dict(track=3,start=60,end=150),
            dict(track=99,start=1,end=200)]
        result=analyze_dispatch_tasks([span],['frame'],tasks)
        self.assertEqual(result['frames'],1)
        self.assertEqual(result['stages']['observed_browser_task_overlap']['max_ms'],65/1e6)
        self.assertEqual(result['stages']['unaccounted_handoff']['max_ms'],15/1e6)
        overlap=dict(span,post_end=105)
        result=analyze_dispatch_tasks([overlap],['frame'],tasks)
        self.assertEqual(result['overlapping_gpu_host_scopes'],1)
        self.assertEqual(result['stages']['handoff_signed']['max_ms'],-5/1e6)
        self.assertEqual(result['stages']['unaccounted_handoff']['max_ms'],0)

    def test_dispatch_rejects_missing_duplicate_invalid_and_same_process_scopes(self):
        span=dict(display='frame',gpu_upid=1,host_upid=2,track=3,post=10,post_end=20,host_begin=100,record=110,host_end=120)
        for spans,selected,tasks in (([],['frame'],[]),([span,span],['frame'],[]),([span],['frame','frame'],[]),
                ([dict(span,host_upid=1)],['frame'],[]),([dict(span,record=99)],['frame'],[]),
                ([span],['frame'],[dict(track=3,start=50,end=40)])):
            with self.subTest(spans=spans),self.assertRaises(AssertionError):analyze_dispatch_tasks(spans,selected,tasks)

    def data(self):
        graphics=[];records=[];tasks=[];callbacks=[]
        for index in range(3):
            base=1_000_000_000+index*20_000_000;display=str(index);surface='s'+display
            for name,offset in ((GENERATE,0),('STEP_SUBMIT_COMPOSITOR_FRAME',1),('STEP_RECEIVE_COMPOSITOR_FRAME',2)):
                graphics.append(dict(surface=surface,step=name,ts=base+offset*1_000_000))
            for name,offset in (('STEP_DRAW_AND_SWAP',3),(AGGREGATE,3.5),('STEP_SEND_BUFFER_SWAP',4),
                    ('STEP_BUFFER_SWAP_POST_SUBMIT',5),(RECORD,6),(POST,9),(FINISH,13)):
                graphics.append(dict(display=display,backend=100+index,step=name,ts=base+int(offset*1_000_000),
                    upid=2,aggregated=[surface] if name==AGGREGATE else []))
            records.append(dict(serial=index+1,client_serial=index+1,client_ns=base+10_000_000,atomic_done_ns=base+12_000_000))
            tasks.append(dict(swap_trace_id=display,posted_ns=base+3_000_000,ready_ns=base+4_000_000,
                started_ns=base+4_200_000,swap_start_ns=base+4_500_000))
            for name,offset in (('CreateFrameCallback',-10.5),('WaitForFrameCallback',7),('HandleFrameCallback',8)):
                callbacks.append(dict(name=name,ts=base+int(offset*1_000_000),upid=2,owner=99+index))
        return graphics,records,tasks,callbacks

    def test_production_join_requires_consistent_ids_and_callback_owners(self):
        result=analyze_pipeline(*self.data())
        self.assertEqual(result['frames'],3);self.assertEqual(result['serial_offset'],99)
        self.assertEqual(result['stages']['generate_to_kms']['p95_ms'],12)
        self.assertEqual(result['stages']['record_to_playback']['p95_ms'],3)
        self.assertEqual(result['callback_gate']['observed_wait_frames'],3)
        self.assertEqual(result['callback_gate']['unknown_wait_frames'],0)
        self.assertEqual(result['callback_gate']['wait']['p95_ms'],1)
        self.assertEqual(result['gpu_tasks']['frames'],3)

    def test_nonproducing_lifecycle_repeats_are_counted_not_used_as_frame_stages(self):
        data=self.data();baseline=analyze_pipeline(*copy.deepcopy(data))
        steps=('STEP_DID_NOT_PRODUCE_COMPOSITOR_FRAME','STEP_DID_NOT_PRODUCE_FRAME')
        for surface in ('s0','not-drawn'):
            for step in steps:
                for timestamp in (1_000_001_000,1_000_002_000):
                    data[0].append(dict(surface=surface,step=step,ts=timestamp,upid=2))
        result=analyze_pipeline(*data)
        for key in ('frames','serial_offset','stages','gpu_tasks','callback_gate','matches'):
            self.assertEqual(result[key],baseline[key])
        census=result['nonproducing_lifecycle']
        self.assertEqual(census['events'],8)
        self.assertEqual(census['by_step'],dict.fromkeys(steps,4))
        self.assertEqual(len(census['repeated_id_steps']),4)
        for row in census['repeated_id_steps']:
            self.assertEqual(row['count'],2)
            self.assertEqual(row['timestamps_ns'],[1_000_001_000,1_000_002_000])

    def test_nonproducing_lifecycle_cannot_replace_production_or_hide_duplicates(self):
        cases=[]
        for missing in (GENERATE,'STEP_SUBMIT_COMPOSITOR_FRAME','STEP_RECEIVE_COMPOSITOR_FRAME',
                AGGREGATE,'STEP_DRAW_AND_SWAP','STEP_SEND_BUFFER_SWAP','STEP_BUFFER_SWAP_POST_SUBMIT',
                RECORD,POST,FINISH):
            data=self.data()
            event=next(e for e in data[0] if e['step']==missing)
            data[0].remove(event)
            data[0].extend([dict(surface='s0',step='STEP_DID_NOT_PRODUCE_FRAME',ts=1_000_000_001,upid=2)]*2)
            cases.append(data)
        for step in (GENERATE,'STEP_SUBMIT_COMPOSITOR_FRAME','STEP_RECEIVE_COMPOSITOR_FRAME',AGGREGATE,
                'STEP_DRAW_AND_SWAP','STEP_SEND_BUFFER_SWAP','STEP_BUFFER_SWAP_POST_SUBMIT',RECORD,POST,FINISH):
            data=self.data();data[0].append(next(e for e in data[0] if e['step']==step));cases.append(data)
        for data in cases:
            with self.subTest(events=len(data[0])),self.assertRaises((AssertionError,KeyError)):
                analyze_pipeline(*data)

    def test_nonproducing_lifecycle_requires_its_source_domain_and_real_timestamp(self):
        original=dict(surface='s0',step='STEP_DID_NOT_PRODUCE_FRAME',ts=1_000_000_001,upid=2)
        for override in ({'surface':None},{'display':'0'},{'ts':0},{'ts':True},{'ts':1.5}):
            data=self.data();data[0].append(dict(original,**override))
            with self.subTest(override=override),self.assertRaises(AssertionError):analyze_pipeline(*data)

    def test_unproven_callback_wait_is_reported_not_filled_with_frame_time(self):
        graphics,records,tasks,callbacks=self.data();callbacks.pop(0)
        result=analyze_pipeline(graphics,records,tasks,callbacks)
        self.assertEqual(result['callback_gate']['unknown_wait_frames'],1)
        self.assertIsNone(result['matches'][0]['verified_callback_wait_ms'])
        self.assertEqual(result['callback_gate']['wait']['samples'],2)

    def test_wrong_process_callbacks_do_not_claim_ownership(self):
        data=self.data();data[3].append(dict(name='HandleFrameCallback',ts=1_001_000_000,upid=99,owner=99))
        result=analyze_pipeline(*data)
        self.assertEqual(result['callback_gate']['wait']['p95_ms'],1)

    def test_duplicate_ambiguous_missing_and_nonchronological_records_fail(self):
        original=self.data();cases=[]
        values=copy.deepcopy(original);values[0].append(values[0][0]);cases.append(values)
        values=copy.deepcopy(original);values[1][1]['client_serial']=99;cases.append(values)
        values=copy.deepcopy(original);values[2].pop();cases.append(values)
        values=copy.deepcopy(original);values[3].append(values[3][0]);cases.append(values)
        values=copy.deepcopy(original);values[3][2]['ts']=1_100_000_000;cases.append(values)
        values=copy.deepcopy(original)
        next(event for event in values[0] if event['step']==RECORD)['upid']=None;cases.append(values)
        values=copy.deepcopy(original)
        next(event for event in values[0] if event['step']==AGGREGATE)['aggregated']=['s0','s1'];cases.append(values)
        for values in cases:
            with self.subTest(keys=values[0][0].keys()),self.assertRaises(AssertionError):analyze_pipeline(*values)


if __name__=='__main__':unittest.main()
