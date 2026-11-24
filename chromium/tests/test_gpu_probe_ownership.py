"""Compile the real startup probe functions against explicit GBM/DRM boundaries."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

PROJECT = Path(__file__).resolve().parents[2]
SDK = Path(os.environ.get('CHROMIUM_SDK_ROOT', '/srv/chromium-build/sdk')) / 'debian12-arm64'
SOURCE = Path(os.environ.get('GPU_PROBE_SOURCE', str(PROJECT / 'chromium/runtime/pen-gpu-probe.c')))


class ProbeOwnership(unittest.TestCase):
    def test_actual_probe_file_ownership_and_failure_cleanup(self):
        text = SOURCE.read_text()
        typedefs = text[text.index('typedef struct gbm_bo *(*GbmCreateWithModifiers2Fn)'):
                        text.index('static bool contains_case_insensitive')]
        first = 'static int open_probe_drm_file' if 'static int open_probe_drm_file' in text else 'static bool test_linear_scanout'
        functions = text[text.index(first):text.index('int main(')]
        legacy = 'test_linear_scanout(struct gbm_device *gbm, int drm_fd)' in text
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / 'probe-function.inc').write_text(
                '#include "pen-gpu-diagnostics.h"\n#include <EGL/egl.h>\n' + typedefs + functions)
            program = root / 'probe'
            subprocess.run(['cc', '-std=c11', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
                *(['-DPROBE_LEGACY_API'] if legacy else []), '-I' + str(root),
                '-I' + str(PROJECT / 'chromium/shared'),
                '-idirafter', str(SDK / 'usr/include'), '-I' + str(SDK / 'usr/include/libdrm'),
                str(PROJECT / 'chromium/tests/gpu-probe-ownership-test.c'), '-o', str(program)], check=True, timeout=30)
            cases = ('direct', 'map_fallback') if legacy else (
                'direct', 'map_fallback', 'map_open_fail', 'map_device_fail', 'map_import_fail',
                'map_map_fail', 'map_stride_fail', 'scan_open_fail', 'prime_fail', 'addfb_fail',
                'rmfb_fail', 'gem_close_fail', 'device_changed', 'modifier_bad', 'planes_bad',
                'export_fail', 'alloc_fail', 'symbols_fail')
            for case in cases:
                with self.subTest(case=case):
                    result = subprocess.run([str(program), case], capture_output=True, text=True, timeout=10,
                        env=dict(os.environ, ASAN_OPTIONS='detect_leaks=1:abort_on_error=1', UBSAN_OPTIONS='halt_on_error=1'))
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    self.assertNotIn('Sanitizer', result.stderr)


if __name__ == '__main__': unittest.main()
