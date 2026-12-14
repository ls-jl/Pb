# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 Pb 测试编排、项目参数及结果核对。
# Only Pb test orchestration, project parameters and result checks.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Execute production permission toolbar methods; not pixel/hardware acceptance."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest

from test_mpp_video_encoder_rates import method

ROOT = Path(__file__).resolve().parents[2]


class PermissionToolbar(unittest.TestCase):
    def test_production_methods_under_sanitizers(self):
        embedder = ROOT / 'chromium/embedder'
        template = Path(__file__).with_name('permission_toolbar_fixture.cc').read_text()
        methods = []
        for filename, signatures in (
            ('pen_window.cc', (
                'const char* Window::PermissionState(',
                'void Window::UpdatePermissionStatus(',
                'std::u16string Window::Text(',
            )),
            ('pen_chrome_controls.cc', ('void PermissionStatusButton::SetStatus(',)),
            ('pen_capture_sessions.cc', ('bool CaptureSessions::HasLease(',)),
        ):
            source = (embedder / filename).read_text()
            methods.extend(method(source, signature) for signature in signatures)
        self.assertEqual(template.count('PRODUCTION_METHODS'), 1)
        template = template.replace('PRODUCTION_METHODS', '\n'.join(methods))
        env = dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',
                   UBSAN_OPTIONS='halt_on_error=1:print_stacktrace=1')
        with tempfile.TemporaryDirectory(prefix='pen-permission-toolbar-') as temporary:
            source = Path(temporary) / 'test.cc'
            binary = source.with_suffix('')
            source.write_text(template)
            subprocess.run([
                'c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                '-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-fno-pie', '-no-pie',
                '-I' + str(embedder), str(source), str(embedder / 'pen_strings.cc'),
                '-o', str(binary),
            ], check=True, timeout=60)
            subprocess.run([str(binary)], check=True, timeout=10, env=env)


if __name__ == '__main__':
    unittest.main()
