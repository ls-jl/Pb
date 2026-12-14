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

from native_menu_trace import analyze_menu_trace
from test_native_frame_trace import evidence


def menu_evidence(gpu=False,tail=False):
    trace,_=evidence(gpu,tail)
    ends=[row['atomic_done_ns'] for row in trace['records']]
    prior=trace['started_ns']-1
    intervals=[b-a for a,b in zip([prior]+ends,ends)]
    def snapshot(at):
        count=sum(end<=at for end in ends)
        return dict(sampled_ns=at,last_ns=ends[count-1],commits=10+count,
            clock_errors=0,intervals_ns=intervals[:count][-128:])
    bursts=[]
    for i in range(6):
        start=250_000_000+i*1_005_000_000
        timing=dict(reverse_swipe_status=0,clock='CLOCK_MONOTONIC',
            windows_ns=[[start,start+480_000_000],[start+485_000_000,start+965_000_000]])
        bursts.append(dict(before=snapshot(start-1_000_000),after=snapshot(start+970_000_000),timing=timing))
    return trace,bursts


class MenuTraceTests(unittest.TestCase):
    def test_native_stages_and_only_physical_drag_windows_are_counted(self):
        for gpu in (False,True):
            trace,bursts=menu_evidence(gpu)
            result=analyze_menu_trace(trace,bursts,gpu)
            self.assertGreaterEqual(result['active_frames'],100)
            self.assertGreater(result['covered_burst_frames'],result['active_frames'])
            self.assertEqual(result['stages']['renderer_call']['p95_ms'],2)
            self.assertEqual(result['stages']['atomic']['p95_ms'],6)
            self.assertEqual(result['stages']['fence_callback_delay']['p95_ms'],1 if gpu else 0)
            self.assertEqual(result['stages']['between_finish_and_repaint']['p95_ms'],21)
            self.assertEqual(result['observed_client_to_present']['p95_ms'],14)
            self.assertEqual(result['tail_count'],0)

    def test_client_gap_is_not_falsely_classified_as_slow_renderer(self):
        trace,bursts=menu_evidence(True,True)
        result=analyze_menu_trace(trace,bursts,True)
        self.assertEqual(result['tail_count'],1)
        tail=result['tail_examples'][0]
        self.assertEqual(tail['interval_ms'],51)
        self.assertEqual(tail['observed_client_gap_ms'],51)
        self.assertEqual(tail['renderer_call'],2)
        self.assertEqual(tail['idle_ms'],39)

    def test_overflow_coverage_clock_or_unbounded_window_fails(self):
        original,bursts=menu_evidence()
        for change in ({'clock_errors':1},{'overwritten':1},{'gpu':True},{'incomplete':2}):
            with self.subTest(change=change),self.assertRaises(AssertionError):
                analyze_menu_trace({**original,**change},bursts,False)
        bad=copy.deepcopy(original);bad['records'].pop(80)
        with self.assertRaisesRegex(AssertionError,'coverage mismatch'):analyze_menu_trace(bad,bursts,False)
        for mutate in (
                lambda rows:rows.pop(),
                lambda rows:rows[0]['after'].update(commits=1000),
                lambda rows:rows[0]['before'].update(sampled_ns=1),
                lambda rows:rows[0]['timing']['windows_ns'][0].__setitem__(1,20_000_000_000)):
            bad=copy.deepcopy(bursts);mutate(bad)
            with self.assertRaises(AssertionError):analyze_menu_trace(original,bad,False)


if __name__=='__main__':unittest.main()
