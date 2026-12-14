# Copyright (c) 2026 ls-jl.
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#
# 本文件是 Pb 项目的一部分。
# 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
#
# This file is part of Pb.
# Choose GNU AGPL version 3 only, or separate written authorization
# from the applicable rightsholder(s), limited to the rights expressly granted.
#
# 第三方材料仍适用其原有许可。
# Third-party materials remain under their respective licenses.
"""Native execution of exact production probe functions, not source assertions.

The fixture mocks only external GBM/EGL/GLES and OS boundaries. Scanout ownership
and its cleanup-failure injection remain covered by test_gpu_probe_ownership.py.
"""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


PROJECT = Path(__file__).resolve().parents[2]
SDK = Path(os.environ.get('CHROMIUM_SDK_ROOT', '/srv/Pb-build/sdk')) / 'debian12-arm64'
SOURCE = Path(os.environ.get('GPU_PROBE_SOURCE', str(PROJECT / 'chromium/runtime/pen-gpu-probe.c')))


class ProbeDiagnostics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temporary.cleanup)
        root = Path(cls.temporary.name)
        text = SOURCE.read_text()
        # Preserve complete, exact functions; only the independently tested
        # scanout implementation is replaced by a fixture boundary here.
        (root / 'probe-diagnostics.inc').write_text(
            text[:text.index('static int open_probe_drm_file')] + text[text.index('int main('):])
        cls.programs = []
        for compiler in ('cc', 'clang-18'):
            if not shutil.which(compiler):
                continue
            program = root / compiler
            subprocess.run([
                compiler, '-std=gnu11', '-O2', '-g', '-Wall', '-Wextra', '-Werror',
                '-fPIC', '-no-pie', '-rdynamic',
                *(['-fsanitize=address,undefined'] if compiler == 'cc' else []),
                '-I' + str(root), '-I' + str(PROJECT / 'chromium/runtime'),
                '-idirafter', str(SDK / 'usr/include'),
                '-I' + str(SDK / 'usr/include/libdrm'),
                str(PROJECT / 'chromium/tests/gpu_probe_diagnostics_fixture.c'),
                '-ldl', '-o', str(program),
            ], check=True, timeout=30)
            cls.programs.append(program)
        if not cls.programs:
            raise RuntimeError('A host C compiler is required for the GPU probe native tests')

    def run_case(self, case, expected, pixel=None):
        results = []
        for program in self.programs:
            with self.subTest(compiler=program.name, case=case, pixel=pixel):
                result = subprocess.run(
                    [str(program), case, *(str(value) for value in pixel or ())],
                    capture_output=True, text=True, timeout=5,
                    env=dict(os.environ, ASAN_OPTIONS='detect_leaks=1:abort_on_error=1',
                             UBSAN_OPTIONS='halt_on_error=1'))
                self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
                self.assertIn(f'fixture: cleanup=ok result={expected}', result.stdout)
                self.assertNotIn('Sanitizer', result.stderr)
                self.assertEqual('result=ok ' in result.stdout, expected == 0)
                results.append(result)
        return results

    def test_gbm_errno_is_cleared_and_only_reported_when_set(self):
        for case, diagnostic in (('gbm_errno', 'errno=19 ('), ('gbm_enoent', 'errno=2 ('),
                                 ('gbm_unset', 'errno=unset')):
            for result in self.run_case(case, 11):
                self.assertIn(f'node=/dev/dri/renderD129 stage=startup-gbm {diagnostic}', result.stderr)
                self.assertNotIn('errno=16', result.stderr)  # EBUSY left by open.
                self.assertNotIn('errno=34', result.stderr)  # ERANGE left by dladdr.
                lines = result.stderr.splitlines()
                self.assertEqual(len(lines), 5)
                for name, line in zip(('gbm_create_device', 'eglGetProcAddress',
                                       'eglGetDisplay', 'eglInitialize'), lines[1:]):
                    self.assertIn(f'symbol={name} object=', line)
                    self.assertIn(f'resolved={name}', line)
                    self.assertNotIn('object=unknown', line)

    def test_origin_lookup_failure_and_missing_names_are_explicit(self):
        for case in ('gbm_unknown', 'gbm_null_names'):
            for result in self.run_case(case, 11):
                self.assertEqual(result.stderr.count('object=unknown resolved=unknown'), 4)
                self.assertIn('errno=unset', result.stderr)

    def test_origin_output_is_bounded(self):
        for case in ('gbm_long_origin', 'gbm_long_node'):
            for result in self.run_case(case, 11):
                self.assertEqual(len(result.stderr.splitlines()), 5)
                self.assertLess(len(result.stderr), 2000)
                self.assertLess(max(map(len, result.stderr.splitlines())), 450)

    def test_gnu_dlsym_and_linked_addresses_identify_the_same_functions(self):
        for result in self.run_case('symbol_lookup', 0):
            self.assertIn('fixture: dlsym=linked-address dladdr=entry-point', result.stdout)

    def test_known_rgba_and_quantization_tolerance(self):
        for pixel in ((32, 128, 223, 255), (30, 126, 221, 253),
                      (34, 130, 225, 255), (31, 127, 224, 254)):
            self.run_case('rgba', 0, pixel)

    def test_wrong_rgb_with_opaque_alpha_and_each_channel_outside_tolerance(self):
        for pixel in ((0, 0, 0, 255), (255, 255, 255, 255), (223, 128, 32, 255),
                      (29, 128, 223, 255), (35, 128, 223, 255),
                      (32, 125, 223, 255), (32, 131, 223, 255),
                      (32, 128, 220, 255), (32, 128, 226, 255),
                      (32, 128, 223, 252), (32, 128, 223, 0)):
            for result in self.run_case('rgba', 16, pixel):
                self.assertIn('GLES readback failed', result.stderr)
                self.assertIn('expected=32,128,223,255 tolerance=2', result.stderr)

    def test_gl_failures_release_every_shader_and_program(self):
        for case in ('vertex_create_fail', 'fragment_create_fail',
                     'vertex_compile_fail', 'fragment_compile_fail',
                     'program_create_fail', 'link_fail', 'read_error'):
            self.run_case(case, 16)

    def test_main_failure_cleanup_and_unchanged_exit_contract(self):
        for case, expected in (('open_fail', 10), ('display_fail', 12),
                               ('initialize_fail', 12), ('config_fail', 13),
                               ('config_empty', 13), ('context_fail', 14),
                               ('surface_fail', 14), ('current_fail', 14),
                               ('not_mali', 15), ('scanout_fail', 17)):
            self.run_case(case, expected)
        self.run_case('legacy_display', 0)


if __name__ == '__main__':
    unittest.main()
