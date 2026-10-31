"""Run actual owner-only probe and release with production owner under sanitizers."""
import hashlib
import os
from pathlib import Path
import resource
import subprocess
import tempfile
import unittest

from test_g17_opp_power import function
from test_gpu_supply_owner import HEADERS, HELPER


class OwnerProbeTests(unittest.TestCase):
    def test_production_readonly_owner_success_failure_and_repeated_close(self):
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        source = HELPER / 'pen_gpu_probe.c'
        original = source.read_bytes()
        defaults = [line for line in original.decode().splitlines() if line.startswith('static bool owner_only')]
        self.assertEqual(len(defaults), 1)
        bodies = [function(original.decode(), definition) for definition in (
            'static int pen_gpu_probe_owner(', 'static int pen_gpu_probe_release(')]
        with tempfile.TemporaryDirectory(prefix='pen-owner-probe-') as temporary:
            root = Path(temporary)
            for name in (*HEADERS, 'kref.h', 'ktime.h', 'delay.h', 'regulator/driver.h', 'regulator/machine.h'):
                path = root / 'linux' / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text('#include "gpu_supply_proxy_boundary.h"\n')
            (root / 'gpu_owner_probe.inc').write_text('\n'.join(defaults + bodies))
            binary = root / 'probe'
            subprocess.run(['cc', '-std=gnu11', '-Wall', '-Wextra', '-Werror', '-O0', '-g',
                            '-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-fno-pie',
                            '-no-pie', '-pthread', '-I'+str(root), '-I'+str(HELPER),
                            '-I'+str(Path(__file__).parent/'fixtures'),
                            str(Path(__file__).with_name('gpu_owner_probe_test.c')), '-o', str(binary)],
                           check=True, timeout=30)
            for case in ('normal', 'read-failed', 'lookup-failed', 'allocation-failed',
                         'module-going', 'zero-voltage', 'repeated', 'platform-borrow'):
                with self.subTest(case=case):
                    done = subprocess.run([str(binary), case], text=True, capture_output=True, timeout=10,
                                          env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',
                                                   UBSAN_OPTIONS='halt_on_error=1'))
                    self.assertEqual(done.returncode, 0, done.stderr)
                    self.assertEqual(done.stderr, '')
        self.assertEqual(hashlib.sha256(source.read_bytes()).digest(), hashlib.sha256(original).digest())


if __name__ == '__main__':
    unittest.main()
