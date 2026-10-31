"""Exercise the actual bounded metadata helper, not a synchronization model."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

PROJECT = Path(__file__).resolve().parents[2]


class SourceSyncTrace(unittest.TestCase):
    def test_actual_helper_with_real_fd_and_injected_ioctl_results(self):
        with tempfile.TemporaryDirectory() as directory:
            for mocked in (False, True):
                target = Path(directory) / ('mocked' if mocked else 'real')
                command = ['cc', '-std=c11', '-g', '-O1', '-Wall', '-Wextra', '-Werror',
                    '-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-fno-pie', '-no-pie',
                    '-I' + str(PROJECT / 'chromium/platform')]
                if mocked:
                    command.append('-DPEN_SOURCE_SYNC_MOCK')
                subprocess.run([*command, str(PROJECT / 'chromium/tests/source-sync-trace-test.c'),
                    '-o', str(target)], check=True, timeout=30)
                subprocess.run([str(target)], check=True, timeout=10, env=dict(os.environ,
                    ASAN_OPTIONS='detect_leaks=1:abort_on_error=1', UBSAN_OPTIONS='halt_on_error=1'))


if __name__ == '__main__':
    unittest.main()
