"""Joint production calibration, OPP owner and physical controller tests."""
import os
from pathlib import Path
import resource
import subprocess
import tempfile
import unittest

HERE = Path(__file__).parent


class OPPPolicyTests(unittest.TestCase):
    def test_joint_actual_policy_and_controller(self):
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        with tempfile.TemporaryDirectory(prefix='pen-gpu-opps-') as temporary:
            root = Path(temporary)
            for name in ('clk.h', 'of_clk.h', 'device.h', 'err.h', 'errno.h', 'kernel.h',
                         'list.h', 'module.h', 'mutex.h', 'of.h', 'slab.h', 'string.h',
                         'regulator/consumer.h', 'nvmem-consumer.h', 'pm_opp.h', 'thermal.h'):
                path = root / 'linux' / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text('#include "gpu_opps_boundary.h"\n')
            binary = root / 'opps'
            subprocess.run(['cc', '-std=gnu11', '-Wall', '-Wextra', '-Werror', '-O0', '-g',
                            '-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-fno-pie', '-no-pie',
                            '-pthread', '-I'+str(root), '-I'+str(HERE/'fixtures'),
                            str(HERE/'gpu_opps_test.c'), '-o', str(binary)], check=True, timeout=30)
            for case in ('normal', 'y02', 'foreign-bound', 'existing-empty', 'shared', 'unsupported',
                         'missing-table', 'missing-cell', 'read-cell', 'short-cell', 'pvtm-zero',
                         'selector-malformed', 'mbist-raise', 'mbist-invalid', 'otp-delta', 'otp-saturate',
                         'otp-length', 'bad-temperature', 'bad-voltage', 'duplicate-frequency',
                         'creation-fails', 'add-fails', 'count-mismatch', 'original-mismatch',
                         'adjust-fails', 'too-many', 'empty', 'borrowed', 'borrowed-disabled',
                         'reentrant', 'temperature-adjust-fails', 'hot-limit', 'low-hot-limit', 'temperature-table',
                         'catalogue-mismatch', 'invalid-temperature', 'prepared-temperature',
                         'thermal-ceiling', 'thermal-ceiling-reentrant',
                         'abort', 'abort-invalid-error', 'abort-with-domain'):
                with self.subTest(case=case):
                    done = subprocess.run([str(binary),case], text=True, capture_output=True, timeout=10,
                        env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',
                                 UBSAN_OPTIONS='halt_on_error=1'))
                    self.assertEqual(done.returncode, 0, done.stderr)
                    self.assertEqual(done.stderr, '')


if __name__ == '__main__':
    unittest.main()
