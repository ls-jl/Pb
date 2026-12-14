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

from native_swap_backpressure import analyze_swap_backpressure, SEND, FINISH, ACK, DRAW, RECEIVE, AGGREGATE


class SwapBackpressureTests(unittest.TestCase):
    def data(self):
        scale = 1000000
        graphics = []
        def event(identity, step, ts, utid=10, **extra):
            graphics.append(dict(display=identity, surface=None, step=step, ts=ts * scale,
                                 upid=2, utid=utid, **extra))
        for identity, first, finish, ack in (('previous', 10, 27, 30), ('current', 45, 58, 60)):
            for step, ts, thread in ((SEND, first, 10), (FINISH, finish, 11), (ACK, ack, 10)):
                event(identity, step, ts, thread)
        graphics.append(dict(surface='surface', display=None, step=RECEIVE, ts=20 * scale, upid=2, utid=10))
        event('current', DRAW, 40)
        event('current', AGGREGATE, 41, aggregated=['surface'])
        matches = [dict(display='current', native_serial=7, kms_ns=55 * scale)]
        throttles = [dict(ts=ts * scale, upid=2, utid=10, pending=1, cap=1) for ts in (22, 28, 62)]
        return graphics, matches, throttles

    def test_exact_ack_and_temporal_overlap_are_separate_and_signed(self):
        result = analyze_swap_backpressure(*self.data())
        row = result['rows'][0]
        self.assertEqual(row['receive_to_draw_ms'], 20)
        self.assertEqual(row['prior_swap_overlap_ms'], 10)
        self.assertEqual(row['outside_observed_swap_ms'], 10)
        self.assertEqual(row['last_prior_ack_to_draw_ms'], 10)
        self.assertEqual(row['throttle_checks'], 2)
        self.assertEqual(row['prior_display_ids'], ['previous'])
        self.assertEqual(row['send_to_gpu_finish_ms'], 13)
        self.assertEqual(row['gpu_finish_to_ack_ms'], 2)
        self.assertEqual(row['ack_to_kms_signed_ms'], -5)
        self.assertEqual(result['observed_caps'], [1])
        self.assertFalse(result['performance_accepted'])

    def test_overlapping_swaps_union_without_double_counting_or_invented_tail(self):
        graphics, matches, throttles = self.data()
        for step, ts, utid in ((SEND, 25, 10), (FINISH, 45, 11), (ACK, 50, 10)):
            graphics.append(dict(display='another', surface=None, step=step, ts=ts * 1000000, upid=2, utid=utid))
        result = analyze_swap_backpressure(graphics, matches, throttles)
        row = result['rows'][0]
        self.assertEqual(row['prior_swap_overlap_ms'], 20)
        self.assertEqual(row['outside_observed_swap_ms'], 0)
        self.assertEqual(row['prior_still_pending_at_draw'], 1)
        self.assertIsNone(row['last_prior_ack_to_draw_ms'])

    def test_other_process_thread_and_partial_boundary_are_not_assigned(self):
        graphics, matches, throttles = self.data()
        for event in graphics:
            if event.get('display') == 'previous':
                event['upid'] = 99
        graphics.append(dict(display='boundary', surface=None, step=SEND, ts=1, upid=2, utid=10))
        throttles.append(dict(ts=23000000, upid=2, utid=99, pending=3, cap=2))
        result = analyze_swap_backpressure(graphics, matches, throttles)
        row = result['rows'][0]
        self.assertEqual(row['prior_swap_overlap_ms'], 0)
        self.assertEqual(row['throttle_checks'], 2)
        self.assertEqual(result['partial_display_ids'], ['boundary'])
        self.assertEqual(result['observed_caps'], [1, 2])

    def test_missing_duplicate_reversed_and_wrong_owner_fail_closed(self):
        original = self.data()
        cases = []
        for index in (3, 4, 5, 6, 7, 8):
            data = copy.deepcopy(original)
            data[0].pop(index)
            cases.append(data)
        for index, key, value in ((0, 'ts', True), (3, 'upid', 99), (5, 'utid', 11),
                                  (4, 'ts', 61000000), (6, 'utid', 99), (7, 'ts', 46000000)):
            data = copy.deepcopy(original)
            data[0][index][key] = value
            cases.append(data)
        data = copy.deepcopy(original)
        data[0].append(data[0][3])
        cases.append(data)
        data = copy.deepcopy(original)
        data[1].append(data[1][0])
        cases.append(data)
        data = copy.deepcopy(original)
        data[2][0]['pending'] = 0
        cases.append(data)
        data = copy.deepcopy(original)
        data[0][8]['aggregated'] = ['surface', 'surface']
        cases.append(data)
        for data in cases:
            with self.subTest(data=data), self.assertRaises((AssertionError, KeyError)):
                analyze_swap_backpressure(*data)


if __name__ == '__main__':
    unittest.main()
