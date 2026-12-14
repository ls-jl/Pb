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
"""Sealed source resolution without compilation or device access."""
from contextlib import contextmanager, ExitStack
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT/'chromium'))
sys.path.insert(0, str(PROJECT/'chromium/scripts'))
import gpu_owner_inputs as inputs
import export_g17_stock_source as exporter


def digest(data):
    return hashlib.sha256(data).hexdigest()


@contextmanager
def forbid_source_access(root):
    """Trap source opens and metadata probes, even when the old tree exists."""
    def guarded(original):
        def open_file(path, *args, **kwargs):
            if not isinstance(path, int):
                name = os.path.abspath(os.fsdecode(path))
                if Path(name).is_relative_to(root):
                    raise AssertionError('Forbidden original source access: '+name)
            return original(path, *args, **kwargs)
        return open_file
    with ExitStack() as stack:
        stack.enter_context(patch('builtins.open', guarded(open)))
        stack.enter_context(patch('io.open', guarded(io.open)))
        for name in ('open', 'stat', 'lstat', 'readlink', 'listdir', 'scandir'):
            stack.enter_context(patch.object(os, name, guarded(getattr(os, name))))
        yield


def module_bytes(name, *, machine=183, elf_type=1, license='GPL', version=None):
    """Small real ELF metadata fixture, not a built or loadable kernel module."""
    strings = b'\0.shstrtab\0.note.gnu.build-id\0.modinfo\0'
    note = struct.pack('<III', 4, 20, 3)+b'GNU\0'+hashlib.sha1(name.encode()).digest()
    version = version or '5.10.160 SMP mod_unload aarch64'
    info = ('license='+license+'\0vermagic='+version+'\0').encode()
    data = bytearray(64)
    sections = [(0, 0, 0, 0, 0, 0, 0, 0, 0, 0)]
    for label, kind, contents in ((b'.shstrtab', 3, strings),
                                  (b'.note.gnu.build-id', 7, note), (b'.modinfo', 1, info)):
        offset = len(data);data.extend(contents)
        sections.append((strings.index(label), kind, 0, 0, offset, len(contents), 0, 0, 1, 0))
    table = len(data)
    for row in sections:data.extend(struct.pack('<IIQQQQIIQQ', *row))
    data[:64] = struct.pack('<16sHHIQQQIHHHHHH', b'\x7fELF\x02\x01\x01'+b'\0'*9,
                           elf_type, machine, 1, 0, 0, table, 0, 64, 0, 0, 64, 4, 1)
    return bytes(data), digest(note)


class CandidateTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='pen-gpu-candidate-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.source = self.root/'source-kit';self.source.mkdir()
        self.project = self.root/'standalone';self.project.mkdir()
        self.link = self.root/'link';self.link.mkdir()
        self.helper = self.root/'helper';self.helper.mkdir()
        self.retired = self.root/'never-open-original'
        self.modules = {}
        for name in inputs.pins():
            data, note = module_bytes(name)
            path = self.module_path(name);path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            self.modules[name] = dict(sha256=digest(data), note_sha256=note)
        self.helpers = dict(inputs=dict(devfreq_helper=True), modules=self.modules)
        self.linked = dict(kind='stock-target-reference-linked-mali',
            outcome='linked-stock-target-candidate', native_target='g17-reset-refs',
            diagnostic_only=False, inputs_sha256={})
        self.manifest = dict(target='g17-reset-refs', diagnostic_only=False,
            original_receipts={}, payload={})
        for name in inputs.STOCK_SOURCE_FILES:
            data = (name+'\n').encode();path = self.source/name
            path.parent.mkdir(parents=True, exist_ok=True);path.write_bytes(data)
            current = self.project/name
            current.parent.mkdir(parents=True, exist_ok=True);current.write_bytes(data)
            self.manifest['payload'][name] = dict(kind='file', sha256=digest(data))
            self.linked['inputs_sha256'][str(self.retired/name)] = digest(data)
        self.externals = []
        for index in range(26):
            path = self.root/('external-'+str(index));path.write_text(str(index))
            self.externals.append(path)
            self.linked['inputs_sha256'][str(path)] = inputs.sha(path)
        self.archive = self.root/'stock-gpu-source.tar.gz';self.archive.write_bytes(b'fixture archive')
        self.expected = {}
        self.seal()
        stack = self.enterContext(ExitStack())
        stack.enter_context(patch.object(inputs, 'PROJECT', self.project))
        stack.enter_context(patch.object(inputs, 'source_pins', return_value=self.expected))
        stack.enter_context(patch.object(inputs, 'pins', return_value=self.modules))
        stack.enter_context(patch.object(inputs, 'STOCK_SOURCE_PROJECT_SHA', digest(str(self.retired).encode())))
        stack.enter_context(patch.object(inputs, 'source_project_pin', return_value=digest(str(self.retired).encode())))
        self.closure = stack.enter_context(patch.object(exporter, 'verify', return_value=dict(
            module_hashes={name:row['sha256'] for name, row in self.modules.items()})))
        stack.enter_context(forbid_source_access(self.retired))

    def module_path(self, name):
        return (self.link/'module'/name if name == 'bifrost_kbase.ko'
                else self.helper/'module/pen-gpu-supply'/name)

    def seal(self, *, pair=True):
        helper = self.helper/'receipt.json';helper.write_text(json.dumps(self.helpers))
        if pair:self.linked['inputs_sha256'][str(helper)] = inputs.sha(helper)
        link = self.link/'receipt.json';link.write_text(json.dumps(self.linked))
        self.manifest['original_receipts'] = dict(link=inputs.sha(link), helper=inputs.sha(helper))
        manifest = self.source/'SOURCE-MANIFEST.json';manifest.write_text(json.dumps(self.manifest))
        self.expected.update(manifest_sha256=inputs.sha(manifest), archive_sha256=inputs.sha(self.archive))

    def candidate(self):
        return inputs.candidate(self.link, self.helper, self.source)

    def test_all_84_exact_exported_files_and_27_external_inputs_are_hashed(self):
        with patch.object(inputs, 'sha', wraps=inputs.sha) as hashed:
            result = self.candidate()
        paths = [Path(call.args[0]) for call in hashed.call_args_list]
        self.assertEqual(len(inputs.STOCK_SOURCE_FILES), 84)
        self.assertEqual(len(self.linked['inputs_sha256']), 111)
        self.assertTrue(all(self.source/name in paths for name in inputs.STOCK_SOURCE_FILES))
        self.assertTrue(all(self.project/name in paths for name in inputs.STOCK_SOURCE_FILES))
        self.assertTrue(all(path in paths for path in self.externals+[self.helper/'receipt.json']))
        self.assertFalse(any(path.is_relative_to(self.retired) for path in paths))
        self.closure.assert_called_once_with(self.source)
        self.assertEqual(result['kind'], inputs.STOCK_POLICY)
        self.assertFalse(result['hardware_fault_paths_accepted'])
        self.assertFalse(result['public_release_accepted'])

    def test_archive_manifest_and_closure_fail_before_mapping_or_external_hashes(self):
        for failure in ('archive', 'manifest', 'closure'):
            with self.subTest(failure=failure), ExitStack() as stack:
                if failure != 'closure':
                    stack.enter_context(patch.object(inputs, 'source_pins', return_value=dict(
                        self.expected, **{failure+'_sha256':'0'*64})))
                else:
                    stack.enter_context(patch.object(exporter, 'verify', side_effect=ValueError('bad closure')))
                resolver = stack.enter_context(patch.object(inputs, '_stock_source_inputs'))
                hashed = stack.enter_context(patch.object(inputs, 'sha', wraps=inputs.sha))
                with self.assertRaises((AssertionError, ValueError)):self.candidate()
                resolver.assert_not_called()
                self.assertFalse(any(Path(call.args[0]) in self.externals for call in hashed.call_args_list))

    def test_unknown_missing_and_noncanonical_receipt_mapping_fail_without_original_opens(self):
        original = copy.deepcopy(self.linked)
        name = inputs.STOCK_SOURCE_FILES[-1]
        key = str(self.retired/name)
        for replacement in (None, str(self.retired/'unknown.c'),
                            str(self.retired)+'/chromium/scripts/../scripts/verify_g17_retirement.py'):
            with self.subTest(replacement=replacement):
                self.linked = copy.deepcopy(original)
                value = self.linked['inputs_sha256'].pop(key)
                if replacement:self.linked['inputs_sha256'][replacement] = value
                self.seal()
                with self.assertRaisesRegex(AssertionError, 'source mapping'):self.candidate()

    def test_manifest_changed_during_closure_cannot_supply_mapping_rows(self):
        def changed(source):
            (source/'SOURCE-MANIFEST.json').write_text(json.dumps(dict(self.manifest, altered=True)))
            return self.closure.return_value
        self.closure.side_effect = changed
        with patch.object(inputs, '_stock_source_inputs') as resolver:
            with self.assertRaisesRegex(AssertionError, 'manifest changed during verification'):self.candidate()
            resolver.assert_not_called()

    def test_missing_unknown_duplicate_or_wrong_mapping_table_is_rejected(self):
        names = inputs.STOCK_SOURCE_FILES
        for changed in (names[:-1], names[:-1]+('chromium/unknown.c',), names[:-1]+(names[0],)):
            with self.subTest(changed=changed[-1]), patch.object(inputs, 'STOCK_SOURCE_FILES', changed):
                with self.assertRaisesRegex(AssertionError, 'source mapping'):self.candidate()

    def test_unknown_added_source_and_wrong_historical_root_are_rejected(self):
        self.linked['inputs_sha256'][str(self.retired/'extra.c')] = '0'*64
        self.seal()
        with self.assertRaisesRegex(AssertionError, 'source mapping'):self.candidate()
        self.linked['inputs_sha256'].pop(str(self.retired/'extra.c'));self.seal()
        with patch.object(inputs, 'source_project_pin', return_value='0'*64):
            with self.assertRaisesRegex(AssertionError, 'source mapping root'):self.candidate()

    def test_new_checkout_receipt_cannot_impersonate_the_sealed_cohort(self):
        for name in inputs.STOCK_SOURCE_FILES:
            self.linked['inputs_sha256'][str(self.project/name)] = \
                self.linked['inputs_sha256'].pop(str(self.retired/name))
        self.seal()
        with patch.object(inputs, 'sha', wraps=inputs.sha) as hashed:
            with self.assertRaisesRegex(AssertionError, 'new cohorts require rebuild/export and requalification'):
                self.candidate()
        self.assertFalse(any(Path(call.args[0]) in self.externals for call in hashed.call_args_list))

    def test_mapping_does_not_probe_even_an_existing_retired_tree(self):
        self.retired.mkdir()
        # A stale or inaccessible old checkout must not influence admission.
        with patch.object(inputs, '_stock_source_inputs', wraps=inputs._stock_source_inputs) as resolver:
            self.candidate()
        resolver.assert_called_once()

    def test_current_checkout_cohort_requires_its_separately_pinned_root_and_sources(self):
        for name in inputs.STOCK_SOURCE_FILES:
            self.linked['inputs_sha256'][str(self.project/name)] = \
                self.linked['inputs_sha256'].pop(str(self.retired/name))
        self.seal()
        with patch.object(inputs, 'source_project_pin', return_value=digest(str(self.project).encode())):
            result = self.candidate()
            self.assertFalse(result['hardware_fault_paths_accepted'])
            self.assertFalse(result['public_release_accepted'])
            name = inputs.STOCK_SOURCE_FILES[0]
            (self.project/name).write_text('changed after export')
            with self.assertRaisesRegex(AssertionError,'Stale standalone stock GPU source'):
                self.candidate()

    def test_manifest_mapping_requires_matching_file_digest_and_regular_payload(self):
        name = inputs.STOCK_SOURCE_FILES[-1]
        original = copy.deepcopy(self.manifest['payload'][name])
        for row in (None, dict(original, kind='directory'), dict(original, sha256='0'*64)):
            with self.subTest(row=row):
                if row is None:self.manifest['payload'].pop(name, None)
                else:self.manifest['payload'][name] = row
                self.seal()
                with self.assertRaisesRegex(AssertionError, 'Unbound sealed stock source mapping'):self.candidate()

    def test_missing_tampered_and_symlinked_exported_source_cannot_fall_back(self):
        path = self.source/inputs.STOCK_SOURCE_FILES[-1]
        data = path.read_bytes()
        for fault in ('tampered', 'missing', 'symlink'):
            with self.subTest(fault=fault):
                path.unlink()
                if fault == 'tampered':path.write_bytes(data+b'tampered')
                elif fault == 'symlink':path.symlink_to(self.externals[0])
                with self.assertRaises((AssertionError, FileNotFoundError)):self.candidate()
                if path.is_symlink() or path.exists():path.unlink()
                path.write_bytes(data)

    def test_every_external_input_remains_live_and_hash_checked(self):
        for path in self.externals:
            data = path.read_bytes();path.write_bytes(data+b'tampered')
            with self.subTest(path=path.name), self.assertRaisesRegex(AssertionError, 'Changed stock GPU link input'):
                self.candidate()
            path.write_bytes(data)
        path = self.externals[0];path.unlink()
        with self.assertRaises(FileNotFoundError):self.candidate()

    def test_original_receipts_and_helper_path_pairing_cannot_be_relocated(self):
        for directory, original in ((self.link, self.linked), (self.helper, self.helpers)):
            with self.subTest(directory=directory.name), patch.object(inputs, '_stock_source_inputs') as resolver:
                (directory/'receipt.json').write_text(json.dumps(dict(original, extra=True)))
                with self.assertRaisesRegex(AssertionError, 'Unpaired source build receipts'):self.candidate()
                resolver.assert_not_called()
            self.seal()
        old = str(self.helper/'receipt.json')
        self.linked['inputs_sha256'][str(self.root/'relocated/receipt.json')] = self.linked['inputs_sha256'].pop(old)
        self.seal(pair=False)
        with self.assertRaisesRegex(AssertionError, 'Unpaired stock GPU helpers'):self.candidate()

    def test_scope_and_module_source_binding_stay_closed(self):
        self.linked['diagnostic_only'] = True;self.seal()
        with self.assertRaisesRegex(AssertionError, 'Diagnostic ownership scope'):self.candidate()
        self.linked['diagnostic_only'] = False;self.seal()
        self.closure.return_value = dict(module_hashes={})
        with self.assertRaisesRegex(AssertionError, 'Sources describe another GPU cohort'):self.candidate()

    def test_stale_or_missing_authoritative_local_source_invalidates_old_candidate(self):
        for name in inputs.STOCK_SOURCE_FILES:
            path = self.project/name;data = path.read_bytes()
            path.write_bytes(data+b'local edit')
            with self.subTest(name=name), self.assertRaisesRegex(AssertionError, 'Stale standalone stock GPU source'):
                self.candidate()
            path.write_bytes(data)
        path = self.project/inputs.STOCK_SOURCE_FILES[-1];path.unlink()
        with self.assertRaises(FileNotFoundError):self.candidate()

    def test_historical_diagnostic_cohort_is_not_ported_and_never_opens_inputs(self):
        self.linked.update(native_target='g17-reset-fault', diagnostic_only=True)
        self.manifest.update(target='g17-reset-fault', diagnostic_only=True)
        self.seal()
        with patch.object(inputs, '_stock_source_inputs') as resolver, \
                patch.object(inputs, 'sha', wraps=inputs.sha) as hashed:
            with self.assertRaisesRegex(AssertionError, 'Unsupported historical diagnostic.*not ported'):
                inputs.candidate(self.link, self.helper, self.source, diagnostic=True)
            resolver.assert_not_called()
        self.assertFalse(any(Path(call.args[0]) in self.externals or
                             Path(call.args[0]).is_relative_to(self.retired)
                             for call in hashed.call_args_list))
        self.closure.assert_called_once_with(self.source)

    def test_module_bytes_notes_architecture_license_and_vermagic_stay_checked(self):
        name = 'bifrost_kbase.ko';path = self.module_path(name);data = path.read_bytes()
        path.write_bytes(data+b'tampered')
        with self.assertRaisesRegex(AssertionError, 'Unpinned stock module'):self.candidate()
        path.write_bytes(data)
        self.modules[name]['note_sha256'] = '0'*64
        with self.assertRaisesRegex(AssertionError, 'Changed module identity note'):self.candidate()
        for changes, message in ((dict(machine=62), 'architecture'), (dict(elf_type=3), 'architecture'),
                                 (dict(license='Proprietary'), 'metadata'),
                                 (dict(version='other-kernel'), 'metadata')):
            with self.subTest(changes=changes):
                data, note = module_bytes(name, **changes);path.write_bytes(data)
                self.modules[name].update(sha256=digest(data), note_sha256=note)
                with self.assertRaisesRegex(AssertionError, message):self.candidate()


class SealedArtifactTests(unittest.TestCase):
    def test_retired_cohort_cannot_impersonate_the_fresh_source_binding(self):
        base = Path('/srv/Pb-build/research/mali-g17')
        link = base/'stock-mali-module-xyyb55he'
        helper = base/'helper-module-whrng2ov'
        source = base/'normal-retired-off-source-kit-20261030-a/source-kit'
        if not all(path.is_file() for path in (link/'receipt.json', helper/'receipt.json', source/'SOURCE-MANIFEST.json')):
            self.skipTest('Optional sealed private artifacts unavailable; synthetic rejection tests still run')
        before = {path:inputs.sha(path) for path in (link/'receipt.json',helper/'receipt.json',
            source/'SOURCE-MANIFEST.json',source.parent/'stock-gpu-source.tar.gz')}
        with forbid_source_access(Path('/srv')/'wpe-build'):
            with self.assertRaisesRegex(AssertionError,'Unpinned matching source manifest'):
                inputs.candidate(link,helper,source)
        self.assertEqual({path:inputs.sha(path) for path in before},before)

    def test_real_fresh_candidate_uses_pinned_closure_without_legacy_inputs(self):
        descriptor = os.environ.get('PEN_GPU_COHORT_RECEIPT')
        if not descriptor:
            self.skipTest('Set PEN_GPU_COHORT_RECEIPT for actual fresh build/export validation')
        cohort = json.loads(Path(descriptor).read_text())
        link,helper,source = (Path(cohort[name]) for name in ('link','helper','source'))
        linked = json.loads((link/'receipt.json').read_bytes())
        project = next(Path(name).parents[2] for name in linked['inputs_sha256']
                       if Path(name).parts[-3:] == ('chromium', 'driver-module', 'Kbuild'))
        before = {path:inputs.sha(path) for path in (link/'receipt.json', helper/'receipt.json',
                  source/'SOURCE-MANIFEST.json', source.parent/'stock-gpu-source.tar.gz')}
        self.assertEqual(project,PROJECT,'Fresh receipts must belong to the current checkout')
        with forbid_source_access(Path('/srv')/'wpe-build'), patch.object(inputs, 'sha', wraps=inputs.sha) as hashed, \
                patch.object(exporter, 'verify', wraps=exporter.verify) as closure:
            exporter.check_project_link_sources(linked, 'g17-reset-refs')
            result = inputs.candidate(link, helper, source)
        paths = {Path(call.args[0]) for call in hashed.call_args_list}
        original = {name:value for name, value in linked['inputs_sha256'].items()
                    if Path(name).is_relative_to(project)}
        self.assertEqual(len(original), 84)
        self.assertEqual(set(original), {str(project/name) for name in inputs.STOCK_SOURCE_FILES})
        self.assertEqual(len(linked['inputs_sha256'])-len(original), 27)
        self.assertTrue(all(source/name in paths for name in inputs.STOCK_SOURCE_FILES))
        self.assertTrue(all(PROJECT/name in paths for name in inputs.STOCK_SOURCE_FILES))
        self.assertTrue(all(Path(name) in paths for name in linked['inputs_sha256'] if name not in original))
        closure.assert_called_once_with(source)
        self.assertEqual(result['source_delivery'], dict(inputs.source_pins(), path=inputs.SOURCE_MANIFEST))
        self.assertEqual({name:{key:row[key] for key in ('sha256', 'note_sha256')}
                          for name, row in result['modules'].items()}, inputs.pins())
        self.assertFalse(result['hardware_fault_paths_accepted'])
        self.assertFalse(result['public_release_accepted'])
        self.assertEqual({path:inputs.sha(path) for path in before}, before)


if __name__ == '__main__':
    unittest.main()
