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
import unittest
from comparison_metrics import summary


def sample(at, ticks, birth='original'):
    return {'at': at, 'pss_kb': 2048, 'swap_pss_kb': 512,
            'system': {'MemAvailable': 100 * 1024},
            'processes': {'1': {'ticks': ticks, 'birth': birth}}}


class Metrics(unittest.TestCase):
    def test_active_window_and_one_core_units(self):
        result = summary({'samples': [sample(0, 0), sample(1, 100), sample(2, 200), sample(3, 5000)],
                          'start': {'at': 1}, 'finish': {'at': 2, 'data': {'updateFps': 30}}})
        self.assertEqual(result['cpu_one_core_percent'], 100)
        self.assertEqual(result['cpu_covered_seconds'], 1)
        self.assertEqual(result['active_median_pss_mib'], 2)
        self.assertEqual(result['peak_swap_pss_mib'], 0.5)

    def test_pid_reuse_and_short_windows(self):
        result = summary({'samples': [sample(0, 500), sample(1, 50, 'new')]})
        self.assertEqual(result['cpu_one_core_percent'], 0)
        self.assertIsNone(summary({'samples': [sample(0, 0)]})['cpu_one_core_percent'])
        self.assertEqual(summary({'samples': []}), {})


if __name__ == '__main__':
    unittest.main()
