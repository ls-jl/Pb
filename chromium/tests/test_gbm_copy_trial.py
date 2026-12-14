#!/usr/bin/env python3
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
import json
import unittest

from gbm_copy_trial import summarize


def fixture():
    rows = []
    for i in range(16):
        width, height = ((64, 64), (960, 266), (266, 960), (568, 1210))[i // 4]
        rows.append(dict(kind='gbm_worker_pattern', sequence=i+1, width=width, height=height, target_allocator='gbm-linear',
            source_pitch=(width*4+63)//64*64, target_pitch=(width*4+63)//64*64,
            transparent=bool(i % 2), linear=True, target_equal=True, worker_mali_absent=True,
            copy_ipc_ns=1000, target_map_sync_verify_ns=2000, target_alpha_scan_ns=1000))
    rows.append(dict(kind='gbm_worker_complete', patterns=16, target_allocator='gbm-linear', source_unchanged=True,
        worker_exit_confirmed=True, drm_commit=False, hardware_browser_accepted=False))
    return rows


def output(rows):
    return 'driver diagnostic\n' + '\n'.join(json.dumps(row, separators=(',', ':')) for row in rows)


class GbmCopyTrialTests(unittest.TestCase):
    def test_complete_patterns(self):
        self.assertEqual(len(summarize(output(fixture()))), 16)

    def test_incomplete_or_duplicate_terminal(self):
        for rows in (fixture()[:-1], fixture() + fixture()[-1:], fixture()[1:]):
            with self.assertRaises(AssertionError):
                summarize(output(rows))

    def test_bad_pixel_scope_layout_sequence_or_timing(self):
        mutations = {'target_equal': False, 'worker_mali_absent': False, 'linear': False,
            'sequence': 8, 'width': 960, 'source_pitch': 15, 'target_pitch': True,
            'copy_ipc_ns': 0, 'target_map_sync_verify_ns': True,
            'target_alpha_scan_ns': 3000, 'transparent': 0}
        for key, value in mutations.items():
            rows = copy.deepcopy(fixture())
            rows[0][key] = value
            with self.subTest(key=key), self.assertRaises(AssertionError):
                summarize(output(rows))

    def test_no_probe_to_browser_promotion(self):
        for key in ('drm_commit', 'hardware_browser_accepted'):
            rows = fixture()
            rows[-1][key] = True
            with self.assertRaises(AssertionError):
                summarize(output(rows))

    def test_terminal_flags_must_be_boolean(self):
        rows = fixture()
        rows[-1]['worker_exit_confirmed'] = 1
        with self.assertRaises(AssertionError):
            summarize(output(rows))

    def test_allocator_must_match_requested_route(self):
        rows = fixture()
        with self.assertRaises(AssertionError):
            summarize(output(rows), 'cached-gem')
        for row in rows:
            row['target_allocator'] = 'cached-gem'
        self.assertEqual(len(summarize(output(rows), 'cached-gem')), 16)
        rows[7]['target_allocator'] = 'gbm-linear'
        with self.assertRaises(AssertionError):
            summarize(output(rows), 'cached-gem')

    def test_production_visibility_requires_ended_read_lease(self):
        rows = fixture()
        for row in rows:
            row['target_allocator'] = 'dma-heap'
            row['kind'] = row['kind'].replace('gbm_', 'visibility_')
        for row in rows[:-1]:
            row.pop('target_map_sync_verify_ns')
            row.update(target_verify_ns=2000, read_lease_ended=True)
        self.assertEqual(len(summarize(output(rows), 'dma-heap', 'visibility')), 16)
        rows[4]['read_lease_ended'] = False
        with self.assertRaises(AssertionError):
            summarize(output(rows), 'dma-heap', 'visibility')


if __name__ == '__main__':
    unittest.main()
