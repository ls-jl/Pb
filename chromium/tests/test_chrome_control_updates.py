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
"""Run production update methods with Views/image boundaries, not pixel proof."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_mpp_video_encoder_rates import method


class ChromeControlUpdates(unittest.TestCase):
    def test_unchanged_models_do_not_repaint(self):
        source = (Path(__file__).resolve().parents[1] /
                  'embedder/pen_chrome_controls.cc').read_text()
        template = Path(__file__).with_name('chrome_control_updates_test.cc').read_text()
        methods = '\n'.join(method(source, signature) for signature in (
            'void ToolButton::SetShape(', 'void ToolButton::SetImageModel('))
        code = template.replace('PRODUCTION_METHODS', methods)
        with tempfile.TemporaryDirectory(prefix='pen-chrome-updates-') as directory:
            path = Path(directory) / 'test.cc'
            binary = path.with_suffix('')
            path.write_text(code)
            subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra',
                            '-Werror', '-fsanitize=address,undefined', '-fno-pie',
                            '-no-pie', str(path), '-o', str(binary)], check=True, timeout=60)
            subprocess.run([str(binary)], check=True, timeout=10, env=dict(
                os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',
                UBSAN_OPTIONS='halt_on_error=1'))


if __name__ == '__main__':
    unittest.main()
