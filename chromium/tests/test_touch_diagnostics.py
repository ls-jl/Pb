# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


class TouchDiagnosticsTests(unittest.TestCase):
    def test_actual_release_restores_size_and_still_releases_after_io_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            binary=Path(directory)/'release-test'
            subprocess.run(['cc','-std=c11','-O1','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-pie','-no-pie',
                str(Path(__file__).with_name('touch_release_test.c')),'-o',str(binary)],check=True,timeout=30)
            result=subprocess.run([str(binary)],text=True,capture_output=True,timeout=5)
            self.assertEqual(result.returncode,0,result.stderr)

    def test_actual_info_path_is_readonly_and_reports_real_ioctl_results(self):
        with tempfile.TemporaryDirectory() as directory:
            binary = Path(directory) / 'touch-info-test'
            source = Path(__file__).with_name('touch_diagnostics_test.c')
            subprocess.run(['cc', '-std=c11', '-O1', '-Wall', '-Wextra', '-Werror',
                            '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
                            str(source), '-o', str(binary)], check=True, timeout=30)
            env = dict(os.environ, ASAN_OPTIONS='abort_on_error=1:handle_segv=0:detect_leaks=1',
                       UBSAN_OPTIONS='halt_on_error=1')
            for extra, expected in (({}, 0), ({'TOUCH_INFO_HELD': '1'}, 1)):
                result = subprocess.run([str(binary)], capture_output=True, text=True,
                                        env=dict(env, **extra), check=True, timeout=5)
                self.assertEqual(json.loads(result.stdout), dict(read_only=True, name='hyn_"ts',
                    x_min=0, x_max=567, y_min=0, y_max=1209, slots=10, active_contacts=expected))
            for fault in ('TOUCH_INFO_FAIL', 'TOUCH_INFO_OVERSIZED'):
                result = subprocess.run([str(binary)], capture_output=True, text=True,
                                        env=dict(env, **{fault: '1'}), timeout=5)
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertEqual(result.stdout, '')
                self.assertNotIn('Sanitizer', result.stderr)
            for name, extra, expected in (
                ('adc-keys', {}, 0), ('gpio-keys', {}, 0), ('foreign-keys', {}, 1),
                ('gpio-keys', {'TOUCH_NO_HOME': '1'}, 1),
                ('gpio-keys', {'TOUCH_HAS_POWER': '1'}, 1),
            ):
                result = subprocess.run([str(binary)], capture_output=True, text=True,
                    env=dict(env, TOUCH_TEST_HOME=name, **extra), timeout=5)
                self.assertEqual(result.returncode, expected, result.stderr)
                self.assertNotIn('Sanitizer', result.stderr)


if __name__ == '__main__':
    unittest.main()
