import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]


class TouchOverrunGuard(unittest.TestCase):
    def test_actual_pidfd_watchdog_and_failure_cleanup_under_sanitizers(self):
        with tempfile.TemporaryDirectory(prefix='touch-overrun-guard-') as directory:
            binary=Path(directory)/'test'
            subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-pie','-no-pie',
                str(ROOT/'chromium/tests/touch_overrun_guard_test.cc'),'-o',str(binary)],check=True,timeout=30)
            subprocess.run([str(binary)],check=True,timeout=10,
                env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:handle_segv=0:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))


if __name__=='__main__':unittest.main()
