"""Exercise real optional-heap packaging boundaries with host-only payload pins."""
import copy
import hashlib
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

import test_system_heap_inputs as heap_fixtures
import system_heap_inputs as base
import legacy_heap_inputs as legacy
import mali_inputs
import json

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

if __name__ == '__main__':
    unittest.main()
