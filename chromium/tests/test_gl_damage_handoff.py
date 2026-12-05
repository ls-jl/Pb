"""Execute the actual GL preparation body, retaining the old full-frame oracle."""
import os
import hashlib
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

PROJECT = Path(__file__).resolve().parents[2]


class GLDamageTest(unittest.TestCase):
    def compile_run(self, actual, harness):
        headers = Path(os.environ.get('CHROMIUM_SDK_ROOT', '/srv/Pb-build/sdk')) / 'debian12-arm64/usr/include/pixman-1'
        if not headers.is_dir(): self.skipTest('Actual pixman headers unavailable')
        with tempfile.TemporaryDirectory(prefix='pen-gl-region-') as temporary:
            directory = Path(temporary)
            (directory / 'actual.inc').write_text(actual)
            binary = directory / 'test'
            subprocess.run(['cc', '-std=c11', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                '-fsanitize=address,undefined', '-fno-pie', '-no-pie', '-I' + str(directory),
                '-I' + str(headers), '-I' + str(headers.parent), str(PROJECT / 'chromium/tests' / harness),
                '-l:libpixman-1.so.0', '-ldl', '-o', str(binary)], check=True, timeout=60)
            subprocess.run([str(binary)], check=True, timeout=10,
                env=dict(os.environ, ASAN_OPTIONS='detect_leaks=1:halt_on_error=1', UBSAN_OPTIONS='halt_on_error=1'))

    @staticmethod
    def function(source, signature):
        start = source.index(signature)
        end, depth = source.index('{', start) + 1, 1
        while depth:
            depth += (source[end] == '{') - (source[end] == '}')
            end += 1
        return source[start:end]

    def test_actual_backend_handoff_and_first_frame(self):
        source = (PROJECT / 'chromium/platform/pen-backend.c').read_text()
        match = re.search(r'^static int paint_gl_frame\([^\n]+\)\n\{', source, re.M)
        self.assertIsNotNone(match)
        actual = self.function(source, match[0])
        # The old real full-frame body must fail the partial oracle, not syntax.
        call = 'paint_gl_frame(output,damage)' if 'pixman_region32_t *damage' in match[0] else '(void)damage,paint_gl_frame(output)'
        actual += '\nstatic int prepare(struct pen_output *output,pixman_region32_t *damage) { return ' + call + '; }\n'
        self.compile_run(actual, 'gl_damage_handoff_test.c')

    def test_pinned_renderer_unknown_age_resize_and_history(self):
        path = Path(os.environ.get('WESTON_SOURCE', '/srv/Pb-build/Pb/sources/weston-10.0.1')) / 'libweston/renderer-gl/gl-renderer.c'
        if not path.is_file(): self.skipTest('Pinned Weston renderer source unavailable')
        raw = path.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), 'b451ccfa6b01d3fedff20fe40637c947993d459280f4621665aba9d79c313e05')
        actual = '\n'.join(self.function(raw.decode(), 'static void\n' + name + '(')
                           for name in ('output_get_damage', 'output_rotate_damage'))
        self.compile_run(actual, 'gl_damage_age_test.c')


if __name__ == '__main__':
    unittest.main()
