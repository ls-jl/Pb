"""Run the real repaint body: preparation consumes damage, completion does not."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

PROJECT = Path(__file__).resolve().parents[2]


class DamageOwnershipTest(unittest.TestCase):
    def test_actual_repaint_preserves_unprepared_and_new_damage(self):
        source = (PROJECT / 'chromium/platform/pen-backend.c').read_text()
        start = source.index('static int repaint(struct weston_output *base,')
        end = source.index('\nstatic int disable(', start)
        actual = source[start:end]
        headers = Path(os.environ.get('CHROMIUM_SDK_ROOT', '/srv/chromium-build/sdk')) / 'debian12-arm64/usr/include/pixman-1'
        if not headers.is_dir():
            self.skipTest('Actual pixman headers unavailable')
        with tempfile.TemporaryDirectory(prefix='pen-damage-ownership-') as temporary:
            root = Path(temporary)
            (root / 'repaint.inc').write_text(actual)
            binary = root / 'test'
            subprocess.run(['cc', '-std=c11', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                '-fsanitize=address,undefined', '-fno-pie', '-no-pie', '-I' + str(root),
                '-I' + str(headers), str(PROJECT / 'chromium/tests/damage_prepare_test.c'),
                '-l:libpixman-1.so.0', '-o', str(binary)], check=True, timeout=60)
            subprocess.run([str(binary)], check=True, timeout=10,
                env=dict(os.environ, ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',
                         UBSAN_OPTIONS='halt_on_error=1'))


if __name__ == '__main__':
    unittest.main()
