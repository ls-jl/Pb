"""Exercise the actual shared log/consent store under ASan and UBSan."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class RunLogTests(unittest.TestCase):
    def test_dead_log_reader_cannot_kill_spawned_browser(self):
        with tempfile.TemporaryDirectory(prefix='pen-log-reader-loss-') as scratch:
            root = Path(scratch)
            child = root/'child.c'
            child.write_text('#include <stdio.h>\nint main(void){fputs("Pen local: application-open\\n",stdout);fflush(stdout);return 0;}\n')
            supervisor = root/'browser-supervisor'
            helper = root/'spawn'
            subprocess.run(['cc', child, '-o', supervisor], check=True)
            subprocess.run(['cc', str(ROOT/'jsapi/tools/browser-spawn.c'), '-o', helper], check=True)
            read, write = os.pipe()
            os.close(read)
            try:
                process = subprocess.Popen([helper, str(os.getpid()), root, 'about:blank'], stdout=write, stderr=write)
                self.assertEqual(process.wait(5), 0)
            finally:
                os.close(write)

    def test_actual_store(self):
        with tempfile.TemporaryDirectory(prefix='pen-run-log-') as temporary:
            directory = Path(temporary)
            work = directory/'work'
            work.mkdir(mode=0o700)
            executable = directory/'test'
            subprocess.run(['c++', '-std=c++17', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
                '-I'+str(ROOT/'chromium/shared'), str(ROOT/'chromium/tests/run_log_test.cc'),
                '-o', str(executable)], check=True, timeout=60)
            subprocess.run([executable, work], check=True, timeout=30, env=dict(os.environ,
                ASAN_OPTIONS='abort_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))


if __name__ == '__main__':
    unittest.main()
