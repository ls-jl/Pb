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
import struct
import unittest

from watch_game_resources import clock_from_auxv, cpu_rates


class MonitorTests(unittest.TestCase):
    def test_single_core_denominator_and_pid_reuse(self):
        before = {'1': dict(birth='100', ticks=100), '2': dict(birth='101', ticks=300)}
        after = {'1': dict(birth='100', ticks=600), '2': dict(birth='102', ticks=10000)}
        self.assertEqual(cpu_rates(after, before, 100, 5), {'1': 100})

    def test_missing_regressed_or_stale_not_zero_cpu(self):
        row = {'1': dict(birth='100', ticks=100)}
        self.assertEqual(cpu_rates(row, None, 100, 5), {})
        self.assertEqual(cpu_rates(row, row, 100, 0), {})
        self.assertEqual(cpu_rates(row, row, 100, 31), {})
        self.assertEqual(cpu_rates({'1': dict(birth='100', ticks=1)}, row, 100, 5), {})

    def test_actual_auxv_clock_not_fixed_hundred(self):
        self.assertEqual(clock_from_auxv(struct.pack('<QQQQ', 17, 250, 0, 0)), 250)
        for raw in (b'', b'x', struct.pack('<QQ', 0, 0), struct.pack('<QQ', 17, 0),
                    struct.pack('<QQQQ', 17, 100, 17, 100)):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                clock_from_auxv(raw)


if __name__ == '__main__':
    unittest.main()
