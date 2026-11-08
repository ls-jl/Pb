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
