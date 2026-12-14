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
"""Offline fixtures for the historical Debian source collector."""
import io
import lzma
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import collect_debian_sources as deb


class SourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        deb.apt_pkg.init_system()

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.out = Path(directory.name)

    def test_source_identity(self):
        row = {'Package': 'libtest1', 'Version': '2:1.7-1+b2'}
        self.assertEqual(deb.source_id(row), ('libtest1', '2:1.7-1+b2'))
        row['Source'] = 'test'
        self.assertEqual(deb.source_id(row), ('test', '2:1.7-1+b2'))
        row['Source'] = 'test (2:1.7-1)'
        self.assertEqual(deb.source_id(row), ('test', '2:1.7-1'))
        row['Source'] = 'test (2:1.7-1) bogus'
        with self.assertRaises(ValueError):
            deb.source_id(row)

    def test_last_stanza_without_blank_line(self):
        data = io.BytesIO(b'Package: one\n\nPackage: two\nVersion: 3')
        self.assertEqual([s['Package'] for s in deb.stanzas(data)], ['one', 'two'])

    def test_dsc_requires_exact_set_including_extra_orig_and_signature(self):
        names = ['test_1.orig.tar.gz', 'test_1.orig-www.tar.xz', 'test_1.orig.tar.gz.asc',
                 'test_1-2.debian.tar.xz']
        files = {n: (deb.digest(n.encode()), 42) for n in names}
        sums = ''.join(f' {h} {size} {n}\n' for n, (h, size) in files.items())
        data = ('-----BEGIN PGP SIGNED MESSAGE-----\nHash: SHA256\n\n'
                'Source: test\nVersion: 1-2\nChecksums-Sha256:\n' + sums +
                '\n-----BEGIN PGP SIGNATURE-----\n').encode()
        files['test_1-2.dsc'] = (deb.digest(data), len(data))
        deb.verify_dsc(data, ('test', '1-2'), files)
        with self.assertRaisesRegex(ValueError, 'Wrong .dsc'):
            deb.verify_dsc(data, ('test', '1-3'), files)
        for name in names:
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'Incomplete'):
                deb.verify_dsc(data, ('test', '1-2'), {n: v for n, v in files.items() if n != name})

    def test_malformed_source_records(self):
        valid = 'a' * 64 + ' 7 test_1-2.diff.gz'
        for line in (valid + '\n' + valid, valid.replace('7 ', '0 '),
                     valid.replace('test', '../test'), valid[1:]):
            with self.subTest(line=line), self.assertRaises(ValueError):
                deb.checksums({'Checksums-Sha256': line})

    def test_legacy_stage_needs_both_immutable_pins(self):
        path = self.out / 'Sources.xz'
        pins = {'systemd_1.orig.tar.gz': 'a' * 64, 'systemd_1-1.debian.tar.xz': 'b' * 64}
        fields = ''.join(f' {value} 42 {name}\n' for name, value in pins.items())
        path.write_bytes(lzma.compress(('Package: systemd\nVersion: 1-1\n'
                                        'Directory: pool/main/s/systemd\n'
                                        'Checksums-Sha256:\n' + fields).encode()))
        matches = {}
        with patch.object(deb, 'COMPAT', {'libsystemd.so.0': 'systemd'}):
            deb.source_records(path, matches, pins)
            self.assertEqual(matches['libsystemd.so.0']['source'], ('systemd', '1-1'))
            for invalid in ({'systemd_1.orig.tar.gz': 'a' * 64},
                            dict(pins, **{'systemd_1.orig.tar.gz': '0' * 64})):
                with self.assertRaisesRegex(ValueError, 'Compatibility lock'):
                    deb.source_records(path, {}, invalid)

    def test_missing_binary_never_falls_back_to_soname(self):
        (self.out / 'lib').mkdir()
        (self.out / 'lib/libtest.so').write_bytes(b'different')
        (self.out / 'debian-packages.sha256').write_bytes(b'')
        index = self.out / 'Packages'
        index.write_bytes(b'Package: libtest\nArchitecture: arm64\nVersion: 1\n\n')
        args = SimpleNamespace(sdk=self.out, runtime=self.out)
        with self.assertRaisesRegex(ValueError, 'No exact Bullseye'):
            deb.match_binaries(args, index, {'libtest.so': 'a' * 64})

    def test_bad_amr_hash_precedes_zip_parsing(self):
        path = self.out / 'test.amr'
        path.write_bytes(b'invalid')
        with self.assertRaisesRegex(ValueError, 'AMR digest'):
            deb.payload(SimpleNamespace(amr=path, sha256='0' * 64))

    @patch.object(deb.urllib.request, 'urlopen')
    def test_corrupt_download_is_not_persisted(self, request):
        request.return_value = io.BytesIO(b'tampered')
        with self.assertRaisesRegex(ValueError, 'Bad archive data'):
            deb.fetch(self.out, 'pool/main/t/test/test.dsc', (deb.digest(b'original'), 8))
        self.assertFalse((self.out / 'test.dsc').exists())

    @patch.object(deb.urllib.request, 'urlopen')
    def test_offline_no_network_no_replacement(self, request):
        expected = (deb.digest(b'good'), 4)
        with self.assertRaisesRegex(ValueError, 'Not cached'):
            deb.fetch(self.out, 'a.dsc', expected, offline=True)
        target = self.out / 'a.dsc'
        target.write_bytes(b'good')
        deb.fetch(self.out, 'a.dsc', expected, offline=True)
        target.write_bytes(b'evil')
        with self.assertRaisesRegex(ValueError, 'Corrupt'):
            deb.fetch(self.out, 'a.dsc', expected, offline=True)
        self.assertEqual(target.read_bytes(), b'evil')
        request.assert_not_called()

    def test_output_and_free_space_guards(self):
        target = self.out / 'out'
        target.symlink_to(self.out / 'missing')
        with self.assertRaisesRegex(ValueError, 'Symlink'):
            deb.put(target, b'bad')
        with self.assertRaisesRegex(ValueError, 'budget'):
            deb.check_budget(self.out, 451 * deb.MIB)
        with patch.object(deb.shutil, 'disk_usage', return_value=SimpleNamespace(free=1024 * deb.MIB)):
            with self.assertRaisesRegex(ValueError, 'Insufficient'):
                deb.put(self.out / 'new', b'data')
            self.assertFalse((self.out / 'new').exists())


if __name__ == '__main__':
    unittest.main()
