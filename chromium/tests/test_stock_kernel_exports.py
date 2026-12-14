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
"""Exercise the actual ARM64 Image export reader, not a version-string gate."""
import importlib.util
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/inspect_stock_kernel_exports.py'
SPEC = importlib.util.spec_from_file_location('stock_exports', SCRIPT)
READER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(READER)


def fixture(base=0xffffffc008100000, record_size=12):
    image = bytearray(4096)
    image[56:60] = b'ARM\x64'
    struct.pack_into('<Q', image, 16, len(image))
    symbols = {}
    for index, name in enumerate(('alpha', 'beta', 'gamma', 'omega')):
        target, entry, string = 256 + index * 4, 1024 + index * record_size, 2048 + index * 32
        image[string:string + len(name) + 1] = name.encode() + b'\0'
        struct.pack_into('<ii', image, entry, target - entry, string - entry - 4)
        if record_size == 12:
            struct.pack_into('<i', image, entry + 8, 3000 - entry - 8)
        symbols[name] = base + target
    # A real function name in a log message is not an export.
    image[3100:3110] = b'not_export'
    image[3110] = 0
    symbols['not_export'] = base + 400
    return image, symbols


class StockExportsTests(unittest.TestCase):
    def read(self, image, symbols):
        return READER.inspect_image(bytes(image), symbols, min_anchors=3, min_records=4)

    def test_relative_records_distinguish_functions_from_exports(self):
        image, symbols = fixture()
        result = self.read(image, symbols)
        self.assertEqual(set(result['exports']), {'alpha', 'beta', 'gamma', 'omega'})
        self.assertNotIn('not_export', result['exports'])
        self.assertFalse(result['stock_module_abi_accepted'])
        self.assertEqual(result['anchor_count'], 4)

    def test_pre_namespace_layout_requires_explicit_selection(self):
        image, symbols = fixture(record_size=8)
        with self.assertRaises(ValueError):
            self.read(image, symbols)
        result = READER.inspect_image(bytes(image), symbols, min_anchors=3,
                                      min_records=4, record_size=8)
        self.assertEqual(set(result['exports']), {'alpha', 'beta', 'gamma', 'omega'})
        self.assertEqual(result['record_size'], 8)
        self.assertTrue(all(row['namespace'] == '' for row in result['exports'].values()))
        self.assertFalse(result['stock_module_abi_accepted'])

    def test_pre_namespace_records_still_require_complete_consistent_table(self):
        image, symbols = fixture(record_size=8)
        struct.pack_into('<i', image, 1024 + 8 + 4, 0x7fffffff)
        with self.assertRaises(ValueError):
            READER.inspect_image(bytes(image), symbols, min_anchors=3,
                                 min_records=4, record_size=8)
        image, symbols = fixture(record_size=8)
        with self.assertRaises(ValueError):
            READER.inspect_image(bytes(image), symbols, min_anchors=3,
                                 min_records=4, record_size=16)

    def test_invalid_image_and_missing_symbol_evidence_reject(self):
        image, symbols = fixture()
        for data, names in ((b'', symbols), (bytes(4096), symbols), (image, {}),
                            (image, {'alpha': symbols['alpha']})):
            with self.subTest(length=len(data), names=names), self.assertRaises(ValueError):
                self.read(data, names)

    def test_mismatched_live_kernel_cannot_supply_a_common_load_base(self):
        image, symbols = fixture()
        for index, name in enumerate(symbols):
            symbols[name] += (index + 1) * 4096
        with self.assertRaises(ValueError):
            self.read(image, symbols)

    def test_bad_relative_pointer_or_namespace_cannot_form_a_table(self):
        for field in (4, 8):
            image, symbols = fixture()
            struct.pack_into('<i', image, 1024 + field, 0x7fffffff)
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.read(image, symbols)

    def test_private_module_symbols_are_not_live_kernel_anchors(self):
        parsed = READER.parse_kallsyms(
            'ffffffc008100100 T alpha\n'
            'ffffffc008100200 T beta [foreign]\n'
            '0000000000000000 T hidden\n'
            'ffffffc008100300 t local\n')
        self.assertEqual(parsed, {'alpha': 0xffffffc008100100, 'local': 0xffffffc008100300})
        self.assertEqual(READER.parse_kallsyms(
            'ffffffc008100100 T alpha\nffffffc008100200 T alpha\n'), {})

    def test_readelf_requires_actual_strong_undefined_imports(self):
        parsed = READER.parse_imports(
            '1: 0 0 NOTYPE GLOBAL DEFAULT UND alpha\n'
            '2: 0 0 NOTYPE WEAK DEFAULT UND optional\n'
            '3: 0 8 FUNC GLOBAL DEFAULT 2 defined\n')
        self.assertEqual(parsed, {'alpha'})
        with self.assertRaises(ValueError):
            READER.parse_imports('not an ELF symbol table')

    def test_valid_namespace_is_preserved_and_unsorted_records_are_rejected(self):
        image, symbols = fixture()
        image[3000:3009] = b'DMA_BUF\0\0'
        result = self.read(image, symbols)
        self.assertEqual(result['exports']['alpha']['namespace'], 'DMA_BUF')
        image[2048:2054] = b'zzzzz\0'
        with self.assertRaises(ValueError):
            self.read(image, symbols)

    def test_cli_rejects_invalid_input_without_writing_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / 'Image').write_bytes(b'not a kernel')
            (root / 'symbols').write_text('ffffffc008100100 T alpha\n')
            command = [sys.executable, '-B', str(SCRIPT), '--image', str(root / 'Image'),
                       '--kallsyms', str(root / 'symbols'), '--output', str(root / 'receipt')]
            result = subprocess.run(command, text=True, capture_output=True, timeout=10)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse((root / 'receipt').exists())

    def test_cli_receipt_is_private_and_not_overwritten(self):
        image = bytearray(32768)
        image[56:60] = b'ARM\x64'
        struct.pack_into('<Q', image, 16, len(image))
        base, lines = 0xffffffc008100000, []
        for index in range(64):
            name = 'export_%03d' % index
            target, entry, string = 256 + index * 4, 4096 + index * 12, 8192 + index * 32
            image[string:string + len(name) + 1] = name.encode() + b'\0'
            struct.pack_into('<iii', image, entry, target - entry,
                             string - entry - 4, 16000 - entry - 8)
            lines.append('%016x T %s\n' % (base + target, name))
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / 'Image').write_bytes(image)
            (root / 'symbols').write_text(''.join(lines))
            command = [sys.executable, '-B', str(SCRIPT), '--image', str(root / 'Image'),
                       '--kallsyms', str(root / 'symbols'), '--output', str(root / 'receipt')]
            result = subprocess.run(command, text=True, capture_output=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)['export_count'], 64)
            receipt = (root / 'receipt').read_bytes()
            self.assertEqual((root / 'receipt').stat().st_mode & 0o777, 0o600)
            self.assertEqual(len(json.loads(receipt)['exports']), 64)
            retry = subprocess.run(command, text=True, capture_output=True, timeout=10)
            self.assertNotEqual(retry.returncode, 0)
            self.assertEqual((root / 'receipt').read_bytes(), receipt)


if __name__ == '__main__':
    unittest.main()
