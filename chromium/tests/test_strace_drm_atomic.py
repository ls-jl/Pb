"""Run the real bounded decoder; no strace download or device is needed."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest


class AtomicDecoder(unittest.TestCase):
    def test_bounds_read_failures_and_read_only_semantics(self):
        project = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory(prefix='pb-atomic-decoder-') as temporary:
            binary = Path(temporary) / 'decoder'
            subprocess.run([
                'cc', '-std=c11', '-Wall', '-Wextra', '-Werror',
                '-fsanitize=address,undefined', '-fno-omit-frame-pointer',
                '-fno-pie', '-no-pie',
                str(project / 'chromium/tests/strace_drm_atomic_test.c'),
                '-o', str(binary),
            ], check=True, timeout=30)
            subprocess.run([str(binary)], check=True, timeout=10, env=dict(
                os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',
                UBSAN_OPTIONS='halt_on_error=1'))


if __name__ == '__main__':
    unittest.main()
