"""Test the diagnostic's actual damage/pixel oracle, not a GPU simulator."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from egl_age_trial import summary

PROJECT = Path(__file__).resolve().parents[2]


class EglAgeProbeTest(unittest.TestCase):
    @staticmethod
    def receipt(mode='age', partial=124):
        return dict(mode=mode, complete=True, incremental_qualified=mode == 'age' and partial > 0,
            browser_accepted=False, kms_commits=0, frames=128, full=128-partial,
            partial=partial, mismatches=0, mmap_reads=128, gbm_reads=0,
            age_histogram=[4, 0, 124, 0, 0])

    def test_complete_front_buffer_receipt(self):
        import json
        for mode, partial in (('control', 0), ('age', 0), ('age', 124)):
            row = self.receipt(mode, partial)
            self.assertEqual(summary(json.dumps(row), mode), row)

    def test_reject_incomplete_or_falsely_promoted_receipt(self):
        import json
        for change in ({'frames': 127}, {'full': 3}, {'mismatches': 1},
                       {'mmap_reads': 127}, {'browser_accepted': True},
                       {'kms_commits': False}, {'age_histogram': [4, 0, 123, 0, 0]},
                       {'incremental_qualified': False}, {'partial': True},
                       {'full': 129, 'partial': -1, 'incremental_qualified': False}):
            row = dict(self.receipt(), **change)
            with self.subTest(change=change), self.assertRaises(AssertionError):
                summary(json.dumps(row), 'age')
        with self.assertRaises(AssertionError):
            summary(json.dumps(self.receipt()) + '\n' + json.dumps(self.receipt()), 'age')

    def test_actual_reference_and_history(self):
        with tempfile.TemporaryDirectory(prefix='pen-egl-age-') as directory:
            binary = Path(directory) / 'test'
            subprocess.run(['cc', '-std=c11', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
                str(PROJECT / 'chromium/tests/egl_age_logic_test.c'), '-o', str(binary)],
                check=True, timeout=60)
            subprocess.run([str(binary)], check=True, timeout=10,
                env=dict(os.environ, ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',
                         UBSAN_OPTIONS='halt_on_error=1'))


if __name__ == '__main__':
    unittest.main()
