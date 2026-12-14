# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Exercise production reset-control admission without compiling or device IO."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import native_gpu_reset_control as control

SCRIPTS = str(control.PROJECT / 'chromium/scripts')
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)
import export_g17_stock_source as exporter

REVISION = 'acdf68dc443a7c9a68be769abc6cf4d85617f283'
REAL_KIT = control.KIT
REAL_RUN = subprocess.run
REAL_VERIFY = exporter.verify
REAL_SOURCE_PINS = control.source_pins


class ResetControlSourceBindingTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='reset-source-binding-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.kit = self.root / 'source-kit'
        self.kit.mkdir()
        self.upstream = {name: ('upstream ' + name + '\n').encode() for name in control.HEADERS}
        self.source = dict(target='g17-reset-refs', diagnostic_only=False,
            upstream=dict(revision=REVISION),
            module_hashes={name: pin['sha256'] for name, pin in control.pins().items()})
        self.binary = self.root / 'gpu-reset-control'
        self.binary.write_bytes(b'ELF IO is checked separately by the real inspector')
        for name, data in self.upstream.items():
            path = self.root / 'uapi' / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        self.receipt = self.root / 'reset-control-build.json'
        self.row = dict(kind='normal-gpu-reset-control-build-v1',
            source_sha256=control.digest(control.PROJECT / 'tools/diagnostics/pen_gpu_reset_control.c'),
            builder_sha256=control.digest(Path(control.__file__)),
            profile_sha256=control.digest(control.PROJECT / 'chromium/runtime/pen-gpu-stock-profile.h'),
            abi_inspector_sha256=control.digest(control.PROJECT / 'scripts/verify_elf_abi.mjs'),
            binary_sha256=control.digest(self.binary), normal_module_pins=control.pins(),
            revision=REVISION, headers={name: hashlib.sha256(data).hexdigest()
                for name, data in self.upstream.items()}, needed=['libc.so.6'],
            hardware_accepted=False, retirement_accepted=False)
        self.binding = {}
        self.write_source()
        self.write_receipt()
        self.verify = self.enter(patch.object(exporter, 'verify', return_value=dict(
            verified=True, diagnostic_only=False)))
        self.enter(patch.object(control, 'KIT', self.kit))
        self.enter(patch.object(control, 'source_pins', return_value=self.binding))
        self.elf = self.enter(patch.object(control, 'inspect_elf', return_value=['libc.so.6']))
        self.run = self.enter(patch.object(control.subprocess, 'run', side_effect=self.external_io))

    def enter(self, context):
        value = context.start()
        self.addCleanup(context.stop)
        return value

    def write_source(self):
        data = (json.dumps(self.source, indent=2) + '\n').encode()
        (self.kit / 'SOURCE-MANIFEST.json').write_bytes(data)
        self.binding.update(manifest_sha256=hashlib.sha256(data).hexdigest())
        self.row['source_kit_manifest_sha256'] = self.binding['manifest_sha256']

    def write_receipt(self):
        # Deliberately noncanonical whitespace must survive successful/failed admission.
        self.receipt.write_text('  ' + json.dumps(self.row, indent=3) + '\n\n')

    def external_io(self, command, **kwargs):
        if command == ['node', str(control.PROJECT / 'scripts/verify_elf_abi.mjs'), str(self.binary)]:
            return subprocess.CompletedProcess(command, 0)
        prefix = ['git', '--git-dir=' + str(self.kit / 'reference.git'), 'show']
        if command[:3] == prefix:
            relative = command[3].removeprefix(REVISION + ':include/uapi/gpu/arm/bifrost/')
            self.assertIn(relative, self.upstream, 'Unexpected Git revision/path')
            self.assertTrue(kwargs['check'])
            return subprocess.CompletedProcess(command, 0, stdout=self.upstream[relative])
        self.fail('Unexpected external IO: ' + repr(command))

    def validate(self, **kwargs):
        original = self.receipt.read_bytes()
        try:
            return control.validate_tool(self.binary, **kwargs)
        finally:
            self.assertEqual(self.receipt.read_bytes(), original, 'Admission rewrote the receipt')

    def test_valid_default_kit_calls_exporter_and_reads_all_upstream_headers(self):
        self.assertEqual(self.validate(), self.row)
        self.verify.assert_called_once_with(self.kit)
        git_calls = [call for call in self.run.call_args_list if call.args[0][0] == 'git']
        self.assertEqual(len(git_calls), len(control.HEADERS))
        self.assertEqual({call.args[0][3] for call in git_calls}, {
            REVISION + ':include/uapi/gpu/arm/bifrost/' + name for name in control.HEADERS})

    def test_explicit_matching_kit_does_not_require_the_default_path(self):
        with patch.object(control, 'KIT', self.root / 'missing-default'):
            self.assertEqual(self.validate(kit=self.kit), self.row)
        self.verify.assert_called_once_with(self.kit)

    def test_header_and_receipt_tampered_together_are_rejected(self):
        for name in control.HEADERS:
            with self.subTest(header=name):
                data = self.upstream[name] + b'tampered\n'
                (self.root / 'uapi' / name).write_bytes(data)
                self.row['headers'][name] = hashlib.sha256(data).hexdigest()
                self.write_receipt()
                with self.assertRaises(AssertionError):
                    self.validate()
                (self.root / 'uapi' / name).write_bytes(self.upstream[name])
                self.row['headers'][name] = hashlib.sha256(self.upstream[name]).hexdigest()

    def test_wrong_or_missing_receipt_revision_is_rejected(self):
        for revision in ('0' * 40, '', None):
            with self.subTest(revision=revision):
                self.row['revision'] = revision
                self.write_receipt()
                with self.assertRaises(AssertionError):
                    self.validate()
        self.row.pop('revision')
        self.write_receipt()
        with self.assertRaises((AssertionError, KeyError)):
            self.validate()

    def test_wrong_kit_manifest_is_not_accepted_by_receipt_claim(self):
        (self.kit / 'SOURCE-MANIFEST.json').write_text('{}')
        with self.assertRaises(AssertionError):
            self.validate()

    def test_explicit_old_or_wrong_kit_cannot_use_the_valid_default(self):
        old = self.root / 'old-kit'
        old.mkdir()
        (old / 'SOURCE-MANIFEST.json').write_text('{}')
        with self.assertRaises(AssertionError):
            self.validate(kit=old)

    def test_missing_default_kit_has_no_fallback_to_an_available_kit(self):
        with patch.object(control, 'KIT', self.root / 'missing-default'):
            with self.assertRaises(FileNotFoundError):
                self.validate()

    def test_explicit_missing_kit_has_no_fallback_to_valid_default(self):
        with self.assertRaises(FileNotFoundError):
            self.validate(kit=self.root / 'missing-explicit')

    def test_exporter_payload_or_git_integrity_failure_is_not_ignored(self):
        self.verify.side_effect = ValueError('Source payload hash/mode mismatch')
        with self.assertRaisesRegex(ValueError, 'Source payload'):
            self.validate()
        self.run.assert_not_called()
        self.elf.assert_not_called()

    def test_exporter_must_confirm_verified_and_normal_scope(self):
        for value in (dict(verified=False, diagnostic_only=False),
                dict(verified=True, diagnostic_only=True)):
            with self.subTest(value=value):
                self.verify.return_value = value
                with self.assertRaises(AssertionError):
                    self.validate()
        self.run.assert_not_called()

    def test_prior_success_does_not_cache_acceptance_of_changed_kit(self):
        self.validate()
        self.verify.side_effect = ValueError('Changed source payload')
        with self.assertRaisesRegex(ValueError, 'Changed source'):
            self.validate()
        self.assertEqual(self.verify.call_count, 2)

    def test_diagnostic_target_flag_or_wrong_module_cohort_is_rejected(self):
        original = copy.deepcopy(self.source)
        for field, value in (('target', 'g17-reset-fault'), ('diagnostic_only', True),
                ('module_hashes', {name: '0' * 64 for name in original['module_hashes']})):
            with self.subTest(field=field):
                self.source = dict(original, **{field: value})
                self.write_source()
                self.write_receipt()
                with self.assertRaises(AssertionError):
                    self.validate()

    def test_incomplete_extra_or_malformed_receipt_header_set_is_rejected(self):
        original = self.row['headers']
        for headers in ({}, {name: value for name, value in original.items()
                if name != control.HEADERS[0]}, dict(original, foreign='0' * 64), [], None):
            with self.subTest(headers=headers):
                self.row['headers'] = headers
                self.write_receipt()
                with self.assertRaises(AssertionError):
                    self.validate()

    def test_missing_staged_header_is_rejected(self):
        (self.root / 'uapi' / control.HEADERS[0]).unlink()
        with self.assertRaises(FileNotFoundError):
            self.validate()

    def test_receipt_header_digest_must_match_actual_upstream_bytes(self):
        self.row['headers'][control.HEADERS[0]] = '0' * 64
        self.write_receipt()
        with self.assertRaises(AssertionError):
            self.validate()

    def test_upstream_git_read_failure_is_not_ignored(self):
        self.run.side_effect = subprocess.CalledProcessError(128, ['git', 'show'])
        with self.assertRaises(subprocess.CalledProcessError):
            self.validate()
        self.elf.assert_not_called()

    def test_absent_source_selection_has_no_implicit_retired_kit(self):
        with patch.object(control, 'KIT', None):
            with self.assertRaisesRegex(AssertionError, 'no retired-kit fallback'):
                self.validate()
        self.verify.assert_not_called()
        self.run.assert_not_called()

    @unittest.skipUnless(REAL_KIT is not None and REAL_KIT.is_dir(), 'Explicit matching normal kit unavailable')
    def test_real_kit_runs_exporter_without_copying_git_or_building_actor(self):
        source = json.loads((REAL_KIT / 'SOURCE-MANIFEST.json').read_text())
        self.row['source_kit_manifest_sha256'] = control.digest(REAL_KIT / 'SOURCE-MANIFEST.json')
        self.row['revision'] = source['upstream']['revision']
        for name in control.HEADERS:
            data = REAL_RUN(['git', '--git-dir=' + str(REAL_KIT / 'reference.git'), 'show',
                self.row['revision'] + ':include/uapi/gpu/arm/bifrost/' + name],
                check=True, capture_output=True, timeout=30).stdout
            (self.root / 'uapi' / name).write_bytes(data)
            self.row['headers'][name] = hashlib.sha256(data).hexdigest()
        self.write_receipt()
        def real_io(command, **kwargs):
            if command[0] == 'git':
                return REAL_RUN(command, **kwargs)
            return self.external_io(command, **kwargs)
        with patch.object(exporter, 'verify', wraps=REAL_VERIFY) as verify, \
                patch.object(control, 'source_pins', REAL_SOURCE_PINS):
            self.run.side_effect = real_io
            self.assertEqual(self.validate(kit=REAL_KIT), self.row)
            verify.assert_called_once_with(REAL_KIT)


if __name__ == '__main__':
    unittest.main()
