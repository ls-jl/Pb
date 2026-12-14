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
"""Real stage preflight/verifier; synthetic host ELF pins do not qualify Mali delivery."""
import ast
import contextlib
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch, sentinel

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import mali_inputs
import emoji_font
from gpu_helper_fixture import AVAILABLE, create_helper_fixture

PROJECT = Path(__file__).resolve().parents[2]
ASSEMBLER = PROJECT / 'chromium/assemble_runtime.py'


def create_mali_stage(root):
    """Run unchanged vendor verification and the real independent helper builder."""
    stage, verifier_project, _ = create_helper_fixture(root)
    return stage, verifier_project


@unittest.skipUnless(AVAILABLE, 'GPU stage fixture needs Clang/LLD 18 and the standalone ARM64 SDK')
class GpuStageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix='pen-gpu-stage-test-')
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.root = Path(cls.temporary.name)
        cls.stage, cls.verifier_project = create_mali_stage(cls.root)
        cls.tree = ast.parse(ASSEMBLER.read_text())
        cls.lock_index = next(index for index, node in enumerate(cls.tree.body)
            if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and
                target.id == 'build_lock' for target in node.targets))
        cls.preflight = compile(ast.Module(body=cls.tree.body[:cls.lock_index], type_ignores=[]),
            str(ASSEMBLER), 'exec')

    def preflight_namespace(self, *flags):
        namespace = {'__file__': str(ASSEMBLER), '__name__': '__main__'}
        with patch.object(sys, 'argv', [str(ASSEMBLER), '--private', '--engine', 'pen_browser',
                '--platform', 'cooperative', *flags]), \
                patch.object(mali_inputs, 'PROJECT', self.verifier_project):
            exec(self.preflight, namespace)
        return namespace

    def assert_cli_rejects_without_gpu_io(self, flags, message):
        stderr = io.StringIO()
        with patch.object(sys, 'argv', [str(ASSEMBLER), '--private', '--engine', 'pen_browser',
                '--platform', 'cooperative', *flags]), \
                patch.dict(os.environ, CHROMIUM_PEN_ROOT=str(self.root / 'must-not-build')), \
                patch.object(mali_inputs, 'collect_mali_inputs') as collect, \
                patch.object(Path, 'is_symlink') as linked, \
                patch('fcntl.flock') as lock, patch.object(subprocess, 'run') as run, \
                contextlib.redirect_stderr(stderr):
            with self.assertRaises(SystemExit) as error:
                runpy.run_path(str(ASSEMBLER), run_name='__main__')
            self.assertEqual(error.exception.code, 2)
            self.assertIn(message, stderr.getvalue())
            collect.assert_not_called();linked.assert_not_called()
            lock.assert_not_called();run.assert_not_called()
        self.assertFalse((self.root / 'must-not-build').exists())

    def test_gpu_missing_stage_rejects_before_verifier_build_or_lock(self):
        self.assert_cli_rejects_without_gpu_io([], 'GPU assembly requires --gpu-stage')

    def test_invalid_clock_combination_precedes_missing_gpu_stage(self):
        flags = ['--wayland-frame-clock', 'monotonic-v1', '--wayland-sync-file']
        with patch.object(mali_inputs, 'collect_mali_inputs') as collect, \
                patch.object(subprocess, 'run') as run, patch('fcntl.flock') as lock:
            with self.assertRaisesRegex(AssertionError, 'Clock trial requires isolated cooperative GPU'):
                self.preflight_namespace(*flags)
            collect.assert_not_called();run.assert_not_called();lock.assert_not_called()

    def test_cpu_rejects_any_stage_without_inspecting_it(self):
        for stage in (str(self.stage), '/missing-gpu-stage', 'relative-stage'):
            with self.subTest(stage=stage):
                self.assert_cli_rejects_without_gpu_io(['--variant', 'cpu-clean', '--gpu-stage', stage],
                    'CPU assembly must not read GPU staging')

    def test_cpu_without_stage_does_no_gpu_io_and_binds_none(self):
        with patch.object(mali_inputs, 'collect_mali_inputs') as collect, \
                patch.object(emoji_font,'read_package',return_value=sentinel.emoji_payload) as font, \
                patch.object(subprocess, 'run') as run:
            namespace = self.preflight_namespace('--variant', 'cpu-clean',
                '--engine', 'pen_browser', '--platform', 'cooperative')
            collect.assert_not_called();run.assert_not_called()
            font.assert_called_once()
        self.assertIs(namespace['emoji_payload'], sentinel.emoji_payload)
        self.assertIsNone(namespace['gpu_stage'])
        self.assertIsNone(namespace['gpu_stage_inputs'])
        self.assert_stage_bindings(namespace)
        with patch.object(mali_inputs, 'collect_mali_inputs') as collect:
            self.revalidate(namespace)
            collect.assert_not_called()

    def payload_nodes(self):
        copying = next(node for node in self.tree.body if isinstance(node, ast.If) and
            ast.unparse(node.test) == 'not cpu_clean' and
            any(isinstance(child, ast.Name) and child.id == 'gpu_stage' for child in ast.walk(node)))
        verification = next(node for node in self.tree.body if isinstance(node, ast.Assign) and
            any(isinstance(target, ast.Name) and target.id == 'mali_redistribution' for target in node.targets))
        libexec = next(node for node in self.tree.body if isinstance(node, ast.Expr) and
            ast.unparse(node) == "(temporary / 'libexec').mkdir()")
        probe = next(node for node in self.tree.body if isinstance(node, ast.If) and
            ast.unparse(node.test) == 'not cpu_clean' and
            any(isinstance(child, ast.Constant) and child.value == 'libexec/pen-gpu-probe'
                for child in ast.walk(node)) and
            any(isinstance(child, ast.Name) and child.id == 'gpu_stage' for child in ast.walk(node)))
        return [copying, libexec, probe, verification]

    def test_cpu_skips_gpu_payload_copy_and_packaged_verification(self):
        namespace = self.preflight_namespace('--variant', 'cpu-clean',
            '--engine', 'pen_browser', '--platform', 'cooperative')
        with tempfile.TemporaryDirectory(prefix='pen-cpu-no-gpu-copy-') as directory, \
                patch.object(shutil, 'copytree') as copying, \
                patch.object(mali_inputs, 'collect_mali_inputs') as collect, \
                patch.object(subprocess, 'run') as run:
            namespace.update(temporary=Path(directory), shutil=shutil,
                             collect_mali_inputs=collect, subprocess=subprocess)
            exec(compile(ast.Module(body=self.payload_nodes(), type_ignores=[]), str(ASSEMBLER), 'exec'), namespace)
            copying.assert_not_called();collect.assert_not_called();run.assert_not_called()
        self.assertIsNone(namespace['mali_redistribution'])

    def test_gpu_rejects_relative_linked_or_missing_stage_before_verification(self):
        link = self.root / 'linked-stage'
        link.symlink_to(self.stage, target_is_directory=True)
        for stage, error in (('relative-stage', SystemExit), (str(link), SystemExit),
                (str(self.root / 'missing-stage'), FileNotFoundError)):
            with self.subTest(stage=stage), patch.object(mali_inputs, 'collect_mali_inputs') as collect, \
                    contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(error):self.preflight_namespace('--gpu-stage', stage)
                collect.assert_not_called()

    def test_valid_stage_uses_real_verifier_and_binds_its_complete_report(self):
        namespace = self.preflight_namespace('--gpu-stage', str(self.stage))
        record = namespace['gpu_stage_inputs']
        self.assertEqual(namespace['gpu_stage'], self.stage.resolve())
        self.assertEqual(record['kind'], 'mali-userspace-redistribution-inputs-v1')
        self.assertFalse(record['kernel_modules_covered'])
        self.assertFalse(record['whole_runtime_release_accepted'])
        self.assertEqual(record['files']['gpu/mali/lib/libmali.so.1'], record['source']['sha256'])
        actual = {path.relative_to(self.stage).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in self.stage.rglob('*') if path.is_file()}
        self.assertEqual(record['files'], actual)
        self.assert_stage_bindings(namespace)
        self.revalidate(namespace)

    def test_verified_stage_supplies_the_actual_payload_and_notices(self):
        namespace = self.preflight_namespace('--gpu-stage', str(self.stage))
        with tempfile.TemporaryDirectory(prefix='pen-gpu-copy-test-') as directory:
            namespace.update(temporary=Path(directory), direct_mpp=True, stock_gpu_inputs=None,
                shutil=shutil, collect_runtime_mali=mali_inputs.collect_mali_inputs)
            with patch.object(mali_inputs, 'PROJECT', self.verifier_project):
                exec(compile(ast.Module(body=self.payload_nodes(), type_ignores=[]), str(ASSEMBLER), 'exec'), namespace)
            self.assertEqual(namespace['mali_redistribution'], namespace['gpu_stage_inputs'])
            for name in namespace['gpu_stage_inputs']['files']:
                self.assertEqual((Path(directory) / name).read_bytes(), (self.stage / name).read_bytes())

    def test_tampered_payload_notices_provenance_and_facade_fail_real_preflight(self):
        for name, expected in (
                ('gpu/mali/lib/libmali.so.1', 'licensed upstream hash'),
                ('share/licenses/mali/END_USER_LICENCE_AGREEMENT.txt', 'notice missing or changed'),
                ('share/licenses/mali/source.json', 'provenance mismatch'),
                ('share/licenses/mali/WRAPPERS-LICENSE.txt', 'facade license mismatch'),
                ('gpu/mali/lib/libEGL.so.1', 'Invalid Mali ABI facade')):
            path = self.stage / name
            original = path.read_bytes()
            try:
                path.write_bytes((self.stage / 'gpu/mali/lib/libGLESv2.so.2').read_bytes()
                    if name.endswith('libEGL.so.1') else b'tampered stage input')
                with self.subTest(name=name), self.assertRaises(subprocess.CalledProcessError) as error:
                    self.preflight_namespace('--gpu-stage', str(self.stage))
                self.assertIn(expected, error.exception.stderr)
            finally:
                path.write_bytes(original)

    def test_unreviewed_library_is_not_ignored(self):
        path = self.stage / 'gpu/mali/lib/libunreviewed.so'
        try:
            path.write_bytes(b'unreviewed')
            with self.assertRaises(subprocess.CalledProcessError) as error:
                self.preflight_namespace('--gpu-stage', str(self.stage))
            self.assertIn('Unreviewed Mali file', error.exception.stderr)
        finally:
            path.unlink()

    def assert_stage_bindings(self, namespace):
        binding = next(node for node in self.tree.body if isinstance(node, ast.Assign) and
            any(isinstance(target, ast.Subscript) and isinstance(target.value, ast.Name) and
                target.value.id == 'launcher_inputs' and isinstance(target.slice, ast.Constant) and
                target.slice.value == 'gpu_stage_inputs' for target in node.targets))
        namespace['launcher_inputs'] = {}
        exec(compile(ast.Module(body=[binding], type_ignores=[]), str(ASSEMBLER), 'exec'), namespace)
        self.assertEqual(namespace['launcher_inputs']['gpu_stage_inputs'], namespace['gpu_stage_inputs'])
        manifest = next(node.value for node in self.tree.body if isinstance(node, ast.Assign) and
            any(isinstance(target, ast.Name) and target.id == 'manifest' for target in node.targets))
        value = next(value for key, value in zip(manifest.keys, manifest.values)
            if isinstance(key, ast.Constant) and key.value == 'gpu_stage_inputs')
        self.assertEqual(eval(compile(ast.Expression(value), str(ASSEMBLER), 'eval'), namespace),
            namespace['gpu_stage_inputs'])

    def revalidate(self, namespace):
        index, node = next((index, node) for index, node in enumerate(self.tree.body)
            if isinstance(node, ast.If) and ast.unparse(node.test) == 'gpu_stage is not None')
        publication = next(index for index, node in enumerate(self.tree.body)
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call) and
                isinstance(node.value.func, ast.Name) and node.value.func.id == 'publish')
        self.assertLess(index, publication)
        namespace['collect_runtime_mali'] = mali_inputs.collect_mali_inputs
        with patch.object(mali_inputs, 'PROJECT', self.verifier_project):
            exec(compile(ast.Module(body=[node], type_ignores=[]), str(ASSEMBLER), 'exec'), namespace)

    def test_stage_changed_after_preflight_is_rejected_before_publication(self):
        namespace = self.preflight_namespace('--gpu-stage', str(self.stage))
        before = copy.deepcopy(namespace['gpu_stage_inputs'])
        path = self.stage / 'gpu/mali/lib/libpen-mali-gbm-compat.so'
        original = path.read_bytes()
        try:
            path.write_bytes(original + b'changed shim bytes')
            with self.assertRaisesRegex(ValueError, 'GPU helper output changed'):
                self.revalidate(namespace)
            self.assertEqual(namespace['gpu_stage_inputs'], before)
        finally:
            path.write_bytes(original)


if __name__ == '__main__':unittest.main()
