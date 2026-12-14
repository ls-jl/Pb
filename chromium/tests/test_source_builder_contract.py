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
"""CLI admission and source-only branch checks; no ARM64 build certification."""
import ast
import runpy
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

PROJECT = Path(__file__).resolve().parents[2]
BUILDERS = ('build_chromium_copy_worker.py', 'build_chromium_gbm_layout_probe.py')


class SourceBuilderContract(unittest.TestCase):
    def test_required_source_rejected_before_toolchain_access(self):
        for name in BUILDERS:
            with self.subTest(builder=name):
                result = subprocess.run([sys.executable, PROJECT / 'scripts' / name],
                                        capture_output=True, text=True, timeout=10)
                self.assertEqual(result.returncode, 2)
                self.assertIn('--rga-source', result.stderr)
                self.assertNotIn('Traceback', result.stderr)

    def test_missing_source_never_falls_back_to_sdk_binary(self):
        with tempfile.TemporaryDirectory(prefix='pen-builder-contract-') as directory:
            for name in BUILDERS:
                with self.subTest(builder=name):
                    missing = str(Path(directory) / 'missing-source')
                    result = subprocess.run([
                        sys.executable, PROJECT / 'scripts' / name, '--rga-source', missing],
                        capture_output=True, text=True, timeout=10)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn('FileNotFoundError', result.stderr)
                    self.assertIn(directory, result.stderr)

    def test_builders_have_one_source_bound_output_path(self):
        for name in BUILDERS:
            with self.subTest(builder=name):
                tree = ast.parse((PROJECT / 'scripts' / name).read_text())
                imports = {a.name for node in ast.walk(tree)
                           if isinstance(node, ast.ImportFrom) and
                           node.module == 'build_chromium_visibility_copy_probe'
                           for a in node.names}
                self.assertEqual(imports, {'PROJECT', 'ROOT', 'SDK', 'digest'})
                conditions = [ast.unparse(node.test) for node in ast.walk(tree)
                              if isinstance(node, (ast.If, ast.IfExp))]
                self.assertFalse(set(conditions) & {'args.rga_source', 'rga_source', 'source_binding'})

    def test_missing_layout_source_precedes_reserve_but_valid_source_keeps_guard(self):
        with mock.patch.object(sys, 'path', [str(PROJECT / 'scripts'), *sys.path]):
            builder = runpy.run_path(str(PROJECT / 'scripts/build_chromium_gbm_layout_probe.py'))
        with tempfile.TemporaryDirectory(prefix='pen-builder-reserve-') as directory:
            with mock.patch('shutil.disk_usage', return_value=SimpleNamespace(free=0)):
                with mock.patch.object(sys, 'argv', ['builder', '--rga-source', directory + '/missing']):
                    with self.assertRaises(FileNotFoundError):
                        builder['main']()
                with mock.patch.object(sys, 'argv', ['builder', '--rga-source', directory]):
                    with self.assertRaisesRegex(AssertionError, 'Preserve build-disk reserve'):
                        builder['main']()


if __name__ == '__main__':
    unittest.main()
