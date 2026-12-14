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
"""Reject incomplete or misleading timing evidence, not hardware acceptance."""
import copy
import unittest
from native_frame_trace import analyze_trace


def evidence(gpu=False,tail=False):
    records=[];start=100_000_000
    for index in range(200):
        now=start+100_000_000+index*33_000_000+(18_000_000 if tail and index>=100 else 0)
        records.append({'serial':index+1,'client_serial':index+1,'client_ns':now-3_000_000,
            'repaint_ns':now,'render_done_ns':now+2_000_000,
            'fence_armed_ns':now+(3_000_000 if gpu else 2_000_000),
            'fence_ready_ns':now+(4_000_000 if gpu else 2_000_000),
            'atomic_begin_ns':now+5_000_000,'atomic_done_ns':now+11_000_000,
            'finish_ns':now+12_000_000,'target_ns':now-200_000})
    trace={'version':1,'capacity':1024,'gpu':gpu,'overwritten':0,'clock_errors':0,'incomplete':0,
        'started_ns':start,'stopped_ns':records[-1]['finish_ns']+10,'records':records}
    snapshots=[{'commits':index+1,'sampled_ns':records[index]['atomic_done_ns']} for index in (10,80,150)]
    return trace,snapshots


class FrameTiming(unittest.TestCase):
    def test_complete_active_window_and_real_stage_durations(self):
        for gpu in (False,True):
            trace,snapshots=evidence(gpu)
            result=analyze_trace(trace,snapshots,gpu)
            self.assertEqual(result['frames'],140)
            self.assertEqual(result['stages']['renderer_call']['p95_ms'],2)
            self.assertEqual(result['stages']['atomic']['p95_ms'],6)
            self.assertEqual(result['stages']['fence_callback_delay']['p95_ms'],1 if gpu else 0)
            self.assertEqual(result['observed_client_to_present']['p95_ms'],14)
            self.assertEqual(result['tail_count'],0)
        trace,snapshots=evidence(tail=True)
        result=analyze_trace(trace,snapshots,False)
        self.assertEqual(result['tail_count'],1)
        self.assertEqual(result['tail_examples'][0]['observed_client_gap_ms'],51)
        self.assertEqual(result['tail_examples'][0]['interval_ms'],51)
        self.assertEqual(result['tail_examples'][0]['renderer_ms'],2)

    def test_retained_client_content_is_not_claimed_as_a_new_submission(self):
        trace,snapshots=evidence()
        for key in ('client_serial','client_ns'):trace['records'][100][key]=trace['records'][99][key]
        result=analyze_trace(trace,snapshots,False)
        self.assertEqual(result['repeated_client_frames'],1)
        self.assertEqual(result['unpresented_commit_serials'],1)
        self.assertEqual(result['observed_client_to_present']['samples'],139)

    def test_overflow_clock_mode_or_missing_history_fail(self):
        trace,snapshots=evidence()
        for change in ({'overwritten':1},{'clock_errors':1},{'gpu':True},{'capacity':2048},{'incomplete':-1},{'incomplete':2}):
            with self.subTest(change=change),self.assertRaises(AssertionError):analyze_trace({**trace,**change},snapshots,False)
        missing=copy.deepcopy(trace);missing['records'].pop(100)
        with self.assertRaisesRegex(AssertionError,'complete measured KMS'):analyze_trace(missing,snapshots,False)
        with self.assertRaisesRegex(AssertionError,'history before active'):
            analyze_trace({**trace,'records':trace['records'][11:]},snapshots,False)
        wrong=copy.deepcopy(snapshots);wrong[-1]['commits']+=1
        with self.assertRaises(AssertionError):analyze_trace(trace,wrong,False)

    def test_bad_order_no_root_commits_and_cpu_fence_wait_are_rejected(self):
        for key,value in (('render_done_ns',0),('client_ns',10**15),('finish_ns',10**15),('serial',1),('fence_ready_ns',10**15)):
            trace,snapshots=evidence();trace['records'][100][key]=value
            with self.subTest(key=key),self.assertRaises(AssertionError):analyze_trace(trace,snapshots,False)
        trace,snapshots=evidence()
        for row in trace['records']:row['client_serial']=row['client_ns']=0
        with self.assertRaisesRegex(AssertionError,'No root-sized client'):analyze_trace(trace,snapshots,False)


if __name__=='__main__':unittest.main()
