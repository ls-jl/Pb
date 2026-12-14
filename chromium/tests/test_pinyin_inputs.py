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
"""Small source/resource policy fixtures; not engine, ABI or hardware acceptance."""
import contextlib
import copy
import hashlib
import io
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pinyin_inputs as pinyin
from runtime_policy import verify_distribution
from launch_archive_fixture import bind_test_assets, snapshot_project, synthetic_build
import package_launch as launch

PROJECT = Path(__file__).resolve().parents[2]
REJECT = (AssertionError, FileNotFoundError, KeyError, ValueError, TypeError)


def inventory(root):
    return [dict(path=path.relative_to(root).as_posix(),
        sha256=hashlib.sha256(path.read_bytes()).hexdigest(), bytes=path.stat().st_size)
        for path in sorted(root.rglob('*')) if path.is_file()]


class PinyinInputsTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='pen-pinyin-', dir='/tmp')
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.project = self.root/'project'
        snapshot_project(self.project)
        for module in (pinyin, launch):
            replacement = patch.object(module, 'PROJECT', self.project)
            replacement.start()
            self.addCleanup(replacement.stop)
        self.collected = pinyin.collect(self.project)
        self.receipt = (json.dumps(self.collected['overlay_inputs'], indent=2)+'\n').encode()
        self.engine = dict(kind='completed_engine_build_v1', engine='pen_browser',
            inputs=dict(embedder_inputs=hashlib.sha256(self.receipt).hexdigest()))

    def candidate(self):
        return pinyin.verify_build(self.collected['overlay_inputs'], self.engine, self.receipt,
            project=self.project)

    def runtime(self, name='runtime'):
        root = self.root/name
        root.mkdir()
        descriptor = self.candidate()
        pinyin.install(root, descriptor, project=self.project)
        manifest = dict(engine='pen_browser', local_keyboard=descriptor,
            embedder_inputs=self.collected['overlay_inputs'], engine_build=self.engine,
            helper_inputs=copy.deepcopy(descriptor['inputs']),
            launcher_inputs=dict(descriptor['inputs'], local_keyboard=copy.deepcopy(descriptor)),
            files=inventory(root))
        return root, manifest

    def test_actual_imports_and_overlays_are_self_contained_and_fully_bound(self):
        import stage_embedder
        with patch.object(stage_embedder, 'ROOT', self.project/'chromium'):
            self.assertEqual(self.collected['overlay_inputs'], {name:row[1] for name, row in stage_embedder.inputs().items()})
        root, manifest = self.runtime()
        self.assertTrue(pinyin.verify_runtime(root, manifest))
        self.assertEqual(verify_distribution(root, manifest), 'gpu-private')
        for target, source in pinyin.payload_sources().items():
            self.assertEqual((root/target).read_bytes(), (self.project/source).read_bytes())
            self.assertEqual((root/target).stat().st_mode & 0o777, 0o644)
        self.assertEqual((root/pinyin.MARKER).read_bytes(), b'chromium\n')
        self.assertEqual(len(manifest['local_keyboard']['payload']), 8)
        self.assertFalse(any('libpinyinime' in row['path'] for row in manifest['files']))
        self.assertFalse(any('PenChat-pinyin.cpp' in row['path'] for row in manifest['files']))
        self.assertEqual(manifest['local_keyboard']['engine_embedder_inputs_text'].encode(), self.receipt)
        # Historical verification has no dependency on today's source tree.
        shutil.rmtree(self.project)
        with patch.object(pinyin, 'PROJECT', self.root/'missing-checkout'):
            self.assertTrue(pinyin.verify_runtime(root, manifest))

    def test_every_import_missing_tampered_and_wrong_size_is_rejected(self):
        for name in pinyin.IMPORTS:
            path = self.project/pinyin.PREFIX/name
            original = path.read_bytes()
            for fault in ('missing', 'tamper'):
                with self.subTest(name=name, fault=fault):
                    if fault == 'missing':path.unlink()
                    else:path.write_bytes(original+b'changed')
                    with self.assertRaises(REJECT):pinyin.collect(self.project)
                    path.write_bytes(original)
        path = self.project/pinyin.PREFIX/'provenance/import-lock.json'
        original = path.read_bytes()
        record = json.loads(original)
        for name in pinyin.IMPORTS:
            bad = copy.deepcopy(record)
            bad['files'][name]['bytes'] += 1
            path.write_text(json.dumps(bad))
            with self.subTest(wrong_bytes=name), self.assertRaises(REJECT):pinyin.collect(self.project)
        path.write_bytes(original)

    def test_unpinned_imports_and_incomplete_lock_are_rejected(self):
        extra = self.project/pinyin.PREFIX/'provenance/unlocked.cpp'
        extra.write_text('not imported\n')
        with self.assertRaisesRegex(AssertionError, 'unpinned import'):pinyin.collect(self.project)
        extra.unlink()
        path = self.project/pinyin.PREFIX/'provenance/import-lock.json'
        record = json.loads(path.read_bytes())
        del record['files']['provenance/prepare-pinyin-dictionary.py']
        path.write_text(json.dumps(record))
        with self.assertRaisesRegex(AssertionError, 'import inventory'):pinyin.collect(self.project)

    def test_source_and_dictionary_locks_are_semantic_not_just_hashes(self):
        for name, change in (('dictionary-lock.json', lambda row:row.update(sha256='0'*64)),
                ('dictionary-lock.json', lambda row:row.update(license='MIT')),
                ('dictionary-lock.json', lambda row:row['resources']['pinyin.txt'].update(bytes=1))):
            path = self.project/pinyin.PREFIX/'provenance'/name
            original = path.read_bytes()
            record = json.loads(original)
            change(record)
            path.write_text(json.dumps(record))
            lock_path = self.project/pinyin.PREFIX/'provenance/import-lock.json'
            lock_original = lock_path.read_bytes()
            lock = json.loads(lock_original)
            lock['files']['provenance/'+name].update(pinyin._record(path.read_bytes()))
            lock_path.write_text(json.dumps(lock))
            with self.subTest(name=name), self.assertRaises(REJECT):pinyin.collect(self.project)
            path.write_bytes(original);lock_path.write_bytes(lock_original)

    def test_completed_build_receipt_and_entire_overlay_must_match_current_sources(self):
        original = self.receipt
        for fault in ('old-engine', 'hash', 'receipt-bytes', 'engine-kind', 'changed-source', 'changed-overlay'):
            with self.subTest(fault=fault):
                engine, overlay, receipt = copy.deepcopy(self.engine), copy.deepcopy(self.collected['overlay_inputs']), original
                path = None
                if fault == 'old-engine':overlay.pop('pen_browser/input_method/pen_pinyin_engine.cc')
                elif fault == 'hash':engine['inputs']['embedder_inputs'] = '0'*64
                elif fault == 'receipt-bytes':receipt += b' '
                elif fault == 'engine-kind':engine['kind'] = 'unfinished'
                elif fault == 'changed-overlay':
                    path = self.project/'chromium/input-method/overlay.json'
                else:path = self.project/'chromium/embedder/pen_native_keyboard_local.cc'
                if path:
                    before = path.read_bytes()
                    if fault == 'changed-overlay':
                        mapping = json.loads(before)
                        mapping['pen_pinyin_engine.cc'] += '.moved'
                        path.write_text(json.dumps(mapping))
                    else:path.write_bytes(before+b'\n// changed\n')
                with self.assertRaises(REJECT):pinyin.verify_build(overlay, engine, receipt, project=self.project)
                if path:path.write_bytes(before)

    def test_each_engine_and_views_source_must_actually_be_staged(self):
        for directory, names in (('input-method', pinyin.ENGINE_SOURCES),
                ('embedder', pinyin.KEYBOARD_SOURCES)):
            path = self.project/'chromium'/directory/'overlay.json'
            original = path.read_bytes()
            mapping = json.loads(original)
            for name in names:
                bad = copy.deepcopy(mapping)
                del bad[name]
                path.write_text(json.dumps(bad))
                with self.subTest(directory=directory, name=name), self.assertRaisesRegex(AssertionError, 'missing .*overlay'):
                    pinyin.collect(self.project)
            path.write_bytes(original)

    def test_v3_preview_binding_cannot_be_omitted_or_downgraded_for_packaging(self):
        root, manifest = self.runtime()
        self.assertEqual(manifest['local_keyboard']['version'], 'views-pinyin-v3')
        for name in ('pen_local_keyboard_preview.h', 'pen_local_keyboard_preview.cc'):
            broken = copy.deepcopy(manifest)
            broken['local_keyboard']['inputs'].pop('chromium/embedder/'+name)
            with self.subTest(name=name), self.assertRaisesRegex(AssertionError, 'bound Views overlay'):
                pinyin.verify_runtime(root, broken)
        for previous in ('views-pinyin-v1', 'views-pinyin-v2'):
            old = copy.deepcopy(manifest)
            old['local_keyboard']['version'] = previous
            old['launcher_inputs']['local_keyboard'] = copy.deepcopy(old['local_keyboard'])
            with self.assertRaisesRegex(AssertionError, 'bound engine overlay'):
                pinyin.verify_runtime(root, old)
            with self.assertRaisesRegex(AssertionError, 'stale engine source/overlay'):
                pinyin.verify_package(root, old, project=self.project)

    def test_all_runtime_payloads_and_inventory_rows_are_enforced(self):
        root, manifest = self.runtime()
        for name in manifest['local_keyboard']['payload']:
            path = root/name
            original = path.read_bytes()
            for fault in ('missing', 'tamper', 'writable', 'symlink'):
                if fault == 'missing':path.unlink()
                elif fault == 'tamper':path.write_bytes(original+b'\n')
                elif fault == 'writable':path.chmod(0o666)
                else:path.unlink();path.symlink_to(self.project/'chromium/input-method/resources/pinyin.txt')
                with self.subTest(name=name, fault=fault), self.assertRaises(REJECT):pinyin.verify_runtime(root, manifest)
                if path.is_symlink():path.unlink()
                path.write_bytes(original);path.chmod(0o644)
            for fault in ('missing', 'duplicate', 'hash', 'bytes'):
                bad = copy.deepcopy(manifest)
                row = next(row for row in bad['files'] if row['path'] == name)
                if fault == 'missing':bad['files'].remove(row)
                elif fault == 'duplicate':bad['files'].append(copy.deepcopy(row))
                elif fault == 'hash':row['sha256'] = '0'*64
                else:row['bytes'] += 1
                with self.subTest(name=name, inventory=fault), self.assertRaises(REJECT):pinyin.verify_runtime(root, bad)

    def test_policy_data_and_receipt_bindings_cannot_be_dropped_or_relabelled(self):
        root, manifest = self.runtime()
        for section in ('helper_inputs', 'launcher_inputs'):
            for name in manifest['local_keyboard']['inputs']:
                bad = copy.deepcopy(manifest)
                del bad[section][name]
                with self.subTest(section=section, name=name), self.assertRaises(REJECT):pinyin.verify_runtime(root, bad)
        for key in manifest['local_keyboard']:
            bad = copy.deepcopy(manifest)
            del bad['local_keyboard'][key]
            with self.subTest(metadata=key), self.assertRaises(REJECT):pinyin.verify_runtime(root, bad)
        bad = copy.deepcopy(manifest)
        bad['embedder_inputs']['pen_browser/pen_native_keyboard.cc'] = '0'*64
        bad['local_keyboard']['overlay_inputs'] = copy.deepcopy(bad['embedder_inputs'])
        with self.assertRaisesRegex(AssertionError, 'overlay receipt'):pinyin.verify_runtime(root, bad)
        extra = root/'share/licenses/pen-pinyin/PenChat-pinyin.cpp'
        extra.write_text('old UI must not ship\n')
        with self.assertRaisesRegex(AssertionError, 'unexpected runtime'):pinyin.verify_runtime(root, manifest)

    def test_rehashing_payload_rows_does_not_bypass_dictionary_and_license_locks(self):
        root, manifest = self.runtime()
        for name in ('share/pinyin/pinyin.txt', 'share/pinyin/dictionary.data',
                'share/licenses/pen-pinyin/PenChat-NOTICE'):
            path = root/name;original = path.read_bytes()
            path.write_bytes(original+b'changed')
            bad = copy.deepcopy(manifest)
            record = pinyin._record(path.read_bytes())
            bad['local_keyboard']['payload'][name] = record
            bad['files'] = inventory(root)
            with self.subTest(name=name), self.assertRaises(REJECT):pinyin.verify_runtime(root, bad)
            path.write_bytes(original)

    def test_symlink_sources_and_parent_directories_are_rejected(self):
        path = self.project/pinyin.PREFIX/'resources/pinyin.txt'
        original = path.read_bytes()
        external = self.root/'external'
        external.write_bytes(original)
        path.unlink();path.symlink_to(external)
        with self.assertRaisesRegex(AssertionError, 'linked input'):pinyin.collect(self.project)
        path.unlink();path.write_bytes(original)
        root, manifest = self.runtime()
        (root/'share/pinyin').rename(root/'share/original')
        (root/'share/pinyin').symlink_to(root/'share/original', target_is_directory=True)
        with self.assertRaisesRegex(AssertionError, 'linked input'):pinyin.verify_runtime(root, manifest)

    def test_install_rechecks_sources_and_never_replaces_existing_payloads(self):
        descriptor = self.candidate()
        path = self.project/pinyin.PREFIX/'pen_pinyin_engine.cc'
        original = path.read_bytes();path.write_bytes(original+b'\n')
        with self.assertRaisesRegex(AssertionError, 'changed before staging'):
            pinyin.install(self.root/'changed', descriptor, project=self.project)
        self.assertFalse((self.root/'changed').exists())
        path.write_bytes(original)
        root, _ = self.runtime()
        before = {row['path']:(root/row['path']).read_bytes() for row in inventory(root)}
        with self.assertRaisesRegex(AssertionError, 'existing payload'):
            pinyin.install(root, descriptor, project=self.project)
        self.assertEqual(before, {row['path']:(root/row['path']).read_bytes() for row in inventory(root)})
        linked = self.root/'linked';linked.mkdir()
        external = self.root/'external';external.mkdir()
        (linked/'share').symlink_to(external, target_is_directory=True)
        with self.assertRaisesRegex(AssertionError, 'unsafe staging directory'):
            pinyin.install(linked, descriptor, project=self.project)
        self.assertEqual(list(external.iterdir()), [])
        self.assertFalse((linked/pinyin.MARKER).exists())

    def test_old_runtime_inspection_is_read_only_and_never_promotes_capability(self):
        root = self.root/'old';root.mkdir()
        manifest = dict(engine='pen_browser')
        path = root/'runtime-manifest.json'
        path.write_text(json.dumps(manifest))
        before = (path.read_bytes(), path.stat().st_mtime_ns)
        self.assertFalse(pinyin.verify_runtime(root, manifest))
        self.assertEqual(verify_distribution(root, manifest), 'gpu-private')
        self.assertEqual(before, (path.read_bytes(), path.stat().st_mtime_ns))
        self.assertNotIn('local_keyboard', manifest)
        with self.assertRaisesRegex(AssertionError, 'Reassemble Pen Browser'):pinyin.verify_package(root, manifest)
        for name in (pinyin.MARKER, 'share/pinyin', 'share/licenses/pen-pinyin'):
            target = root/name;target.parent.mkdir(parents=True, exist_ok=True)
            target.symlink_to('/missing-pinyin-input')
            with self.subTest(unmarked=name), self.assertRaisesRegex(AssertionError, 'unmarked runtime'):
                verify_distribution(root, manifest)
            target.unlink()
        with self.assertRaisesRegex(AssertionError, 'missing new runtime metadata'):
            pinyin.verify_runtime(root, dict(manifest, helper_inputs={'chromium/pinyin_inputs.py':'0'*64}))
        with self.assertRaisesRegex(AssertionError, 'invalid metadata'):
            pinyin.verify_runtime(root, dict(manifest, local_keyboard=None))

    def test_historical_self_consistency_never_certifies_current_engine_sources(self):
        root, manifest = self.runtime()
        path = self.project/'chromium/embedder/pen_window.cc'
        path.write_bytes(path.read_bytes()+b'\n// source-only fix after build\n')
        before = inventory(root)
        self.assertTrue(pinyin.verify_runtime(root, manifest))
        with self.assertRaisesRegex(AssertionError, 'stale engine source/overlay'):
            pinyin.verify_package(root, manifest, project=self.project)
        self.assertEqual(before, inventory(root))

    def test_distribution_and_package_enforce_missing_marker_before_external_work(self):
        root, manifest = self.runtime()
        manifest.update(session_policy='lifetime-v1', distribution_variant='gpu-private',
            gpu_kernel_policy='existing-device-only')
        (root/'session-policy').write_text('lifetime-v1\n')
        (root/pinyin.MARKER).unlink()
        with self.assertRaises(REJECT):verify_distribution(root, manifest)
        for old in (False, True):
            record = copy.deepcopy(manifest)
            if old:record.pop('local_keyboard')
            (root/'runtime-manifest.json').write_text(json.dumps(record))
            script = self.project/'chromium/build_miniapp.py'
            with self.subTest(old=old), patch.object(sys, 'argv', [str(script), '--without-log-upload', '--runtime', str(root)]), \
                    patch.object(subprocess, 'run') as run, patch('tempfile.mkdtemp') as stage:
                with self.assertRaises(REJECT):runpy.run_path(str(script), run_name='__main__')
                run.assert_not_called();stage.assert_not_called()

    def test_real_packaging_forces_chromium_even_for_legacy_backend_data(self):
        root, manifest = self.runtime()
        manifest.update(session_policy='lifetime-v1', distribution_variant='gpu-private',
            gpu_kernel_policy='existing-device-only')
        (root/'session-policy').write_text('lifetime-v1\n')
        for name in ('pen_browser', 'pen_state', 'browser-supervisor', 'libexec/browser-spawn'):
            target = root/name;target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(b'fixture: ELF and ABI validation remain external boundaries')
        entries = {'assets/browser-runtime/'+row['path']:(root/row['path']).read_bytes() for row in inventory(root)}
        del manifest['engine_build']
        synthetic_build(manifest, entries, self.project)
        bind_test_assets(self, manifest)
        for name, data in entries.items():
            target = root/name.removeprefix('assets/browser-runtime/')
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        manifest['launcher_inputs']['local_keyboard'] = copy.deepcopy(manifest['local_keyboard'])
        manifest['files'] = inventory(root)
        (root/'runtime-manifest.json').write_text(json.dumps(manifest))
        original = (root/'runtime-manifest.json').read_bytes()
        jsapi = self.root/'jsapi.so';jsapi.write_bytes(b'fixture: externally validated JSAPI')
        import package_inputs
        (jsapi.parent/'build-manifest.json').write_text(json.dumps(dict(schema=2,
            sha256=package_inputs.sha(jsapi.read_bytes()), source_inputs=package_inputs.jsapi_inputs(self.project))))
        script = self.project/'chromium/build_miniapp.py'
        commands = []

        def external(command, **kwargs):
            commands.append(command)
            if Path(command[0]).name != 'aiot-cli':return
            stage = kwargs['cwd']
            package = json.loads((stage/'package.json').read_text())
            with zipfile.ZipFile(stage/launch.archive_filename(package['version']), 'w') as archive:
                archive.writestr('manifest.json', json.dumps(dict(appid='8001237796221269',
                    appName=package['appName'], version=package['version'],
                    props=json.loads((stage/'src/app.json').read_text())['props'])))
                archive.write(stage/'icon.png', 'icon.png')
                for directory in ('assets', 'libs'):
                    for path in (stage/directory).rglob('*'):
                        if path.is_file():archive.write(path, path.relative_to(stage).as_posix())

        for backend in ('auto', 'textarea', 'global'):
            packages = self.root/('packages-'+backend)
            argv = [str(script), '--without-log-upload', '--runtime', str(root), '--jsapi', str(jsapi),
                '--package-root', str(packages), '--keyboard-backend', backend]
            with patch.object(sys, 'argv', argv), patch.object(subprocess, 'run', side_effect=external), \
                    patch('shutil.disk_usage', return_value=SimpleNamespace(free=4*1024**3)), \
                    contextlib.redirect_stdout(io.StringIO()):
                runpy.run_path(str(script), run_name='__main__')
            stage, = packages.iterdir()
            receipt = json.loads((stage/'package-receipt.json').read_text())
            self.assertEqual(receipt['keyboard_backend'], backend)
            self.assertEqual(receipt['browser_keyboard_renderer'], 'chromium')
            self.assertEqual(receipt['local_keyboard'], manifest['local_keyboard'])
            self.assertIn('chromium/pinyin_inputs.py', receipt['source_inputs'])
            props = json.loads((stage/'src/app.json').read_text())['props']
            self.assertEqual(props['browser_keyboard_renderer'], 'chromium')
            self.assertEqual(props['keyboard_backend'], backend)
            self.assertEqual((stage/'assets/browser-runtime'/pinyin.MARKER).read_bytes(), b'chromium\n')
        self.assertEqual((root/'runtime-manifest.json').read_bytes(), original)
        self.assertTrue(any(len(command) > 1 and Path(command[1]).name == 'verify_runtime.py' and
            '--read-only' in command for command in commands))


if __name__ == '__main__':
    unittest.main()
