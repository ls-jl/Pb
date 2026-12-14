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
import json
import os
import tempfile
from pathlib import Path
import unittest

import audit_sdk_candidate_objects as audit


class CandidateObjects(unittest.TestCase):
    def link(self):
        return ['g++', '-shared', '-o', 'libjsapi_browser.so', 'browser.cpp.o',
                *[audit.OBJECT_PREFIX + n + '.o' for n in audit.CANDIDATES],
                '-ldl', '-lpthread', '-Wl,-unresolved-symbols=ignore-all']

    def symbol(self, name, undefined=False, binding='GLOBAL', visibility='DEFAULT'):
        return dict(name=name, kind='FUNC', binding=binding, visibility=visibility,
                    undefined=undefined)

    def test_only_three_objects_and_output_change(self):
        original = self.link()
        reduced, excluded = audit.candidate_link(original, '/tmp/candidate.so')
        self.assertEqual(len(excluded), 3)
        restored = reduced.copy()
        restored[restored.index('-o') + 1] = 'libjsapi_browser.so'
        self.assertEqual(restored, [a for a in original if a not in excluded])
        self.assertIn('-Wl,-unresolved-symbols=ignore-all', reduced)
        self.assertEqual(original, self.link())

    def test_missing_duplicate_and_response_file_fail_closed(self):
        original = self.link()
        for bad in (original[:-4] + original[-3:], original + [original[5]],
                    original + ['@objects.rsp'], original + ['-o', 'other.so']):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                audit.candidate_link(bad, '/tmp/candidate.so')

    def test_exports_imports_and_versions_are_not_conflated(self):
        full = [self.symbol('retained'), self.symbol('lost'), self.symbol('v@OLD', True)]
        candidate = [self.symbol('retained'), self.symbol('v@NEW', True),
                     self.symbol('weak', True, binding='WEAK')]
        diff = audit.compare_symbols(full, candidate)
        self.assertEqual(diff['removed_exports'], ['lost'])
        self.assertEqual(diff['retained_exports'], ['retained'])
        self.assertEqual([s['name'] for s in diff['new_undefined']], ['v@NEW', 'weak'])
        self.assertFalse(diff['deletion_approved'])
        self.assertFalse(diff['host_abi_verified'])
        self.assertEqual(diff['production_policy'], 'retain-full-sdk')

    def test_binding_changes_are_reported(self):
        diff = audit.compare_symbols([self.symbol('x', binding='WEAK')], [self.symbol('x')])
        self.assertEqual(diff['changed_retained_metadata'][0]['name'], 'x')

    def test_symbol_sizes_and_version_names(self):
        rows = audit.symbol_rows('  1: 0000 24 FUNC WEAK DEFAULT 10 exported\n'
                                 '  2: 0000 0 FUNC GLOBAL DEFAULT UND call@GLIBC_2.17 (2)\n')
        self.assertEqual(rows[0]['size'], 24)
        self.assertEqual(rows[1]['name'], 'call@GLIBC_2.17')
        self.assertTrue(rows[1]['undefined'])

    def test_init_target_comparison_ignores_addresses(self):
        inspection = dict(sections=[dict(name='.init_array', entries=[
            dict(target=123, symbols=['ctor'])])])
        self.assertEqual(audit.init_targets(inspection), {'.init_array': [['ctor']]})

    def test_no_difference_does_not_certify_abi(self):
        diff = audit.compare_symbols([self.symbol('x')], [self.symbol('x')])
        self.assertFalse(diff['host_abi_verified'])
        self.assertFalse(diff['deletion_approved'])

    def test_non_elf_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'not.so'
            path.write_bytes(b'not ELF')
            with self.assertRaises(Exception):
                audit.inspect_elf(path)


@unittest.skipUnless(os.environ.get('SDK_CANDIDATE_EVIDENCE'), 'optional real-build evidence')
class ActualEvidence(unittest.TestCase):
    def test_real_links_payloads_and_report(self):
        directory = Path(os.environ['SDK_CANDIDATE_EVIDENCE'])
        receipt = json.loads((directory / 'receipt.json').read_text())
        links = json.loads((directory / 'link-comparison.json').read_text())
        reduced, excluded = audit.candidate_link(links['full'], receipt['candidate'])
        self.assertEqual(links['candidate'], reduced)
        self.assertEqual(links['excluded'], excluded)
        for variant in ('full', 'candidate'):
            self.assertEqual(audit.pin(Path(receipt[variant])), receipt[variant + '_sha256'])
        full = audit.symbol_rows((directory / 'full-dynsym.log').read_text())
        candidate = audit.symbol_rows((directory / 'candidate-dynsym.log').read_text())
        diff = json.loads((directory / 'comparison.json').read_text())
        for key, value in audit.compare_symbols(full, candidate).items():
            self.assertEqual(diff[key], value)
        for name, expected in json.loads((directory / 'objects.json').read_text()).items():
            self.assertEqual(audit.pin(directory / 'build' / name), expected)
        for name, expected in json.loads((directory / 'source-hashes.json').read_text()).items():
            self.assertEqual(audit.pin(directory / 'source' / name), expected)
        for line in (directory / 'SHA256SUMS').read_text().splitlines():
            expected, name = line.split('  ', 1)
            self.assertEqual(audit.pin(directory / name), expected)
        self.assertFalse(receipt['host_test_executed'])
        self.assertEqual(receipt['production_policy'], 'retain-full-sdk')


if __name__ == '__main__':
    unittest.main()
