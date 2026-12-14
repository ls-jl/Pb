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
from concurrent.futures import Future, ThreadPoolExecutor
import threading
import unittest

from poki_memory_edge import ActiveMemoryEdge


OWNER = dict(session='session', context='original')


def observation(begin, end=None, **values):
    return dict(owner=OWNER, begin=begin, end=begin if end is None else end,
                visible=True, tutorial_active=False, running=True, **values)


class Executor:
    def __init__(self):
        self.future = Future()
        self.calls = 0

    def submit(self, function):
        self.calls += 1
        return self.future


def completed(executor, **values):
    job = dict(begin=10.1, end=11.4, sample=dict(at=10.75, sampling_interval=[10.2, 11.3]))
    job.update(values)
    executor.future.set_result(job)


class MemoryEdgeTests(unittest.TestCase):
    def test_poll_never_waits_and_needs_a_scene_started_after_the_job(self):
        worker=Executor();edge=ActiveMemoryEdge(worker, lambda:None, OWNER)
        self.assertEqual(edge.start(observation(10))['status'], 'pending')
        for at in (10.2, 10.4, 10.6):
            self.assertEqual(edge.poll(observation(at))['status'], 'pending')
        self.assertEqual(worker.calls, 1)
        completed(worker)
        self.assertEqual(edge.poll(observation(11.2, 11.5))['status'], 'pending')
        result=edge.poll(observation(11.6, 11.7))
        self.assertEqual(result['status'], 'complete')
        self.assertEqual(result['job']['sample']['at'], 10.75)
        late=observation(12);late['owner']={'session':'other'}
        self.assertEqual(edge.poll(late),result)

    def test_real_worker_cannot_block_control_and_late_cancel_cannot_accept(self):
        entered=threading.Event();release=threading.Event();caller=threading.get_ident()
        times=iter((10.1, 11.4))
        def sample():
            self.assertNotEqual(threading.get_ident(), caller)
            entered.set()
            if not release.wait(2):raise RuntimeError('Fixture release lost')
            return dict(at=10.7, sampling_interval=[10.2, 11.3])
        with ThreadPoolExecutor(max_workers=1) as worker:
            edge=ActiveMemoryEdge(worker, sample, OWNER, clock=lambda:next(times))
            edge.start(observation(10))
            try:
                self.assertTrue(entered.wait(1))
                self.assertEqual(edge.poll(observation(10.4))['status'], 'pending')
                edge.cancel()
            finally:
                release.set()
            self.assertEqual(edge.drain()['reason'], 'cancelled')
            self.assertEqual(edge.poll(observation(11.6))['status'], 'rejected')

    def test_phase_owner_clock_and_sampling_faults_are_not_game_memory(self):
        for fault in ('phase','owner','clock','gap','reused','interval','slow','stale','initial_stale','exception'):
            worker=Executor();edge=ActiveMemoryEdge(worker, lambda:None, OWNER)
            edge.start(observation(10));after=observation(11.6)
            if fault=='phase':after['running']=False
            if fault=='owner':after['owner']=dict(session='other',context='original')
            if fault=='clock':after['begin']=float('nan')
            if fault=='gap':after['begin']=after['end']=15
            if fault=='stale':after['begin']=after['end']=12.8
            if fault=='exception':worker.future.set_exception(RuntimeError('private body'))
            elif fault=='reused':completed(worker,sample=dict(at=10.7,sampling_interval=[10.2,11.3],precontrol_record_reused=True))
            elif fault=='interval':completed(worker,sample=dict(at=10.7,sampling_interval=[9,11.3]))
            elif fault=='slow':completed(worker,end=14)
            elif fault=='initial_stale':completed(worker,begin=12.1,end=12.2,
                sample=dict(at=12.15,sampling_interval=[12.11,12.19]))
            else:completed(worker)
            with self.subTest(fault=fault):
                row=edge.poll(after);self.assertEqual(row['status'],'rejected')
                self.assertNotIn('private body',str(row))

    def test_invalid_initial_phase_never_submits_or_retries(self):
        worker=Executor();edge=ActiveMemoryEdge(worker, lambda:None, OWNER)
        initial=observation(10);initial['visible']=False
        self.assertEqual(edge.start(initial)['reason'], 'phase_changed')
        self.assertEqual(worker.calls, 0)
        with self.assertRaises(RuntimeError):edge.start(observation(11))
        invalid=ActiveMemoryEdge(worker, lambda:None, OWNER)
        self.assertEqual(invalid.start(None)['reason'],'invalid_observation')
        with self.assertRaises(RuntimeError):invalid.start(observation(11))

    def test_intermediate_phase_loss_is_sticky_even_if_normal_returns(self):
        worker=Executor();edge=ActiveMemoryEdge(worker, lambda:None, OWNER)
        edge.start(observation(10));bad=observation(10.4);bad['tutorial_active']=True
        self.assertEqual(edge.poll(bad)['status'],'rejected')
        completed(worker)
        self.assertEqual(edge.poll(observation(11.6))['reason'],'phase_changed')

    def test_join_bound_cannot_become_an_unbounded_wait(self):
        edge=ActiveMemoryEdge(Executor(),lambda:None,OWNER)
        for timeout in (None,True,0,5,float('inf'),float('nan')):
            with self.subTest(timeout=timeout),self.assertRaises(ValueError):edge.drain(timeout)


if __name__=='__main__':unittest.main()
