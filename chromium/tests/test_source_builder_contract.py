"""CLI admission and source-only branch checks; no ARM64 build certification."""
import ast
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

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


if __name__ == '__main__':
    unittest.main()
