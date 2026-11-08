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
