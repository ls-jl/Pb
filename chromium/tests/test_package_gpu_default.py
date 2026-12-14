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
"""Execute real packaging argument/preflight code, stopping at external validation."""
import argparse
import ast
import contextlib
import io
import hashlib
import json
from pathlib import Path
import runpy
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from local_keyboard_fixture import install_local_keyboard

SCRIPT = Path(__file__).resolve().parents[1] / 'build_miniapp.py'


class ValidationBoundary(Exception):
    pass


class PackageGpuDefaultTests(unittest.TestCase):
    def invoke(self, variant, flags=()):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = {'engine': 'pen_browser', 'session_policy': 'lifetime-v1', 'distribution_variant': variant,
                        'gpu_kernel_policy': 'existing-device-only' if variant == 'gpu-private' else 'not-packaged'}
            if variant is None:
                del manifest['distribution_variant']
            install_local_keyboard(root, manifest)
            (root / 'runtime-manifest.json').write_text(json.dumps(manifest))
            (root / 'session-policy').write_text('lifetime-v1\n')
            (root / 'libexec').mkdir()
            for name in ('browser-supervisor', 'libexec/browser-spawn', 'jsapi.so'):
                (root / name).write_bytes(b'preflight fixture, never executed')
            parsed, commands = [], []
            original = argparse.ArgumentParser.parse_args
            def parse(parser, *args, **kwargs):
                result = original(parser, *args, **kwargs)
                parsed.append(result)
                return result
            def validate(command, **kwargs):
                commands.append(command)
                raise ValidationBoundary()
            argv = [str(SCRIPT), '--without-log-upload', '--runtime', str(root), '--jsapi', str(root / 'jsapi.so'), *flags]
            with patch.object(sys, 'argv', argv), patch.object(argparse.ArgumentParser, 'parse_args', parse), \
                    patch.object(subprocess, 'run', validate):
                with self.assertRaises(ValidationBoundary):
                    runpy.run_path(str(SCRIPT), run_name='__main__')
            self.assertEqual(len(parsed), 1)
            self.assertEqual(len(commands), 1)
            self.assertEqual(Path(commands[0][1]).name, 'verify_runtime.py')
            return parsed[0]

    def test_gpu_package_defaults_to_auto_at_actual_validation_boundary(self):
        args = self.invoke('gpu-private')
        self.assertEqual(args.gpu_mode, 'auto')
        self.assertEqual(args.gpu_mode_source, 'runtime-default')

    def test_output_root_defaults_to_existing_build_disk(self):
        clean={name:value for name,value in os.environ.items() if not name.startswith('CHROMIUM_')}
        with patch.dict(os.environ,clean,clear=True):
            self.assertEqual(self.invoke('gpu-private').package_root,
                Path('/srv/Pb-build/Pb/packages'))

    def test_configured_output_root_is_not_replaced_by_the_default(self):
        with patch.dict(os.environ,{'CHROMIUM_PEN_ROOT':'/tmp/pen-configured-package-root'}):
            self.assertEqual(self.invoke('gpu-private').package_root,
                Path('/tmp/pen-configured-package-root/packages'))

    def test_explicit_absolute_output_root_preserves_gpu_and_validation(self):
        args = self.invoke('gpu-private', ['--package-root', '/tmp/pen-package-fixture'])
        self.assertEqual(args.package_root, Path('/tmp/pen-package-fixture'))
        self.assertEqual(args.gpu_mode, 'auto')
        self.assertFalse(hasattr(args, 'import_wpe_data'))

    def test_removed_import_cli_is_rejected_before_runtime_access_or_validation(self):
        for flag in ('--import-wpe-data', '--import-wpe-data=false'):
            with self.subTest(flag=flag):
                result = subprocess.run([sys.executable, str(SCRIPT), '--without-log-upload', '--runtime', '/missing-runtime', flag],
                    text=True, capture_output=True, timeout=10)
                self.assertEqual(result.returncode, 2)
                self.assertIn('unrecognized arguments: ' + flag, result.stderr)
                self.assertNotIn('Traceback', result.stderr)

    def test_relative_output_root_fails_before_external_validation(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
            self.invoke('gpu-private', ['--package-root', 'relative-output'])
        self.assertEqual(error.exception.code, 2)

    def test_cpu_only_package_keeps_its_existing_off_default(self):
        self.assertEqual(self.invoke('cpu-clean').gpu_mode, 'off')

    def test_explicit_modes_remain_exact_and_do_not_become_startup_overrides(self):
        for variant in ('gpu-private', 'cpu-clean'):
            for mode in ('auto', 'off'):
                with self.subTest(variant=variant, mode=mode):
                    args = self.invoke(variant, ['--gpu-mode', mode])
                    self.assertEqual(args.gpu_mode, mode)
                    self.assertEqual(args.gpu_mode_source, 'explicit')
                    self.assertEqual(args.gpu_startup_override, '')

    def test_diagnostic_override_is_still_separate_from_the_package_default(self):
        args = self.invoke('gpu-private', ['--diagnostics', '--gpu-startup-override', 'off'])
        self.assertEqual(args.gpu_mode, 'auto')
        self.assertEqual(args.gpu_startup_override, 'off')

    def test_missing_or_unknown_variant_cannot_guess_a_gpu_default(self):
        for variant in (None, 'unknown'):
            with self.subTest(variant=variant), self.assertRaisesRegex(AssertionError, 'explicit distribution variant'):
                self.invoke(variant)


class PortableManifestTests(unittest.TestCase):
    def setUp(self):
        tree = ast.parse(SCRIPT.read_text())
        functions = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'export_runtime_manifest']
        self.assertEqual(len(functions), 1)
        namespace = dict(json=json, hashlib=hashlib)
        exec(compile(ast.Module(body=functions, type_ignores=[]), str(SCRIPT), 'exec'), namespace)
        self.export = namespace['export_runtime_manifest']
        self.temp = tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.source, self.copy = root / 'source.json', root / 'copy.json'

    def fixture(self, cached):
        value = dict(engine='pen_browser', engine_build={'original_provenance': 'unchanged'},
            engine_notices={'original_notice': 'unchanged'}, files=[{'path': 'pen_browser', 'sha256': 'fixture'}])
        if cached:value['content_identity'] = {'schema': 'host-cache-fixture', 'sha256': 'host-only'}
        data = (json.dumps(value, indent=4) + '\r\n').encode()
        self.source.write_bytes(data);self.copy.write_bytes(data)
        return value, data

    def test_cache_hint_only_is_removed_without_mutating_original(self):
        value, data = self.fixture(True)
        before = self.source.stat()
        result = self.export(self.source, self.copy)
        self.assertEqual(self.source.read_bytes(), data)
        self.assertEqual(self.source.stat().st_mtime_ns, before.st_mtime_ns)
        value.pop('content_identity')
        self.assertEqual(json.loads(self.copy.read_bytes()), value)
        self.assertEqual(result['removed_host_fields'], ['content_identity'])
        self.assertEqual(result['source_manifest_text'].encode(), data)
        self.assertEqual(result['packaged_manifest_sha256'], hashlib.sha256(self.copy.read_bytes()).hexdigest())

    def test_legacy_manifest_keeps_exact_original_serialization(self):
        _, data = self.fixture(False)
        before = self.copy.stat().st_mtime_ns
        result = self.export(self.source, self.copy)
        self.assertEqual(self.copy.read_bytes(), data)
        self.assertEqual(self.copy.stat().st_mtime_ns, before)
        self.assertEqual(result['source_manifest_sha256'], result['packaged_manifest_sha256'])

    def test_different_copy_is_never_silently_repaired(self):
        _, data = self.fixture(True)
        self.copy.write_bytes(b'changed')
        with self.assertRaises(AssertionError):self.export(self.source, self.copy)
        self.assertEqual(self.source.read_bytes(), data)
        self.assertEqual(self.copy.read_bytes(), b'changed')

    def test_same_path_or_hardlink_cannot_rewrite_sealed_metadata(self):
        _, data = self.fixture(True)
        with self.assertRaises(AssertionError):self.export(self.source, self.source)
        self.copy.unlink();os.link(self.source, self.copy)
        with self.assertRaises(AssertionError):self.export(self.source, self.copy)
        self.assertEqual(self.source.read_bytes(), data)


if __name__ == '__main__':
    unittest.main()
