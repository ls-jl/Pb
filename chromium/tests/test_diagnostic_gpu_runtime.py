# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Admission tests without builds/device IO; optional private fixtures are not hardware acceptance.

Artifact-backed cases skip when default /srv fixtures are unavailable. An explicit
PEN_DIAGNOSTIC_OWNER_BUILD is a strict input: missing/malformed owners must fail.
Self-contained API rejection and fixture-availability tests always run.

Historical positives use hash-verified, read-only source data, never historical
Python code. They do not authorize the sealed owner against the live PROJECT;
LiveDiagnosticOwnerRejectionTests exercises that separate refusal explicitly.
"""
import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT/'chromium'))
import gpu_owner_inputs as inputs
from diagnostic_gpu_history_fixture import (
    RECEIPT_SHA, BINARY_SHA, NORMAL_PROFILE, NORMAL_PROFILE_SHA,
    historical_project, historical_owner_context,
)
import project_history_fixtures as history

OWNER = Path(os.environ.get('PEN_DIAGNOSTIC_OWNER_BUILD',
    '/srv/Pb-build/Pb/native-gpu-owner/owner-kv4x6hfg'))
# Archived/default caches are optional. Qualification supplies a current,
# explicit normal cohort and must fail, not silently skip, if it is missing.
NORMAL = Path(os.environ.get('PEN_NORMAL_GPU_RUNTIME',
    '/srv/Pb-build/Pb/runtimes/pen-m150-e6fc82ad5800-65ee210818501637'))
OWNER_RECEIPT = 'share/licenses/pen-gpu-kernel/OWNER-BUILD.json'
REJECT = (AssertionError, FileNotFoundError, ValueError)


def artifact_build(owner, normal, *, explicit_owner):
    def unavailable(path, error, explicit=False, selector='PEN_DIAGNOSTIC_OWNER_BUILD'):
        message = 'GPU qualification fixture unavailable: '+str(path)
        if explicit:
            raise AssertionError('Explicit '+selector+' invalid: '+message) from error
        raise unittest.SkipTest(message+'; optional artifact tests skipped, not hardware acceptance') from error

    data = {}
    for name in ('build-manifest.json', 'pen-gpu-owner'):
        path = owner/name
        try:
            data[name] = path.read_bytes()
        except (FileNotFoundError, PermissionError) as error:
            unavailable(path, error, explicit_owner)
    assert hashlib.sha256(data['build-manifest.json']).hexdigest() == RECEIPT_SHA, 'Malformed sealed owner fixture receipt'
    assert hashlib.sha256(data['pen-gpu-owner']).hexdigest() == BINARY_SHA, 'Malformed sealed owner fixture binary'
    build = json.loads(data['build-manifest.json'])
    if explicit_owner:
        # Validate the override before considering optional default fixtures, so
        # their absence cannot mask malformed artifacts. This is historical
        # fixture validation, not live deployment admission of the stale owner.
        with historical_owner_context(data['build-manifest.json'], data['pen-gpu-owner']):
            inputs.diagnostic_owner_candidate(owner, build['stock_inputs'])
    stock = build['stock_inputs']
    required = [normal/'libexec/pen-gpu-owner', normal/inputs.SOURCE_MANIFEST,
        *(normal/'gpu/modules/5.10.160'/name for name in inputs.pins()),
        Path(stock['source_root'])/'SOURCE-MANIFEST.json',
        *(Path(row['path']) for row in stock['modules'].values()), Path(build['compiler']['path'])]
    for path in required:
        try:
            with path.open('rb') as stream:
                stream.read(1)
        except (FileNotFoundError, PermissionError) as error:
            unavailable(path, error, os.environ.get('PEN_NORMAL_GPU_RUNTIME') == str(normal),
                        'PEN_NORMAL_GPU_RUNTIME')
    return build


class DiagnosticRuntimeTests(unittest.TestCase):
    """Frozen artifact boundaries in its exact historical source-data context."""
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='pen-diagnostic-runtime-')
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.root = self.base/'runtime'
        self.root.mkdir(mode=0o700)
        self.build = artifact_build(OWNER, NORMAL, explicit_owner='PEN_DIAGNOSTIC_OWNER_BUILD' in os.environ)
        self.historical = historical_project(self.base/'historical-project', self.build)
        context = patch.object(inputs, 'PROJECT', self.historical)
        context.start()
        self.addCleanup(context.stop)
        self.stock = copy.deepcopy(self.build['stock_inputs'])

    def put(self, name, data, mode=0o644):
        path = self.root/name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        path.chmod(mode)
        return path

    def fixture(self, diagnostic=True):
        stock = copy.deepcopy(self.stock)
        policy = inputs.DIAGNOSTIC_POLICY if diagnostic else inputs.STOCK_POLICY
        if not diagnostic:
            stock.update(kind=policy, modules=inputs.pins(),
                source_delivery=dict(inputs.source_pins(), path=inputs.SOURCE_MANIFEST))
        self.put('gpu-owner-protocol', b'native-v1\n')
        self.put('gpu-kernel-policy', (policy+'\n').encode())
        self.put('libexec/pen-gpu-owner', ((OWNER/'pen-gpu-owner') if diagnostic else
            (NORMAL/'libexec/pen-gpu-owner')).read_bytes(), 0o755)
        source = Path(self.stock['source_root'])/'SOURCE-MANIFEST.json' if diagnostic else NORMAL/inputs.SOURCE_MANIFEST
        self.put(inputs.SOURCE_MANIFEST, source.read_bytes())
        for name in stock['modules']:
            origin = Path(self.stock['modules'][name]['path']) if diagnostic else NORMAL/'gpu/modules/5.10.160'/name
            self.put('gpu/modules/5.10.160/'+name, origin.read_bytes())
        manifest = dict(engine='pen_browser', distribution_variant='gpu-private', gpu_owner_protocol='native-v1',
            gpu_kernel_policy=policy, stock_gpu_inputs=stock)
        if diagnostic:
            self.put(OWNER_RECEIPT, (OWNER/'build-manifest.json').read_bytes())
            manifest['diagnostic_gpu_owner'] = dict(path=OWNER_RECEIPT, manifest_sha256=RECEIPT_SHA, binary_sha256=BINARY_SHA)
        return manifest

    def owner_copy(self):
        directory = self.base/'owner'
        directory.mkdir(mode=0o700)
        for name in ('pen-gpu-owner', 'build-manifest.json'):
            shutil.copyfile(OWNER/name, directory/name)
            (directory/name).chmod(0o755 if name == 'pen-gpu-owner' else 0o644)
        return directory

    def project_copy(self):
        project = self.base/'project'
        for name in (*self.build['sources'], NORMAL_PROFILE):
            target = project/name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(self.historical/name, target)
        return project

    def test_historical_source_data_is_exact_read_only_and_not_an_imported_verifier(self):
        self.assertEqual(Path(inputs.__file__).resolve(), PROJECT/'chromium/gpu_owner_inputs.py')
        self.assertEqual(inputs.PROJECT, self.historical)
        self.assertEqual(self.historical.stat().st_mode & 0o777, 0o555)
        expected = dict(self.build['sources'], **{NORMAL_PROFILE:NORMAL_PROFILE_SHA})
        actual = {p.relative_to(self.historical).as_posix(): inputs.sha(p)
                  for p in self.historical.rglob('*') if p.is_file()}
        self.assertEqual(actual, expected)
        for path in self.historical.rglob('*'):
            self.assertEqual(path.stat().st_mode & 0o777, 0o555 if path.is_dir() else 0o444)
        with patch.object(inputs, 'PROJECT', PROJECT):
            normal_pins = inputs.pins()
        self.assertEqual(inputs.pins(), normal_pins)

    def test_sealed_candidate_and_runtime_accept_only_the_explicit_diagnostic_api(self):
        metadata = inputs.diagnostic_owner_candidate(OWNER, self.stock)
        self.assertEqual(metadata, dict(path=OWNER_RECEIPT, manifest_sha256=RECEIPT_SHA, binary_sha256=BINARY_SHA))
        manifest = self.fixture()
        inputs.verify_diagnostic_runtime(self.root, manifest)
        self.assertEqual(hashlib.sha256((self.root/OWNER_RECEIPT).read_bytes()).hexdigest(), RECEIPT_SHA)
        source = json.loads((self.root/inputs.SOURCE_MANIFEST).read_bytes())
        self.assertEqual(source['runtime_module_binding'], 'unpackaged-modules')
        self.assertTrue(source['diagnostic_only'])
        with self.assertRaises(REJECT):inputs.verify_runtime(self.root, manifest)

    def test_normal_runtime_stays_normal_and_is_rejected_by_diagnostic_api(self):
        manifest = self.fixture(diagnostic=False)
        inputs.verify_runtime(self.root, manifest)
        with self.assertRaises(REJECT):inputs.verify_diagnostic_runtime(self.root, manifest)

    def test_normal_admission_rejects_diagnostic_owner_even_after_complete_relabel(self):
        manifest = self.fixture(diagnostic=False)
        self.put('libexec/pen-gpu-owner', (OWNER/'pen-gpu-owner').read_bytes(), 0o755)
        with self.assertRaisesRegex(AssertionError, 'Diagnostic'):
            inputs.verify_runtime(self.root, manifest)
        manifest.update(gpu_kernel_policy='existing-device-only', stock_gpu_inputs=None)
        (self.root/'gpu-kernel-policy').unlink()
        with self.assertRaisesRegex(AssertionError, 'Diagnostic'):
            inputs.verify_runtime(self.root, manifest)

    def test_normal_rejects_actual_receipt_without_descriptor_and_nonsealed_policy_literal(self):
        manifest = self.fixture(diagnostic=False)
        self.put(OWNER_RECEIPT, (OWNER/'build-manifest.json').read_bytes())
        with self.assertRaisesRegex(AssertionError, 'Diagnostic'):
            inputs.verify_runtime(self.root, manifest)
        receipt = self.root/OWNER_RECEIPT
        receipt.unlink();receipt.symlink_to('absent-owner-receipt')
        with self.assertRaisesRegex(AssertionError, 'Diagnostic'):
            inputs.verify_runtime(self.root, manifest)
        receipt.unlink()
        with self.assertRaisesRegex(AssertionError, 'Diagnostic'):
            inputs.verify_runtime(self.root, dict(manifest,diagnostic_gpu_owner=None))
        self.put('libexec/pen-gpu-owner', (OWNER/'pen-gpu-owner').read_bytes()+b'not-the-sealed-hash', 0o755)
        with self.assertRaisesRegex(AssertionError, 'Diagnostic'):
            inputs.verify_runtime(self.root, manifest)

    def test_diagnostic_policy_source_and_cohort_cannot_be_mixed_or_relabelled(self):
        manifest = self.fixture()
        for name, value in (('gpu_kernel_policy', inputs.STOCK_POLICY), ('engine', 'content_shell'),
                ('distribution_variant', 'cpu-clean'), ('gpu_owner_protocol', None)):
            with self.subTest(field=name), self.assertRaises(REJECT):
                inputs.verify_diagnostic_runtime(self.root, dict(manifest, **{name:value}))
        for key in ('kind', 'source_delivery', 'hardware_fault_paths_accepted', 'public_release_accepted'):
            bad = copy.deepcopy(manifest)
            bad['stock_gpu_inputs'][key] = (inputs.STOCK_POLICY if key == 'kind' else
                dict(inputs.source_pins(), path=inputs.SOURCE_MANIFEST) if key == 'source_delivery' else True)
            with self.subTest(stock=key), self.assertRaises(REJECT):inputs.verify_diagnostic_runtime(self.root, bad)
        bad = copy.deepcopy(manifest)
        bad['stock_gpu_inputs']['modules']['bifrost_kbase.ko'] = inputs.pins()['bifrost_kbase.ko']
        with self.assertRaises(REJECT):inputs.verify_diagnostic_runtime(self.root, bad)
        self.put('gpu/modules/5.10.160/bifrost_kbase.ko', (NORMAL/'gpu/modules/5.10.160/bifrost_kbase.ko').read_bytes())
        with self.assertRaises(REJECT):inputs.verify_diagnostic_runtime(self.root, manifest)

    def test_extra_and_missing_modules_and_legacy_shell_cannot_enter_diagnostic_runtime(self):
        manifest = self.fixture()
        extra = self.put('gpu/modules/5.10.160/foreign.ko', b'foreign')
        with self.assertRaises(REJECT):inputs.verify_diagnostic_runtime(self.root, manifest)
        extra.unlink()
        module = self.root/'gpu/modules/5.10.160/pen_gpu_power.ko'
        data = module.read_bytes();module.unlink()
        with self.assertRaises(REJECT):inputs.verify_diagnostic_runtime(self.root, manifest)
        self.put('gpu/modules/5.10.160/pen_gpu_power.ko', data)
        for name in ('runtime/gpu-session.sh', 'runtime/gpu-runtime.sh'):
            path = self.root/name
            path.parent.mkdir(exist_ok=True)
            path.symlink_to('missing-shell-owner')
            with self.subTest(shell=name), self.assertRaises(REJECT):inputs.verify_diagnostic_runtime(self.root, manifest)
            path.unlink()

    def test_wrong_source_manifest_and_rewritten_unpackaged_designation_are_rejected(self):
        manifest = self.fixture()
        path = self.root/inputs.SOURCE_MANIFEST
        original = path.read_bytes()
        variants = [(NORMAL/inputs.SOURCE_MANIFEST).read_bytes()]
        for key, value in (('runtime_module_binding', 'verified-runtime-files'), ('diagnostic_only', False),
                           ('target', 'g17-reset-refs')):
            source = json.loads(original)
            source[key] = value
            variants.append(json.dumps(source).encode())
        for data in variants:
            with self.subTest(source=data[:80]):
                path.write_bytes(data)
                with self.assertRaises(REJECT):inputs.verify_diagnostic_runtime(self.root, manifest)

    def test_normal_owner_cannot_be_relabelled_as_diagnostic_or_pass_candidate(self):
        manifest = self.fixture()
        self.put('libexec/pen-gpu-owner', (NORMAL/'libexec/pen-gpu-owner').read_bytes(), 0o755)
        manifest['diagnostic_gpu_owner']['binary_sha256'] = inputs.sha(self.root/'libexec/pen-gpu-owner')
        with self.assertRaises(REJECT):inputs.verify_diagnostic_runtime(self.root, manifest)
        directory = self.owner_copy()
        shutil.copyfile(NORMAL/'libexec/pen-gpu-owner', directory/'pen-gpu-owner')
        with self.assertRaises(REJECT):inputs.diagnostic_owner_candidate(directory, self.stock)

    def test_missing_or_changed_owner_receipt_and_forged_metadata_are_rejected(self):
        manifest = self.fixture()
        for metadata in (None, {}, dict(manifest['diagnostic_gpu_owner'], path='../OWNER-BUILD.json'),
                dict(manifest['diagnostic_gpu_owner'], manifest_sha256='0'*64),
                dict(manifest['diagnostic_gpu_owner'], binary_sha256='0'*64)):
            with self.subTest(metadata=metadata), self.assertRaises(REJECT):
                inputs.verify_diagnostic_runtime(self.root, dict(manifest, diagnostic_gpu_owner=metadata))
        receipt = self.root/OWNER_RECEIPT
        original = receipt.read_bytes()
        receipt.unlink()
        with self.assertRaises(REJECT):inputs.verify_diagnostic_runtime(self.root, manifest)
        for change in ('define', 'compiler', 'gate', 'sources', 'cohort'):
            record = json.loads(original)
            if change == 'define':record['command'].remove('-DPEN_GPU_DIAGNOSTIC_OWNER=1')
            elif change == 'compiler':record['compiler']['sha256'] = '0'*64
            elif change == 'gate':record['hardware_accepted'] = True
            elif change == 'sources':record['sources_unchanged'] = False
            else:record['stock_inputs']['kind'] = inputs.STOCK_POLICY
            data = json.dumps(record).encode()
            self.put(OWNER_RECEIPT, data)
            bad = copy.deepcopy(manifest)
            bad['diagnostic_gpu_owner']['manifest_sha256'] = hashlib.sha256(data).hexdigest()
            with self.subTest(change=change), self.assertRaises(REJECT):inputs.verify_diagnostic_runtime(self.root, bad)

    def test_packaged_files_cannot_be_writable_symlinked_or_hidden_behind_linked_parent(self):
        manifest = self.fixture()
        names = ['gpu-owner-protocol', 'gpu-kernel-policy', 'libexec/pen-gpu-owner', OWNER_RECEIPT,
                 inputs.SOURCE_MANIFEST, *('gpu/modules/5.10.160/'+name for name in self.stock['modules'])]
        for name in names:
            path = self.root/name
            mode = path.stat().st_mode & 0o777
            path.chmod(mode | 0o020)
            with self.subTest(writable=name), self.assertRaises(REJECT):inputs.verify_diagnostic_runtime(self.root, manifest)
            path.chmod(mode)
            saved = path.with_name(path.name+'.saved')
            path.rename(saved);path.symlink_to(saved.name)
            with self.subTest(symlink=name), self.assertRaises(REJECT):inputs.verify_diagnostic_runtime(self.root, manifest)
            path.unlink();saved.rename(path)
        directory = self.root/'libexec'
        saved = self.root/'original-libexec'
        directory.rename(saved);directory.symlink_to(saved.name)
        with self.assertRaises(REJECT):inputs.verify_diagnostic_runtime(self.root, manifest)

    def test_stale_owner_or_changed_compiled_inputs_fail_but_new_assembly_glue_is_not_a_rebuild(self):
        manifest = self.fixture()
        project = self.project_copy()
        with patch.object(inputs, 'PROJECT', project):
            glue = project/'chromium/gpu_owner_inputs.py'
            glue.write_bytes(glue.read_bytes()+b'\n# Assembly verifier, not compiled C.\n')
            inputs.verify_diagnostic_runtime(self.root, manifest)
            for name in self.build['sources']:
                if name == 'chromium/gpu_owner_inputs.py':continue
                path = project/name
                original = path.read_bytes()
                path.write_bytes(original+b'\n')
                with self.subTest(compiled_or_builder=name), self.assertRaises(REJECT):
                    inputs.verify_diagnostic_runtime(self.root, manifest)
                with self.assertRaises(REJECT):inputs.diagnostic_owner_candidate(OWNER, self.stock)
                path.write_bytes(original)
        worker = self.root/'libexec/pen-gpu-owner'
        worker.write_bytes(worker.read_bytes()+b'stale')
        with self.assertRaises(REJECT):inputs.verify_diagnostic_runtime(self.root, manifest)

    def test_candidate_receipt_and_binary_boundaries_and_stock_metadata(self):
        directory = self.owner_copy()
        inputs.diagnostic_owner_candidate(directory, self.stock)
        for name in ('build-manifest.json', 'pen-gpu-owner'):
            path = directory/name
            data, mode = path.read_bytes(), path.stat().st_mode & 0o777
            path.write_bytes(data+b'changed')
            with self.subTest(changed=name), self.assertRaises(REJECT):inputs.diagnostic_owner_candidate(directory, self.stock)
            path.write_bytes(data);path.chmod(mode | 0o002)
            with self.subTest(writable=name), self.assertRaises(REJECT):inputs.diagnostic_owner_candidate(directory, self.stock)
            path.chmod(mode)
            saved = path.with_name(name+'.saved')
            path.rename(saved);path.symlink_to(saved.name)
            with self.subTest(symlink=name), self.assertRaises(REJECT):inputs.diagnostic_owner_candidate(directory, self.stock)
            path.unlink();saved.rename(path)
        bad = copy.deepcopy(self.stock)
        bad['modules']['bifrost_kbase.ko'] = inputs.pins()['bifrost_kbase.ko']
        with self.assertRaises(REJECT):inputs.diagnostic_owner_candidate(directory, bad)

    def test_current_compiler_must_still_match_sealed_provenance(self):
        manifest = self.fixture()
        actual_sha = inputs.sha
        compiler = Path(self.build['compiler']['path'])
        def provider(path):
            return '0'*64 if Path(path) == compiler else actual_sha(path)
        with patch.object(inputs, 'sha', side_effect=provider):
            with self.assertRaises(REJECT):inputs.diagnostic_owner_candidate(OWNER, self.stock)
            with self.assertRaises(REJECT):inputs.verify_diagnostic_runtime(self.root, manifest)


class HistoricalSourceFixtureTests(unittest.TestCase):
    """Source-data integrity is mandatory even without optional sealed artifacts."""
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='pen-history-source-')
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name)
        self.build = dict(sources={name: row['sha256']
            for name, row in history.baseline('diagnostic-owner').items()
            if name != NORMAL_PROFILE})

    def test_all_exported_source_bytes_match_provenance(self):
        for group in ('thermal-ceiling', 'retired-callback', 'diagnostic-owner'):
            for name, row in history.baseline(group).items():
                with self.subTest(group=group, name=name):
                    self.assertEqual(row['path'], name)
                    self.assertRegex(row['revision'], r'^[0-9a-f]{40}$')
                    self.assertEqual(hashlib.sha256(history.source_bytes(group, name)).hexdigest(), row['sha256'])

    def test_snapshot_is_exact_read_only_data_without_git_or_old_imports(self):
        with patch.object(subprocess, 'check_output', side_effect=AssertionError('Unexpected Git dependency')):
            source = historical_project(self.base/'project', self.build)
        self.assertEqual(Path(inputs.__file__).resolve(), PROJECT/'chromium/gpu_owner_inputs.py')
        self.assertEqual(inputs.PROJECT, PROJECT)
        self.assertEqual(source.stat().st_mode & 0o777, 0o555)
        expected = dict(self.build['sources'], **{NORMAL_PROFILE: NORMAL_PROFILE_SHA})
        self.assertEqual({p.relative_to(source).as_posix(): inputs.sha(p)
            for p in source.rglob('*') if p.is_file()}, expected)
        for path in source.rglob('*'):
            self.assertEqual(path.stat().st_mode & 0o777, 0o555 if path.is_dir() else 0o444)

    def test_changed_fixture_manifest_fails(self):
        path = self.base/'changed.json'
        path.write_bytes(history.FIXTURE.read_bytes()+b' ')
        with patch.object(history, 'FIXTURE', path), self.assertRaisesRegex(
                AssertionError, 'Project baseline fixture hash mismatch'):
            history.baseline('diagnostic-owner')

    def test_missing_or_changed_historical_blobs_fail_instead_of_skipping(self):
        for failure in (FileNotFoundError('missing source fixture'),
                        PermissionError('unreadable source fixture')):
            with self.subTest(failure=type(failure).__name__), \
                 patch('diagnostic_gpu_history_fixture.source_bytes', side_effect=failure):
                with self.assertRaisesRegex(AssertionError, 'Historical source blob unavailable'):
                    historical_project(self.base/'unavailable-project', self.build)
        with patch('diagnostic_gpu_history_fixture.source_bytes', return_value=b'changed'):
            with self.assertRaisesRegex(AssertionError, 'Historical source hash mismatch'):
                historical_project(self.base/'changed-project', self.build)
        altered = copy.deepcopy(self.build)
        altered['sources']['unexpected.cc'] = '0'*64
        with self.assertRaisesRegex(AssertionError, 'Unexpected historical source inventory'):
            historical_project(self.base/'unexpected-project', altered)
        self.assertFalse(any((self.base/name).exists() for name in
            ('unavailable-project', 'changed-project', 'unexpected-project')))


class LiveDiagnosticOwnerRejectionTests(unittest.TestCase):
    """The old artifact is not deployable against the changed live sources."""
    put = DiagnosticRuntimeTests.put
    fixture = DiagnosticRuntimeTests.fixture

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='pen-diagnostic-live-rejection-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)/'runtime'
        self.root.mkdir(mode=0o700)
        self.build = artifact_build(OWNER, NORMAL,
            explicit_owner='PEN_DIAGNOSTIC_OWNER_BUILD' in os.environ)
        self.stock = copy.deepcopy(self.build['stock_inputs'])
        self.assertEqual(inputs.PROJECT, PROJECT)

    def test_live_current_project_rejects_old_explicit_candidate(self):
        name = 'chromium/runtime/pen-gpu-owner.cc'
        self.assertNotEqual(inputs.sha(PROJECT/name), self.build['sources'][name])
        with self.assertRaisesRegex(AssertionError,
                'Diagnostic owner compiled source/build provenance changed: '+name):
            inputs.diagnostic_owner_candidate(OWNER, self.stock)

    def test_live_current_project_rejects_old_packaged_diagnostic_owner(self):
        manifest = self.fixture()
        with self.assertRaisesRegex(AssertionError,
                'Diagnostic owner compiled source/build provenance changed: chromium/runtime/pen-gpu-owner.cc'):
            inputs.verify_diagnostic_runtime(self.root, manifest)

    def test_live_normal_admission_remains_separate_from_historical_diagnostics(self):
        manifest = self.fixture(diagnostic=False)
        inputs.verify_runtime(self.root, manifest)
        with self.assertRaises(REJECT):
            inputs.verify_diagnostic_runtime(self.root, manifest)


class DiagnosticRuntimeApiTests(unittest.TestCase):
    """No /srv artifact or compiler installation required."""
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='pen-diagnostic-api-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def test_normal_rejects_diagnostic_metadata_and_actual_receipt_without_protocol(self):
        for descriptor in (None, {}, dict(path=OWNER_RECEIPT)):
            with self.subTest(descriptor=descriptor), self.assertRaisesRegex(AssertionError, 'Diagnostic'):
                inputs.verify_runtime(self.root, dict(diagnostic_gpu_owner=descriptor))
        path = self.root/OWNER_RECEIPT
        path.parent.mkdir(parents=True)
        path.write_text('{}')
        with self.assertRaisesRegex(AssertionError, 'Diagnostic'):inputs.verify_runtime(self.root, {})

    def test_explicit_diagnostic_api_rejects_ordinary_manifest_without_artifacts(self):
        for manifest in ({}, dict(engine='pen_browser', distribution_variant='gpu-private',
                                  gpu_owner_protocol='native-v1', gpu_kernel_policy=inputs.STOCK_POLICY)):
            with self.subTest(manifest=manifest), self.assertRaises(AssertionError):
                inputs.verify_diagnostic_runtime(self.root, manifest)

    def test_unsealed_candidate_fails_without_external_artifacts(self):
        stock = dict(kind=inputs.DIAGNOSTIC_POLICY, modules=inputs.pins(diagnostic=True),
            source_delivery=dict(inputs.source_pins(diagnostic=True), path=inputs.SOURCE_MANIFEST),
            hardware_fault_paths_accepted=False, public_release_accepted=False)
        binary = self.root/'pen-gpu-owner'
        binary.write_bytes(b'not the sealed ELF');binary.chmod(0o755)
        (self.root/'build-manifest.json').write_text('{}')
        with self.assertRaisesRegex(AssertionError, 'Unsealed diagnostic owner binary'):
            inputs.diagnostic_owner_candidate(self.root, stock)

    def test_missing_default_fixtures_skip_but_explicit_missing_or_malformed_owner_fails(self):
        missing = self.root/'missing'
        with self.assertRaisesRegex(unittest.SkipTest, 'not hardware acceptance'):
            artifact_build(missing, missing, explicit_owner=False)
        with self.assertRaisesRegex(AssertionError, 'Explicit PEN_DIAGNOSTIC_OWNER_BUILD'):
            artifact_build(missing, missing, explicit_owner=True)
        (self.root/'build-manifest.json').write_text('{}')
        (self.root/'pen-gpu-owner').write_bytes(b'bad owner')
        with self.assertRaisesRegex(AssertionError, 'Malformed sealed owner fixture'):
            artifact_build(self.root, missing, explicit_owner=True)

    def test_fresh_checkout_runs_artifact_cases_as_explicit_skips(self):
        with patch.object(sys.modules[__name__], 'OWNER', self.root/'missing-default'), patch.dict(os.environ):
            os.environ.pop('PEN_DIAGNOSTIC_OWNER_BUILD', None)
            suite = unittest.defaultTestLoader.loadTestsFromTestCase(DiagnosticRuntimeTests)
            expected = suite.countTestCases()
            result = unittest.TestResult()
            suite.run(result)
        self.assertEqual(result.testsRun, expected)
        self.assertEqual(len(result.skipped), expected)
        self.assertFalse(result.errors or result.failures)
        self.assertTrue(all('not hardware acceptance' in message for _, message in result.skipped))

    def test_explicit_missing_normal_fixture_fails_instead_of_skipping(self):
        owner = self.root/'owner';owner.mkdir()
        raw = json.dumps(dict(stock_inputs=dict(source_root=str(self.root), modules={}),
                              compiler=dict(path=str(self.root/'compiler')))).encode()
        (owner/'build-manifest.json').write_bytes(raw)
        (owner/'pen-gpu-owner').write_bytes(b'fixture')
        normal = self.root/'missing-normal'
        with patch.object(sys.modules[__name__], 'RECEIPT_SHA', hashlib.sha256(raw).hexdigest()), \
             patch.object(sys.modules[__name__], 'BINARY_SHA', hashlib.sha256(b'fixture').hexdigest()), \
             patch.dict(os.environ, PEN_NORMAL_GPU_RUNTIME=str(normal)):
            with self.assertRaisesRegex(AssertionError, 'Explicit PEN_NORMAL_GPU_RUNTIME'):
                artifact_build(owner, normal, explicit_owner=False)

    def test_explicit_invalid_environment_override_fails_the_actual_test_entrypoint(self):
        malformed = self.root/'malformed-owner'
        malformed.mkdir()
        (malformed/'build-manifest.json').write_text('{}')
        (malformed/'pen-gpu-owner').write_bytes(b'bad owner')
        for owner, message in ((self.root/'missing-owner', 'Explicit PEN_DIAGNOSTIC_OWNER_BUILD'),
                               (malformed, 'Malformed sealed owner fixture')):
            with self.subTest(owner=owner):
                result = subprocess.run([sys.executable, str(Path(__file__).resolve()),
                    'DiagnosticRuntimeTests.test_sealed_candidate_and_runtime_accept_only_the_explicit_diagnostic_api'],
                    env=dict(os.environ, PEN_DIAGNOSTIC_OWNER_BUILD=str(owner)),
                    capture_output=True, text=True, timeout=10)
                self.assertEqual(result.returncode, 1, result.stdout+result.stderr)
                self.assertIn(message, result.stderr)
                self.assertNotIn('skipped', result.stderr)


if __name__ == '__main__':
    unittest.main()
