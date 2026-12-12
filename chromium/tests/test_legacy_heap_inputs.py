"""Exercise real optional-heap packaging boundaries with host-only payload pins."""
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import tarfile
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

import test_system_heap_inputs as heap_fixtures
import system_heap_inputs as base
import legacy_heap_inputs as legacy
import mali_inputs

def digest(data):
    return hashlib.sha256(data).hexdigest()

class LegacyInputs(unittest.TestCase):
    def setUp(self):
        self.base = heap_fixtures.AdmissionTests('test_runtime_and_manifest_bind_all_payload_and_current_sources')
        self.addCleanup(self.base.doCleanups)
        self.base.setUp()
        self.root = self.base.root
        self.manifest = copy.deepcopy(self.base.manifest)
        self.manifest.pop('mali_driver_experiment')
        self.manifest.update(mali_driver_profile=mali_inputs.PROFILE,
            mali_redistribution=dict(source=json.loads((legacy.PROJECT/'licenses/mali/source.json').read_bytes())))
        self.manifest['launcher_inputs']['mali_driver_profile'] = mali_inputs.PROFILE
        pin = legacy.pins()
        self.payload = {legacy.MODULE: b'host fixture module, never load', legacy.MARKER: legacy.MARKER_BYTES,
            legacy.LICENSE_ROOT+'/BUILD-RECEIPT.json': b'host receipt',
            legacy.LICENSE_ROOT+'/reference.config': b'host reference config',
            legacy.LICENSE_ROOT+'/SOURCE.tar.gz': legacy.source_archive(),
            legacy.LICENSE_ROOT+'/KERNEL-SOURCE.json': legacy.kernel_reference(),
            **{legacy.LICENSE_ROOT+'/'+name: b'fixture license '+name.encode() for name in legacy.LICENSES}}
        pin.update(sha256=digest(self.payload[legacy.MODULE]),
                   receipt_sha256=digest(self.payload[legacy.LICENSE_ROOT+'/BUILD-RECEIPT.json']))
        self.enterContext(patch.object(legacy, 'pins', return_value=pin))
        self.enterContext(patch.object(legacy, 'CONFIG_SHA', digest(self.payload[legacy.LICENSE_ROOT+'/reference.config'])))
        self.enterContext(patch.object(legacy, 'LICENSES', {name: digest(self.payload[legacy.LICENSE_ROOT+'/'+name])
                                                         for name in legacy.LICENSES}))
        meta = legacy.descriptor()
        self.manifest['gpu_system_heap_legacy419'] = meta
        self.manifest['launcher_inputs']['gpu_system_heap_legacy419'] = copy.deepcopy(meta)
        self.manifest['launcher_inputs'].update(meta['sources'])
        self.manifest['helper_inputs'].update(meta['sources'])
        self.manifest['files'] += [dict(path=name, sha256=digest(data), bytes=len(data)) for name, data in self.payload.items()]
        for name, data in self.payload.items():
            path = self.root/name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            path.chmod(0o644)

    def test_shared_headers_are_compiled_delivered_and_bound_by_both_exporters(self):
        headers = ('pen_heap_limits.h', 'pen_heap_buffer.h', 'pen_heap_alloc.h')
        for name in headers:
            self.assertIn(name, legacy.COMPILED_NAMES)
        for policy in (base, legacy):
            with self.subTest(profile=policy.PROFILE):
                data = policy.source_archive()
                self.assertEqual(data, policy.source_archive())
                sources = policy.source_inputs()
                with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as archive:
                    self.assertEqual(archive.getnames(), list(policy.SOURCE_NAMES))
                    for name in headers:
                        path = policy.SOURCE_ROOT + name
                        original = (policy.PROJECT / path).read_bytes()
                        self.assertEqual(archive.getnames().count(name), 1)
                        self.assertEqual(archive.extractfile(name).read(), original)
                        self.assertEqual(sources[path], digest(original))
        for section in ('helper_inputs', 'launcher_inputs'):
            for name in headers:
                changed = copy.deepcopy(self.manifest)
                del changed[section][base.SOURCE_ROOT + name]
                with self.subTest(section=section, missing=name), self.assertRaises(ValueError):
                    legacy.verify_manifest(changed)

    def test_source_bound_union_keeps_existing_allocator(self):
        self.assertTrue(legacy.verify_manifest(self.manifest))
        self.assertEqual(base.verify_runtime(self.root, self.manifest), {base.MODULE, legacy.MODULE})
        self.assertFalse(self.manifest['gpu_system_heap_legacy419']['public_release_accepted'])
        for mutate in (
            lambda m: m.pop('gpu_system_heap_owner'),
            lambda m: m.update(mali_driver_experiment='g29p1-gles-browser-experiment-v1'),
            lambda m: m.update(mali_driver_profile='g13'),
            lambda m: m['gpu_system_heap_legacy419']['target'].update(page_size=65536),
            lambda m: m['gpu_system_heap_legacy419'].update(public_release_accepted=True),
            lambda m: m['launcher_inputs'].pop('gpu_system_heap_legacy419'),
            lambda m: m['helper_inputs'].pop('chromium/runtime/pen-kernel-419-features.inc'),
            lambda m: m['files'].append(copy.deepcopy(m['files'][-1]))):
            changed = copy.deepcopy(self.manifest)
            mutate(changed)
            with self.subTest(mutate=mutate), self.assertRaises(ValueError):
                legacy.verify_manifest(changed)

    def test_unmarked_or_changed_payload_cannot_become_a_loadable_module(self):
        changed = copy.deepcopy(self.manifest)
        changed.pop('gpu_system_heap_legacy419')
        with self.assertRaises(ValueError):
            base.verify_runtime(self.root, changed)
        for name in (legacy.MODULE, legacy.MARKER, legacy.LICENSE_ROOT+'/reference.config'):
            path = self.root/name
            original = path.read_bytes()
            for kind in ('changed', 'linked', 'writable'):
                saved = self.root/'legacy-saved'
                path.rename(saved)
                try:
                    if kind == 'linked':
                        path.symlink_to(saved)
                    else:
                        path.write_bytes(original + (b'changed' if kind == 'changed' else b''))
                        path.chmod(0o666 if kind == 'writable' else 0o644)
                    with self.subTest(path=name, kind=kind), self.assertRaises(ValueError):
                        base.verify_runtime(self.root, self.manifest)
                finally:
                    path.unlink()
                    saved.rename(path)

    def test_assembly_requires_existing_owner_and_default_g29(self):
        values=dict(native_system_heap419=self.root, native_system_heap=self.root, variant='gpu-private',
                    engine='pen_browser', platform='cooperative', mali_experiment=False,
                    diagnostic_gpu_owner=None, browser_pm_diagnostic=None)
        legacy.verify_assembly(SimpleNamespace(**values))
        legacy.verify_assembly(SimpleNamespace(native_system_heap419=None))
        for key, value in (('native_system_heap', None), ('variant', 'cpu-clean'),
                           ('platform', 'exclusive'), ('mali_experiment', True),
                           ('diagnostic_gpu_owner', self.root)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                legacy.verify_assembly(SimpleNamespace(**dict(values, **{key:value})))

    def test_empty_runtime_does_not_gain_an_unmarked_legacy_module(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(legacy.verify_runtime(directory, {}), set())
            path = Path(directory)/legacy.MARKER
            path.write_bytes(legacy.MARKER_BYTES)
            with self.assertRaises(ValueError):
                legacy.verify_runtime(directory, {})

@unittest.skipUnless(os.environ.get('PEN_SYSTEM_HEAP_BUILD') and os.environ.get('PEN_SYSTEM_HEAP419_BUILD'),
                     'Provide both independent heap builds')
class ReviewedPair(unittest.TestCase):
    def setUp(self):
        self.inputs = [(base, Path(os.environ['PEN_SYSTEM_HEAP_BUILD'])),
                       (legacy, Path(os.environ['PEN_SYSTEM_HEAP419_BUILD']))]
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_stage_pair_with_real_receipts_and_host_audits(self):
        # Only the heap projection of the manifest, never a release or launch receipt.
        manifest = dict(distribution_variant='gpu-private', engine='pen_browser',
                        platform=dict(available='cooperative'), launcher='native_supervisor',
                        gpu_kernel_policy='stock-owned-development-v1', gpu_owner_protocol='native-v1',
                        mali_driver_profile=mali_inputs.PROFILE, release_accepted=False,
                        mali_redistribution=dict(source=json.loads((base.PROJECT/'licenses/mali/source.json').read_bytes())),
                        files=[], helper_inputs={}, launcher_inputs=dict(mali_driver_profile=mali_inputs.PROFILE))
        for policy, build in self.inputs:
            inputs = policy.candidate(build)
            policy.stage(self.root, inputs)
            meta = inputs['descriptor']
            self.assertEqual(meta['host_audit_sha256'], policy.sha(build/'kernel-abi.json'))
            key = 'gpu_system_heap_owner' if policy is base else 'gpu_system_heap_legacy419'
            manifest[key] = manifest['launcher_inputs'][key] = meta
            for section in ('helper_inputs', 'launcher_inputs'):
                manifest[section].update(meta['sources'])
            manifest['files'].extend(dict(path=name, sha256=value, bytes=(self.root/name).stat().st_size)
                                     for name, value in meta['files'].items())
            self.assertEqual((self.root/policy.LICENSE_ROOT/'BUILD-RECEIPT.json').read_bytes(),
                             (build/'receipt.json').read_bytes())
            with self.assertRaises(ValueError):
                policy.stage(self.root, inputs)
        self.assertEqual(base.verify_runtime(self.root, manifest), {base.MODULE, legacy.MODULE})
        for key in ('gpu_system_heap_owner', 'gpu_system_heap_legacy419'):
            changed = copy.deepcopy(manifest)
            changed[key]['host_audit_sha256'] = '0'*64
            with self.assertRaises(ValueError):
                base.verify_runtime(self.root, changed)

    def test_missing_linked_or_swapped_host_audit_is_rejected(self):
        for policy, build in self.inputs:
            with self.subTest(profile=policy.PROFILE):
                other = next(path for p, path in self.inputs if p is not policy)
                temp = self.root/policy.PROFILE
                (temp/'module').mkdir(parents=True)
                for name in ('receipt.json', 'module/'+Path(policy.MODULE).name):
                    shutil.copyfile(build/name, temp/name)
                if policy is legacy:
                    for name in ('reference.config', *legacy.LICENSES):
                        shutil.copyfile(build/name, temp/name)
                path = temp/'kernel-abi.json'
                with self.assertRaises(FileNotFoundError):
                    policy.candidate(temp)
                path.symlink_to(build/path.name)
                with self.assertRaisesRegex(ValueError, 'linked'):
                    policy.candidate(temp)
                path.unlink()
                shutil.copyfile(other/path.name, path)
                with self.assertRaisesRegex(ValueError, 'unreviewed host audit'):
                    policy.candidate(temp)
                shutil.copyfile(build/path.name, path)
                self.assertEqual(policy.candidate(temp)['descriptor'], policy.descriptor())
                (temp/'module'/Path(policy.MODULE).name).write_bytes(b'changed')
                with self.assertRaisesRegex(ValueError, 'compile cohort'):
                    policy.candidate(temp)


if __name__ == '__main__':
    unittest.main()
