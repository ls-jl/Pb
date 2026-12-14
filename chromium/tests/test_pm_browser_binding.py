# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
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
