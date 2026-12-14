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
"""Real AArch64 ELF fixtures; run with the existing pyelftools Python environment."""
import importlib.util
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ENTRY = Path(__file__).resolve().parents[1] / 'scripts/compare_g17_objects.py'
SPEC = importlib.util.spec_from_file_location('g17_object_comparison', ENTRY)
COMPARISON = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(COMPARISON)


class ObjectComparisonTests(unittest.TestCase):
    def fixture(self, root, name, source, target='aarch64-linux-gnu'):
        text = root / (name + '.c')
        text.write_text(source)
        obj = root / (name + '.o')
        subprocess.run(['clang-18', '--target=' + target, '-O1', '-fno-inline', '-fno-pic', '-fno-pie', '-Wall', '-Wextra',
            '-Werror', '-c', str(text), '-o', str(obj)], check=True, timeout=30)
        return obj

    def test_identical_real_objects_and_duplicate_local_names(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            objects = [self.fixture(root, name, 'static int local(int x) { return x+'+str(n)+'; }\n'
                'int '+name+'(int x) { return local(x); }\n') for n, name in enumerate(('a', 'b'), 1)]
            linked = root / 'combined.o'
            subprocess.run(['ld.lld-18', '-r', *map(str, objects), '-o', str(linked)], check=True, timeout=30)
            copied = root / 'copy.o'
            shutil.copy2(linked, copied)
            report = COMPARISON.compare(linked, copied)
            self.assertEqual(report['different_names'], [])
            self.assertEqual(report['missing_right'], [])
            self.assertEqual(len(report['left']['functions']['local']), 2)
            self.assertEqual(report['left']['function_symbols'], 4)
            self.assertFalse(report['module_abi_accepted'])
            self.assertFalse(report['hardware_accepted'])

    def test_same_bytes_do_not_hide_a_different_import(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            a = self.fixture(root, 'one', 'extern int sink(int); int call(int x) { return sink(x); }\n')
            b = self.fixture(root, 'two', 'extern int other(int); int call(int x) { return other(x); }\n')
            report = COMPARISON.compare(a, b)
            left, right = (report[side]['functions']['call'][0] for side in ('left', 'right'))
            self.assertEqual(left['body_sha256'], right['body_sha256'])
            self.assertNotEqual(left['relocations'], right['relocations'])
            self.assertEqual(report['different_names'], ['call'])
            self.assertEqual(report['body_equal_names'], ['call'])
            self.assertEqual(report['added_undefined_symbols'], ['other'])
            self.assertEqual(report['removed_undefined_symbols'], ['sink'])

    def test_instruction_changes_missing_and_added_functions(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            a = self.fixture(root, 'one', 'int value(int x) { return x+1; } int old(void) { return 1; }\n')
            b = self.fixture(root, 'two', 'int value(int x) { return x+2; } int new(void) { return 1; }\n')
            report = COMPARISON.compare(a, b)
            self.assertIn('value', report['different_names'])
            self.assertEqual(report['missing_right'], ['old'])
            self.assertEqual(report['added_right'], ['new'])

    def test_wrong_architecture_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            obj = self.fixture(Path(temporary), 'host', 'int value(void) { return 1; }\n', 'x86_64-linux-gnu')
            with self.assertRaisesRegex(ValueError, 'AArch64'):
                COMPARISON.inspect(obj)

    def test_module_scaffolding_reference_is_explicit_not_an_abi_pass(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            a = self.fixture(root, 'aggregate', 'extern int __this_module; int *owner(void) { return &__this_module; }\n')
            b = self.fixture(root, 'final', 'int __this_module __attribute__((section(".gnu.linkonce.this_module"))); '
                'int *owner(void) { return &__this_module; }\n')
            report = COMPARISON.compare(a, b)
            self.assertEqual(report['different_names'], [])
            self.assertEqual(report['left']['this_module_references'][0]['section'], 'SHN_UNDEF')
            self.assertEqual(report['right']['this_module_references'][0]['section'], '.gnu.linkonce.this_module')
            self.assertIn('.gnu.linkonce.this_module', report['allocated_section_differences'])
            self.assertFalse(report['module_abi_accepted'])

    def test_fake_module_scaffolding_is_rejected(self):
        for declaration in ('int __this_module;', 'extern int __this_module __attribute__((weak));'):
            with self.subTest(declaration=declaration), tempfile.TemporaryDirectory() as temporary:
                obj = self.fixture(Path(temporary), 'bad', declaration + '\nint *owner(void) { return &__this_module; }\n')
                with self.assertRaisesRegex(ValueError, 'Unexpected __this_module'):
                    COMPARISON.inspect(obj)


if __name__ == '__main__':
    unittest.main()
