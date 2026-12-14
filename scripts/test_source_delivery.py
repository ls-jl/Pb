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
"""Offline delivery integration using the existing tiny AMR/module fixtures."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import source_delivery as offline

sys.path.insert(0, str(offline.PROJECT / 'chromium/tests'))
import test_source_delivery_index as fixtures


class OfflineDeliveryTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.ModularSourceTests()
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.setUp()

    def prepare(self, with_419=False, optional=False, sums=False):
        fixture = self.fixture
        fixture.fixture(with_419)
        if optional:
            fixture.options.app_source = fixture.root / 'app.tar.gz'
            fixture.options.app_source.write_bytes(fixtures.tar_bytes(
                {name: (offline.PROJECT / name).read_bytes() for name in fixture.inputs}))
            fixture.options.sbom = fixture.root / 'sbom.json'
            checksum = dict(algorithm='SHA256', checksumValue=offline.delivery.heap.sha(fixture.amr))
            fixture.options.sbom.write_text(json.dumps(dict(spdxVersion='SPDX-2.3',
                                                            packages=[dict(checksums=[checksum])])))
            extra = fixture.root / 'external-source.tar.gz'
            extra.write_bytes(fixtures.tar_bytes({'source.c': b'fixture, not a complete dependency'}))
            fixture.options.third_party_source = [extra]
        fixtures.pack.package(fixture.options)
        self.root = fixture.options.output_dir
        self.amr_sha = offline.delivery.heap.sha(fixture.amr)
        if sums:
            self.write_sums()

    def write_sums(self):
        (self.root / 'SHA256SUMS').write_text(''.join(
            offline.delivery.heap.sha(p) + '  ' + p.name + '\n'
            for p in sorted(self.root.iterdir()) if p.name not in ('SHA256SUMS', offline.INDEX)))

    def seal(self):
        return offline.seal(self.root, self.fixture.amr, self.amr_sha)

    def verify(self, pin=None):
        return offline.verify(self.root, self.fixture.amr, self.amr_sha,
                              pin or offline.delivery.heap.sha(self.root / offline.INDEX))

    def rewrite_envelope(self, change):
        path = self.root / offline.INDEX
        row = json.loads(path.read_bytes())
        change(row)
        path.write_bytes(offline.encode(row))

    def test_four_module_seal_verify_is_read_only_and_honestly_incomplete(self):
        self.prepare()
        sealed = self.seal()
        before = {p.name: p.read_bytes() for p in self.root.iterdir()}
        report = self.verify(sealed['index_sha256'])
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.root.iterdir()})
        self.assertTrue(report['amr_verified'])
        self.assertTrue(report['offline_inventory_verified'])
        self.assertEqual(len(report['modules_verified']), 4)
        self.assertEqual(report['delivery_status'], 'incomplete')
        self.assertIn('app_launch_inputs', report['incomplete_components'])
        self.assertIn('sbom_amr_checksum', report['incomplete_components'])
        self.assertEqual(report['components']['module_source_evidence']['status'], 'verified')
        self.assertFalse(report['sha256sums_verified'])
        for key in offline.LIMITS:
            self.assertIs(report[key], False)

    def test_five_modules_optional_sources_and_original_sums(self):
        self.prepare(with_419=True, optional=True, sums=True)
        original_sums = (self.root / 'SHA256SUMS').read_bytes()
        self.seal()
        report = self.verify()
        self.assertEqual(len(report['modules_verified']), 5)
        self.assertTrue(report['kernel419_snapshot_verified'])
        self.assertTrue(report['app_source_inputs_verified'])
        self.assertTrue(report['sbom_amr_checksum_verified'])
        self.assertTrue(report['sha256sums_verified'])
        self.assertEqual(report['third_party_assets_hashed'], 1)
        self.assertEqual(report['delivery_status'], 'incomplete')
        self.assertEqual(report['components']['third_party_correspondence']['status'], 'incomplete')
        self.assertNotIn('app_launch_inputs', report['incomplete_components'])
        self.assertEqual(original_sums, (self.root / 'SHA256SUMS').read_bytes())

    def test_every_asset_is_checked_and_additions_are_rejected(self):
        self.prepare(optional=True, sums=True)
        pin = self.seal()['index_sha256']
        for path in sorted(self.root.iterdir()):
            if path.name == offline.INDEX:
                continue
            raw = path.read_bytes()
            for action in ('remove', 'change'):
                if action == 'remove':
                    path.unlink()
                else:
                    path.write_bytes(raw + b'changed')
                expected = (r'^Missing source-index\.json$'
                            if path.name == offline.SOURCE_INDEX and action == 'remove' else 'inventory')
                with self.subTest(asset=path.name, action=action), self.assertRaisesRegex(ValueError, expected):
                    self.verify(pin)
                path.write_bytes(raw)
        extra = self.root / 'unexpected.txt'
        extra.write_bytes(b'not listed')
        with self.assertRaisesRegex(ValueError, 'inventory'):
            self.verify(pin)

    def test_amr_digest_not_version_selects_delivery(self):
        self.prepare()
        self.seal()
        with self.assertRaisesRegex(ValueError, 'another AMR'):
            offline.verify(self.root, self.fixture.amr, '0' * 64,
                           offline.delivery.heap.sha(self.root / offline.INDEX))
        self.fixture.amr.write_bytes(self.fixture.amr.read_bytes() + b'different AMR bytes, same version')
        with self.assertRaisesRegex(ValueError, 'AMR SHA256 mismatch'):
            self.verify()

    def test_failed_seal_does_not_write_index_or_change_source_index(self):
        self.prepare()
        original = (self.root / offline.SOURCE_INDEX).read_bytes()
        with self.assertRaisesRegex(ValueError, 'another AMR'):
            offline.seal(self.root, self.fixture.amr, '0' * 64)
        self.assertFalse((self.root / offline.INDEX).exists())
        self.assertEqual(original, (self.root / offline.SOURCE_INDEX).read_bytes())
        (self.root / 'SHA256SUMS').write_text('not valid checksums\n')
        with self.assertRaisesRegex(ValueError, 'SHA256SUMS mismatch'):
            self.seal()
        self.assertFalse((self.root / offline.INDEX).exists())

    def test_rehashed_manifest_cannot_bypass_source_or_amr_evidence(self):
        self.prepare()
        self.seal()
        source_path = self.root / offline.SOURCE_INDEX
        index = offline.delivery.load_index(source_path)
        path = self.root / index['module_controls']['file']
        path.write_bytes(fixtures.tar_bytes({'unrelated.c': b'not the module inputs'}))
        index['module_controls'].update(offline.describe(path))
        source_path.write_bytes(offline.encode(index))
        self.rewrite_envelope(lambda row: row.update(files=offline.inventory(self.root)))
        with self.assertRaisesRegex(ValueError, 'Unexpected module control'):
            self.verify()

    def test_forged_amr_fields_and_complete_claims_rejected_even_with_new_pin(self):
        self.prepare()
        self.seal()
        original = (self.root / offline.INDEX).read_bytes()
        for field, value in [('version', '9.9.9'), ('appid', 'wrong'), ('delivery_status', 'complete'),
                             ('limits', dict(offline.LIMITS, rights_confirmed=True)),
                             ('components', {'whole_product_source': {'status': 'verified'}})]:
            self.rewrite_envelope(lambda row: row.update({field: value}))
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.verify()
            (self.root / offline.INDEX).write_bytes(original)

    def test_trusted_index_pin_and_strict_metadata(self):
        self.prepare()
        pin = self.seal()['index_sha256']
        path = self.root / offline.INDEX
        original = path.read_bytes()
        path.write_bytes(original + b'\n')
        with self.assertRaisesRegex(ValueError, 'index SHA256 mismatch'):
            self.verify(pin)
        for name in ('../escape', '/absolute', offline.INDEX, 'https://invalid/source'):
            row = json.loads(original)
            row['files'][name] = dict(bytes=0, sha256='0' * 64)
            path.write_bytes(offline.encode(row))
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.verify()
        for raw in (b'{"schema": 1, "schema": 2}', b'x' * (offline.delivery.MAX_METADATA + 1)):
            path.write_bytes(raw)
            with self.assertRaises(ValueError):
                self.verify()

    def test_links_directories_special_files_and_overwrite_rejected(self):
        self.prepare()
        original = (self.root / offline.SOURCE_INDEX).read_bytes()
        source_path = self.root / offline.SOURCE_INDEX
        outside = self.fixture.root / 'original-index.json'
        outside.write_bytes(original)
        source_path.unlink()
        source_path.symlink_to(outside)
        with self.assertRaisesRegex(ValueError, 'linked/nonregular'):
            self.seal()
        source_path.unlink()
        source_path.write_bytes(original)
        extra = self.root / 'extra'
        for kind in ('directory', 'fifo', 'hardlink'):
            if kind == 'directory':
                extra.mkdir()
            elif kind == 'fifo':
                os.mkfifo(extra)
            else:
                os.link(outside, extra)
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                self.seal()
            extra.rmdir() if kind == 'directory' else extra.unlink()
        linked_root = self.fixture.root / 'linked-root'
        linked_root.symlink_to(self.root, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, 'real delivery directory'):
            offline.seal(linked_root, self.fixture.amr, self.amr_sha)
        target = self.root / offline.INDEX
        target.symlink_to(self.fixture.root / 'missing')
        with self.assertRaisesRegex(ValueError, 'already exists'):
            self.seal()
        target.unlink()
        self.seal()
        before = target.read_bytes()
        with self.assertRaisesRegex(ValueError, 'already exists'):
            self.seal()
        self.assertEqual(before, target.read_bytes())

    def test_cli_exit_codes_and_required_trust_arguments(self):
        self.prepare()
        base = ['--directory', str(self.root), '--amr', str(self.fixture.amr),
                '--expected-amr-sha256', self.amr_sha]
        output, error = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(offline.main(['seal', *base]), 0)
        report = json.loads(output.getvalue())
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(offline.main(['verify', *base, '--expected-index-sha256', report['index_sha256']]), 0)
        with contextlib.redirect_stderr(error):
            self.assertEqual(offline.main(['verify', *base, '--expected-index-sha256', '0' * 64]), 1)
            with self.assertRaises(SystemExit) as exc:
                offline.main(['verify', *base])
        self.assertEqual(exc.exception.code, 2)
        self.assertIn('SHA256 mismatch', error.getvalue())

    def test_build_composes_existing_builder_and_post_build_verifier(self):
        self.prepare(optional=True, sums=True)
        import build_source_companion as companion
        args = SimpleNamespace(amr=self.fixture.amr, expected_amr_sha256=self.amr_sha)
        with patch.object(companion, 'build', return_value=dict(index=str(self.root / offline.SOURCE_INDEX))) as build:
            with patch.object(offline, 'verify', wraps=offline.verify) as verify:
                report = offline.build(args)
                build.assert_called_once_with(args)
                verify.assert_called_once()
                self.assertTrue(verify.call_args.kwargs['check_current'])
        self.assertTrue(report['post_build_verified'])
        self.assertTrue(report['current_pins_checked'])
        self.assertEqual(report['delivery_status'], 'incomplete')

    def test_wrong_digest_does_not_invoke_builder(self):
        self.prepare()
        import build_source_companion as companion
        with patch.object(companion, 'build') as build:
            with self.assertRaisesRegex(ValueError, 'before companion build'):
                offline.build(SimpleNamespace(amr=self.fixture.amr, expected_amr_sha256='0' * 64))
            build.assert_not_called()

    def test_optimized_cli_rejected(self):
        completed = subprocess.run([sys.executable, '-B', '-O', str(Path(offline.__file__)), 'seal',
            '--directory', '/nonexistent', '--amr', '/nonexistent.amr', '--expected-amr-sha256', '0' * 64],
            capture_output=True, text=True, check=False)
        self.assertEqual(completed.returncode, 1)
        self.assertIn('Run without -O', completed.stderr)


if __name__ == '__main__':
    unittest.main()
