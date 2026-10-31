"""Actual browser PM binding and actor admission; never writes host PM/RTC state."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest


class BrowserBindingTests(unittest.TestCase):
    def test_real_binding_and_actor_under_sanitizers(self):
        here = Path(__file__).resolve().parent
        environment = dict(os.environ, ASAN_OPTIONS='detect_leaks=1:abort_on_error=1',
                           UBSAN_OPTIONS='halt_on_error=1')
        with tempfile.TemporaryDirectory(prefix='pen-browser-pm-') as directory:
            root = Path(directory)
            for name in ('pm_browser_binding_test', 'pm_device_test'):
                output = root / name
                compiled = subprocess.run([
                    'c++', '-std=c++17', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                    '-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-fno-pie', '-no-pie',
                    str(here / (name + '.cc')), '-o', str(output)],
                    capture_output=True, text=True, timeout=60)
                self.assertEqual(compiled.returncode, 0, compiled.stderr)
                if name == 'pm_browser_binding_test':
                    fixture = root / 'fixture'
                    fixture.mkdir(mode=0o700)
                    result = subprocess.run([str(output), str(fixture)], env=environment,
                                            capture_output=True, text=True, timeout=10)
                    self.assertEqual(result.returncode, 0, result.stderr)
                else:
                    for args in ([], ['--browser-operation'], ['--browser-operation', '--deep'],
                                 ['/nonexistent', '123', '456', 'boot', '33', 'trial']):
                        result = subprocess.run([str(output), *args], env=environment,
                                                capture_output=True, text=True, timeout=5)
                        self.assertEqual(result.returncode, 2, result.stderr)


if __name__ == '__main__':
    unittest.main()
