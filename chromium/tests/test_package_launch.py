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
"""Artifact-bound launch admission; no engine, SDK, ADB or hardware execution."""
import copy
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import runpy
import shutil
import sys
import tempfile
import subprocess
import unittest
import zipfile
from types import SimpleNamespace
from unittest.mock import patch

from launch_archive_fixture import archive_entries, bind_test_assets, seal_launch_fixture, write_entries, snapshot_project
import package_launch as launch
import package_inputs as inputs
import pinyin_inputs as pinyin

# Public, deliberately fake host-only credential. Never use a deployed token.
FAKE_TOKEN = 'HostOnlyFakeBearer-0123456789-AbCdEfGhIjKlMnOp'


class PackageLaunchTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='pen-launch-contract-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        project = snapshot_project(self.root/'project')
        replacement = patch.object(launch, 'PROJECT', project)
        replacement.start()
        self.addCleanup(replacement.stop)
        self.archive = self.root / 'test.amr'
        self.receipt = seal_launch_fixture(self.archive, {})

    def rehash_archive(self, entries, contract=False):
        write_entries(self.archive, entries)
        self.receipt['archive_sha256'] = hashlib.sha256(self.archive.read_bytes()).hexdigest()
        if contract:
            self.receipt['launch_contract_sha256'] = hashlib.sha256(entries[launch.CONTRACT_PATH]).hexdigest()

    def test_valid_contract_binds_exact_critical_sources_and_real_zip_payloads(self):
        contract = launch.verify_launch_archive(self.archive, self.receipt)
        self.assertEqual(contract['version'], 'chromium-standalone-v3')
        self.assertEqual(contract['source_inputs'], launch.current_source_inputs())
        self.assertIn('jsapi/src/jsapi_browser/BrowserSpawn.cpp', contract['source_inputs'])
        self.assertGreater(len(contract['source_inputs']), 200)
        self.assertEqual(contract['jsapi_sha256'], self.receipt['jsapi_sha256'])
        self.assertEqual(contract['runtime_manifest_sha256'], self.receipt['runtime_manifest_sha256'])
        self.assertEqual(set(contract['package_assets']), {launch.APP_PATH})
        self.assertFalse(self.receipt['log_upload_configured'])

    def test_offline_notices_cannot_be_replaced_by_rehashing_the_receipt(self):
        prefix = 'assets/pb-legal/'
        index = prefix+'index.json'
        initial = archive_entries(self.archive)
        catalog = json.loads(initial[index])
        self.assertEqual({r['section'] for r in catalog['entries']},
                         {'project', 'alternative', 'vendor', 'third-party', 'source'})
        row = next(r for r in catalog['entries'] if r['name'] == 'GNU AGPL-3.0-only')
        notice = prefix+'texts/'+row['sha256']+'.txt'
        self.assertEqual(initial[notice], (launch.PROJECT/'LICENSES/AGPL-3.0-only.txt').read_bytes())
        for case in ('missing', 'extra', 'replacement', 'forged-index', 'research'):
            entries = initial.copy()
            if case == 'missing':
                del entries[notice]
            elif case == 'extra':
                entries[prefix+'unused'] = b'ignored?'
            elif case == 'replacement':
                entries[notice] = b'replaced'
            elif case == 'forged-index':
                entries[index] = b'{"schema":1,"entries":[]}'
            else:
                entries['libs/renderer_uid_bridge'] = b'not for production'
            self.rehash_archive(entries)
            self.receipt['license_index_sha256'] = inputs.sha(entries[index])
            with self.subTest(case=case), self.assertRaisesRegex(ValueError, 'license|isolation research'):
                launch.verify_launch_archive(self.archive, self.receipt)

    def test_rehashing_archive_does_not_admit_retired_or_unbound_media(self):
        original = archive_entries(self.archive)
        for case, error in (('old-path', 'retired host path'), ('missing', 'Missing sealed'),
                            ('wrong-bytes', 'not bound')):
            entries = dict(original)
            runtime = json.loads(entries[launch.RUNTIME_MANIFEST_PATH])
            if case == 'old-path':
                runtime['media_inputs']['inputs']['sysroot'] = '/srv/' + 'wpe-build/sdk'
            elif case == 'missing':
                del runtime['media_inputs']
            else:
                runtime['media_inputs']['files']['lib/libv4l2.so.0'] = '0' * 64
            entries[launch.RUNTIME_MANIFEST_PATH] = json.dumps(runtime).encode()
            contract = json.loads(entries[launch.CONTRACT_PATH])
            manifest_sha256 = inputs.sha(entries[launch.RUNTIME_MANIFEST_PATH])
            contract['runtime_manifest_sha256'] = manifest_sha256
            self.receipt['runtime_manifest_sha256'] = manifest_sha256
            entries[launch.CONTRACT_PATH] = json.dumps(contract).encode()
            self.rehash_archive(entries, contract=True)
            with self.subTest(case=case), self.assertRaisesRegex(ValueError, error):
                launch.verify_launch_archive(self.archive, self.receipt)

    def test_ordinary_archive_rejects_webgl_timing_even_with_rehashed_manifest(self):
        original = archive_entries(self.archive)
        for flag in (True, 1, 'true'):
            entries = copy.deepcopy(original)
            manifest = json.loads(entries['manifest.json'])
            manifest['props']['browser_webgl_sync_timing'] = flag
            entries['manifest.json'] = json.dumps(manifest).encode()
            self.rehash_archive(entries)
            with self.subTest(flag=flag), self.assertRaisesRegex(ValueError, 'WebGL sync timing'):
                launch.verify_launch_archive(self.archive, self.receipt)

    def test_ordinary_archive_rejects_sync_experiment_even_with_rehashed_manifest(self):
        original = archive_entries(self.archive)
        for preset in ('baseline', 'driver-default', 'candidate', 'unknown', True, None):
            entries = copy.deepcopy(original)
            manifest = json.loads(entries['manifest.json'])
            manifest['props']['browser_webgl_sync_experiment'] = preset
            entries['manifest.json'] = json.dumps(manifest).encode()
            self.rehash_archive(entries)
            with self.subTest(preset=preset), self.assertRaisesRegex(ValueError, 'WebGL sync'):
                launch.verify_launch_archive(self.archive, self.receipt)

    def test_ordinary_archive_rejects_isolated_data_override(self):
        entries=archive_entries(self.archive)
        manifest=json.loads(entries['manifest.json'])
        manifest['props']['browser_diagnostic_data_tag']='lab-poki-next-20261107'
        entries['manifest.json']=json.dumps(manifest).encode()
        self.rehash_archive(entries)
        with self.assertRaisesRegex(ValueError,'Diagnostic data tag'):
            launch.verify_launch_archive(self.archive,self.receipt)

    def test_code_cache_trial_is_bounded_and_its_marker_is_in_the_bound_zip(self):
        entries=archive_entries(self.archive)
        runtime=json.loads(entries[launch.RUNTIME_MANIFEST_PATH])
        runtime.update(generated_code_cache_trial='profile-v1',
                       memory_policy=dict(accepted=False,compiler_profile='4-2'))
        runtime['platform']['available']='cooperative'
        runtime['launcher_inputs']['generated_code_cache_trial']='profile-v1'
        marker='assets/browser-runtime/generated-code-cache-policy'
        entries[marker]=b'profile-v1\n'
        runtime['files'].append(dict(path='generated-code-cache-policy',bytes=len(entries[marker]),sha256=inputs.sha(entries[marker])))
        manifest=json.loads(entries['manifest.json'])
        manifest['props'].update(browser_diagnostics=True,browser_diagnostic_capture=True,
            browser_input_enabled=True,browser_diagnostic_timeout_seconds=120,browser_diagnostic_data_tag='lab-code-cache')
        write_entries(self.archive,entries)
        self.receipt=seal_launch_fixture(self.archive,self.receipt,runtime=runtime,manifest=manifest)
        launch.verify_launch_archive(self.archive,self.receipt)
        sealed=archive_entries(self.archive)
        del sealed[marker];self.rehash_archive(sealed)
        with self.assertRaisesRegex(ValueError,'code-cache policy'):launch.verify_launch_archive(self.archive,self.receipt)
        write_entries(self.archive,entries)
        manifest['props'].update(browser_diagnostics=False,browser_diagnostic_capture=False,
            browser_diagnostic_timeout_seconds=0,browser_diagnostic_data_tag='')
        self.receipt=seal_launch_fixture(self.archive,self.receipt,runtime=runtime,manifest=manifest)
        with self.assertRaisesRegex(ValueError,'Code-cache'):launch.verify_launch_archive(self.archive,self.receipt)

    def test_ordinary_archive_rejects_upload_reclaim_marker_after_resealing(self):
        from gpu_upload_reclaim_policy import MARKER, VERSION
        entries = archive_entries(self.archive)
        runtime = json.loads(entries[launch.RUNTIME_MANIFEST_PATH])
        entries['assets/browser-runtime/' + MARKER] = (VERSION + '\n').encode()
        runtime['files'].append(dict(path=MARKER, bytes=len(entries['assets/browser-runtime/' + MARKER]),
            sha256=inputs.sha(entries['assets/browser-runtime/' + MARKER])))
        write_entries(self.archive, entries)
        self.receipt = seal_launch_fixture(self.archive, self.receipt, runtime=runtime)
        with self.assertRaisesRegex(ValueError, 'GPU upload reclamation: unbound archived marker'):
            launch.verify_launch_archive(self.archive, self.receipt)

    def test_package_version_is_strict_and_is_the_only_app_version_source(self):
        path = launch.PROJECT/'package.json'
        package = json.loads(path.read_bytes())
        for version in (None, True, 1, '1.2', '1.2.3.4', '01.2.3', '1.02.3', '1.2.03',
                '-1.2.3', '1.2.3-beta', '1.2.3+build', '1.2.3\n', ' 1.2.3', '\u0661.2.3'):
            path.write_text(json.dumps(dict(package, version=version)))
            with self.subTest(version=version), self.assertRaisesRegex(ValueError, 'three canonical integers'):
                launch.package_metadata()
        path.write_text(json.dumps(dict(package, version='2.17.308')))
        self.assertEqual(launch.archive_filename(launch.package_metadata()['version']),
            launch.APP_ID+'.2_17_308.amr')
        self.assertEqual(json.loads(launch.package_assets()[launch.APP_PATH]),
            dict(schema_version=1, appid=launch.APP_ID, version='2.17.308'))

    def test_optional_upload_is_hash_bound_separate_from_runtime_and_receipt(self):
        entries = archive_entries(self.archive)
        original_runtime = entries[launch.RUNTIME_MANIFEST_PATH]
        entries.update(launch.package_assets(FAKE_TOKEN))
        write_entries(self.archive, entries)
        seal_launch_fixture(self.archive, self.receipt)
        contract = launch.verify_launch_archive(self.archive, self.receipt)
        entries = archive_entries(self.archive)
        self.assertEqual(entries[launch.RUNTIME_MANIFEST_PATH], original_runtime)
        self.assertEqual(json.loads(entries[launch.UPLOAD_PATH]),
            dict(endpoint='https://cdn.ls-jl.cn/api/logs', token=FAKE_TOKEN))
        self.assertEqual(contract['package_assets'][launch.UPLOAD_PATH], inputs.sha(entries[launch.UPLOAD_PATH]))
        self.assertTrue(self.receipt['log_upload_configured'])
        for value in (contract, self.receipt, json.loads(original_runtime), json.loads(entries['manifest.json'])):
            self.assertNotIn(FAKE_TOKEN, json.dumps(value))

    def test_sidecar_closure_and_bytes_cannot_be_changed_by_rehashing_archive(self):
        original = archive_entries(self.archive)
        for fault in ('missing-app', 'changed-app', 'extra-upload', 'missing-binding', 'extra-binding'):
            entries = copy.deepcopy(original)
            contract = json.loads(entries[launch.CONTRACT_PATH])
            if fault == 'missing-app':del entries[launch.APP_PATH]
            elif fault == 'changed-app':entries[launch.APP_PATH] += b'\n'
            elif fault == 'extra-upload':entries[launch.UPLOAD_PATH] = launch.package_assets(FAKE_TOKEN)[launch.UPLOAD_PATH]
            elif fault == 'missing-binding':contract['package_assets'] = {}
            else:contract['package_assets']['assets/unowned.json'] = '0'*64
            entries[launch.CONTRACT_PATH] = json.dumps(contract).encode()
            self.rehash_archive(entries, contract=True)
            with self.subTest(fault=fault), self.assertRaisesRegex(ValueError, 'package asset'):
                launch.verify_launch_archive(self.archive, self.receipt)

    def test_rebound_invalid_sidecar_shapes_versions_and_endpoints_are_rejected(self):
        original = archive_entries(self.archive)
        app = json.loads(original[launch.APP_PATH])
        faults = [(launch.APP_PATH, value) for value in (
            dict(app, schema_version=True), dict(app, schema_version=2), dict(app, appid='other'),
            dict(app, version='99.0.0'), dict(app, extra=True), {})]
        faults += [(launch.UPLOAD_PATH, value) for value in (
            dict(endpoint='http://example.invalid/logs', token=FAKE_TOKEN),
            dict(endpoint=launch.UPLOAD_ENDPOINT, token='weak'),
            dict(endpoint=launch.UPLOAD_ENDPOINT, token=FAKE_TOKEN, extra=True))]
        for name, value in faults:
            entries = copy.deepcopy(original)
            entries[name] = json.dumps(value).encode()
            contract = json.loads(entries[launch.CONTRACT_PATH])
            contract['package_assets'][name] = inputs.sha(entries[name])
            entries[launch.CONTRACT_PATH] = json.dumps(contract).encode()
            self.receipt['log_upload_configured'] = name == launch.UPLOAD_PATH
            self.rehash_archive(entries, contract=True)
            with self.subTest(name=name, fields=list(value)), self.assertRaises(ValueError):
                launch.verify_launch_archive(self.archive, self.receipt)

    def test_upload_mode_configured_flag_and_secret_metadata_are_enforced(self):
        entries = archive_entries(self.archive)
        entries.update(launch.package_assets(FAKE_TOKEN))
        write_entries(self.archive, entries)
        seal_launch_fixture(self.archive, self.receipt)
        valid = copy.deepcopy(self.receipt)
        for value in (None, False, 'true', 1):
            receipt = dict(valid, log_upload_configured=value)
            with self.subTest(flag=value), self.assertRaisesRegex(ValueError, 'configured flag'):
                launch.verify_launch_archive(self.archive, receipt)
        for key in ('token', 'authorization', 'bearer_token'):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'credentials'):
                launch.verify_launch_archive(self.archive, dict(valid, nested={key:FAKE_TOKEN}))
        with self.assertRaisesRegex(ValueError, 'credential outside'):
            launch.verify_launch_archive(self.archive, dict(valid, note=FAKE_TOKEN))
        with zipfile.ZipFile(self.archive) as package:
            rows = [(item, package.read(item)) for item in package.infolist()]
        for mode in (0o100644, 0o120600):
            with zipfile.ZipFile(self.archive, 'w') as package:
                for item, raw in rows:
                    if item.filename == launch.UPLOAD_PATH:item.external_attr = mode << 16
                    package.writestr(item, raw)
            valid['archive_sha256'] = launch.digest(self.archive)
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                launch.verify_launch_archive(self.archive, valid)

    def test_source_only_guards_reject_generated_assets_and_inline_configuration(self):
        for name in (launch.APP_PATH, launch.UPLOAD_PATH, 'src/assets/browser-log-upload.json',
                'chromium/browser-log-upload.json'):
            target = launch.PROJECT/name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(b'{}')
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'forbidden in source'):
                launch.current_source_inputs()
            target.unlink()
        path = launch.PROJECT/'src/app.json'
        config = json.loads(path.read_bytes())
        config['props']['log_upload'] = dict(endpoint=launch.UPLOAD_ENDPOINT, token=FAKE_TOKEN)
        path.write_text(json.dumps(config))
        with self.assertRaisesRegex(ValueError, 'credentials'):
            launch.current_source_inputs()

    def test_central_fixture_contains_the_real_build_bound_keyboard_payload(self):
        entries = archive_entries(self.archive)
        runtime = json.loads(entries[launch.RUNTIME_MANIFEST_PATH])
        root = self.root/'runtime'
        for row in runtime['files']:
            path = root/inputs.relative(row['path'])
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(entries['assets/browser-runtime/'+row['path']])
            path.chmod(0o644)
        self.assertTrue(pinyin.verify_runtime(root, runtime))
        self.assertEqual(set(runtime['engine_build']['outputs']), {'pen_browser', 'pen_state', 'pen-update-verify'})
        del entries['assets/browser-runtime/share/pinyin/dictionary.data']
        self.rehash_archive(entries)
        with self.assertRaisesRegex(ValueError, 'invalid or incomplete package metadata'):
            launch.verify_launch_archive(self.archive, self.receipt)

    def test_missing_marker_and_wrong_version_are_never_inferred_from_missing_options(self):
        original = archive_entries(self.archive)
        for mutation in ('missing', 'version'):
            entries = copy.deepcopy(original)
            if mutation == 'missing':del entries[launch.CONTRACT_PATH]
            else:
                contract = json.loads(entries[launch.CONTRACT_PATH]);contract['version'] = 'historical'
                entries[launch.CONTRACT_PATH] = json.dumps(contract).encode()
            self.rehash_archive(entries, contract=mutation == 'version')
            with self.subTest(mutation=mutation), self.assertRaisesRegex(ValueError, 'launch contract'):
                launch.verify_launch_archive(self.archive, self.receipt)

    def test_archive_marker_and_payload_mismatches_are_independently_rejected(self):
        original = archive_entries(self.archive)
        original_receipt = copy.deepcopy(self.receipt)
        for mutation in ('archive', 'marker', launch.JSAPI_PATH, launch.RUNTIME_MANIFEST_PATH):
            self.receipt = copy.deepcopy(original_receipt)
            write_entries(self.archive, original)
            entries = copy.deepcopy(original)
            if mutation == 'archive':self.receipt['archive_sha256'] = '0' * 64
            elif mutation == 'marker':
                entries[launch.CONTRACT_PATH] += b'\n';self.rehash_archive(entries)
            else:
                entries[mutation] += b'changed';self.rehash_archive(entries)
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                launch.verify_launch_archive(self.archive, self.receipt)

    def test_every_critical_source_and_missing_or_extra_source_binding_is_rejected(self):
        original = archive_entries(self.archive)
        for name in ('jsapi/src/jsapi_browser/BrowserSpawn.cpp', 'chromium/embedder/pen_window.cc', 'missing', 'extra'):
            entries = copy.deepcopy(original);contract = json.loads(entries[launch.CONTRACT_PATH])
            if name == 'missing':del contract['source_inputs']['src/app.json']
            elif name == 'extra':contract['source_inputs']['unrelated'] = '0' * 64
            else:contract['source_inputs'][name] = '0' * 64
            entries[launch.CONTRACT_PATH] = json.dumps(contract).encode();self.rehash_archive(entries, contract=True)
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'production launch sources'):
                launch.verify_launch_archive(self.archive, self.receipt)

    def test_current_critical_sources_are_rehashed_not_cached(self):
        launch.verify_launch_archive(self.archive,self.receipt)
        for name in ('jsapi/src/jsapi_browser/BrowserSpawn.cpp', 'src/app.json',
                'chromium/embedder/pen_window.cc', 'chromium/shared/pen-host-scene.h',
                'chromium/runtime/pen-supervisor.cc', 'chromium/platform/pen-backend.c',
                'jsapi/iot-miniapp-sdk/include/jqutil_v2/JQTypes.h',
                'scripts/jsapi_manifest.mjs', 'chromium/patches/series'):
            path=launch.PROJECT/name;original=path.read_bytes()
            try:
                path.write_bytes(original+b'\nchanged after packaging\n')
                with self.subTest(name=name),self.assertRaisesRegex(ValueError,'production launch sources|invalid or incomplete package metadata'):
                    launch.verify_launch_archive(self.archive,self.receipt)
            finally:path.write_bytes(original)

    def test_added_deleted_and_renamed_inputs_are_rejected(self):
        path = launch.PROJECT/'jsapi/src/jsapi_browser/new-production.hpp'
        path.write_bytes(b'new production include')
        with self.assertRaisesRegex(ValueError, 'production launch sources'):
            launch.verify_launch_archive(self.archive, self.receipt)
        path.unlink()
        path = launch.PROJECT/'jsapi/src/jsapi_browser/BrowserSpawn.cpp'
        renamed = path.with_suffix('.renamed')
        path.rename(renamed)
        with self.assertRaises(ValueError):launch.verify_launch_archive(self.archive, self.receipt)
        renamed.unlink()
        with self.assertRaises(ValueError):launch.verify_launch_archive(self.archive, self.receipt)

    def test_resigning_current_contract_cannot_promote_stale_engine_or_jsapi(self):
        original = archive_entries(self.archive)
        for name in ('chromium/embedder/pen_window.cc', 'jsapi/src/jsapi_browser/BrowserSpawn.cpp',
                'chromium/patches/0530-index-out-of-order-pending-layers.patch',
                'jsapi/iot-miniapp-sdk/include/jqutil_v2/JQTypes.h'):
            path = launch.PROJECT/name
            before = path.read_bytes()
            path.write_bytes(before+b'\n// production fix after completed build\n')
            entries = copy.deepcopy(original)
            contract = json.loads(entries[launch.CONTRACT_PATH])
            contract['source_inputs'] = launch.current_source_inputs()
            entries[launch.CONTRACT_PATH] = json.dumps(contract).encode()
            self.rehash_archive(entries, contract=True)
            try:
                with self.subTest(name=name), self.assertRaises((ValueError, AssertionError)):
                    launch.verify_launch_archive(self.archive, self.receipt)
                with self.assertRaises((ValueError, AssertionError)):
                    launch.make_launch_contract(contract['jsapi_sha256'], contract['runtime_manifest_sha256'],
                        runtime=json.loads(entries[launch.RUNTIME_MANIFEST_PATH]),
                        jsapi_build_text=entries[launch.JSAPI_RECEIPT_PATH])
            finally:
                path.write_bytes(before)

    def test_missing_stale_and_binary_mismatched_jsapi_build_receipts_fail(self):
        original = archive_entries(self.archive)
        for fault in ('missing', 'unbound-binary', 'missing-source', 'extra-source'):
            entries = copy.deepcopy(original)
            if fault == 'missing':del entries[launch.JSAPI_RECEIPT_PATH]
            else:
                build = json.loads(entries[launch.JSAPI_RECEIPT_PATH])
                if fault == 'unbound-binary':build['sha256'] = '0'*64
                elif fault == 'missing-source':del build['source_inputs']['jsapi/src/jsapi_browser/BrowserSpawn.cpp']
                else:build['source_inputs']['jsapi/src/unbuilt.h'] = '0'*64
                entries[launch.JSAPI_RECEIPT_PATH] = json.dumps(build).encode()
                contract = json.loads(entries[launch.CONTRACT_PATH])
                contract['jsapi_build_sha256'] = self.receipt['jsapi_build_sha256'] = inputs.sha(entries[launch.JSAPI_RECEIPT_PATH])
                entries[launch.CONTRACT_PATH] = json.dumps(contract).encode()
            self.rehash_archive(entries, contract=fault != 'missing')
            with self.subTest(fault=fault), self.assertRaises(ValueError):
                launch.verify_launch_archive(self.archive, self.receipt)

    def test_engine_receipt_chain_and_real_archived_outputs_are_enforced(self):
        original = archive_entries(self.archive)
        for fault in ('engine-kind', 'overlay-receipt', 'source-receipt', 'gn-args',
                'production-deps', 'engine-output', 'engine-producer', 'helper-input',
                'platform-input', 'archived-engine', 'archived-state'):
            entries = copy.deepcopy(original)
            runtime = json.loads(entries[launch.RUNTIME_MANIFEST_PATH])
            engine = runtime['engine_build']
            if fault == 'engine-kind':engine['kind'] = 'unfinished'
            elif fault == 'overlay-receipt':engine['inputs']['embedder_inputs'] = '0'*64
            elif fault == 'source-receipt':engine['inputs']['source_inputs'] = '0'*64
            elif fault == 'gn-args':engine['inputs']['args_gn'] = '0'*64
            elif fault == 'production-deps':engine['inputs']['production_dependencies'] = '0'*64
            elif fault == 'engine-output':engine['outputs']['pen_browser'] = '0'*64
            elif fault == 'engine-producer':engine['producer_inputs'] = {}
            elif fault == 'helper-input':runtime['helper_inputs']['chromium/runtime/pen-supervisor.cc'] = '0'*64
            elif fault == 'platform-input':runtime['platform']['build']['inputs'] = {}
            elif fault == 'archived-engine':entries['assets/browser-runtime/pen_browser'] += b'old engine'
            else:entries['assets/browser-runtime/pen_state'] += b'old state'
            entries[launch.RUNTIME_MANIFEST_PATH] = json.dumps(runtime).encode()
            contract = json.loads(entries[launch.CONTRACT_PATH])
            contract['runtime_manifest_sha256'] = self.receipt['runtime_manifest_sha256'] = inputs.sha(entries[launch.RUNTIME_MANIFEST_PATH])
            entries[launch.CONTRACT_PATH] = json.dumps(contract).encode()
            self.rehash_archive(entries, contract=True)
            with self.subTest(fault=fault), self.assertRaises(ValueError):
                launch.verify_launch_archive(self.archive, self.receipt)
    def test_wrong_app_engine_and_obsolete_options_are_rejected(self):
        original = archive_entries(self.archive)
        for key in ('appid', 'engine', *launch.OBSOLETE_OPTIONS):
            values = ((False, True, None) if key in launch.OBSOLETE_OPTIONS else
                ('8001779591038449', '8001779591038450') if key == 'appid' else ('wrong',))
            for value in values:
                entries = copy.deepcopy(original);manifest = json.loads(entries['manifest.json'])
                if key == 'appid':manifest['appid'] = value
                elif key == 'engine':manifest['props']['browser_engine'] = 'other'
                else:manifest['props'][key] = value
                entries['manifest.json'] = json.dumps(manifest).encode();self.rehash_archive(entries)
                with self.subTest(key=key,value=value), self.assertRaises(ValueError):
                    launch.verify_launch_archive(self.archive, self.receipt)
        for key in launch.OBSOLETE_OPTIONS:
            receipt = dict(self.receipt, **{key: False})
            with self.subTest(receipt_key=key), self.assertRaisesRegex(ValueError, 'obsolete import options'):
                launch.verify_launch_archive(self.archive, receipt)

    def test_no_environment_bypass_and_duplicate_json_cannot_change_contract(self):
        entries = archive_entries(self.archive);del entries[launch.CONTRACT_PATH];self.rehash_archive(entries)
        with patch.dict(os.environ, CHROMIUM_SKIP_LAUNCH_CONTRACT='1', CHROMIUM_ALLOW_HISTORICAL_LAUNCH='1'), \
                self.assertRaises(ValueError):
            launch.verify_launch_archive(self.archive, self.receipt)
        entries[launch.CONTRACT_PATH] = b'{"version":"old","version":"chromium-standalone-v1"}'
        self.rehash_archive(entries, contract=True)
        with self.assertRaisesRegex(ValueError, 'duplicate JSON key'):
            launch.verify_launch_archive(self.archive, self.receipt)

    def test_non_chromium_keyboard_cannot_be_promoted_for_launch(self):
        original = archive_entries(self.archive)
        for renderer in (None, 'system', 'falcon', 'lvgl'):
            entries = copy.deepcopy(original)
            manifest = json.loads(entries['manifest.json'])
            manifest['props']['browser_keyboard_renderer'] = renderer
            entries['manifest.json'] = json.dumps(manifest).encode()
            self.rehash_archive(entries)
            with self.subTest(renderer=renderer), self.assertRaisesRegex(ValueError, 'keyboard package'):
                launch.verify_launch_archive(self.archive, self.receipt)

    def test_old_packages_fail_all_direct_launch_actors_before_adb(self):
        import miniapp_rotation_trial as rotation
        import ordinary_package_trial as ordinary
        import second_sku_platform_trial as second
        import ordinary_lifecycle_trial as lifecycle
        import ordinary_y07_ui_trial as ui
        import ordinary_capture_matrix as matrix
        import stock_mali_trial as stock
        original = archive_entries(self.archive)
        for actor in ('session', 'rotation', 'rotation-media', 'second', 'ordinary', 'lifecycle', 'ui', 'matrix', 'stock', 'cpu-ab'):
            for old_options in (False, True):
                entries = copy.deepcopy(original);del entries[launch.CONTRACT_PATH]
                receipt = dict(self.receipt, gpu_mode='off', diagnostic_capture=True)
                if old_options:
                    receipt['import_wpe_data'] = True
                    manifest = json.loads(entries['manifest.json']);manifest['props']['browser_import_wpe_data'] = True
                    entries['manifest.json'] = json.dumps(manifest).encode()
                write_entries(self.archive, entries)
                receipt['archive_sha256'] = hashlib.sha256(self.archive.read_bytes()).hexdigest()
                (self.root/'package-receipt.json').write_text(json.dumps(receipt))
                argv = ['trial', '--serial', 'never-use-a-device', '--archive', str(self.archive),
                    '--output', str(self.root/'unused')]
                if actor == 'second':argv += ['--injector', str(self.root/'unused-injector')]
                if actor == 'rotation-media':argv += ['--media-actions','--fixture-directory',str(self.root)]
                if actor == 'lifecycle':argv += ['--device-profile','x7-landscape']
                if actor == 'matrix':
                    argv[argv.index('never-use-a-device')]='MEB0400008900794'
                    argv += ['--fixtures',str(self.root)]
                if actor == 'cpu-ab':
                    argv=['trial','--serial','never-use-a-device','--off-runtime',str(self.root),
                        '--on-runtime',str(self.root),'--off-archive',str(self.archive),'--on-archive',str(self.archive),
                        '--fixture-directory',str(self.root),'--output',str(self.root/'unused')]
                with self.subTest(actor=actor,old_options=old_options), patch.object(sys, 'argv', argv), \
                        patch('subprocess.check_output') as device, patch('subprocess.run') as commands, \
                        patch.object(ordinary, 'require_image_module', return_value=object()):
                    with self.assertRaisesRegex(ValueError, 'Browser launch admission'):
                        if actor == 'session':
                            runpy.run_path(str(Path(rotation.__file__).with_name('miniapp_session_trial.py')), run_name='__main__')
                        elif actor == 'cpu-ab':
                            runpy.run_path(str(Path(rotation.__file__).with_name('cpu_vpu_ab_trial.py')),run_name='__main__')
                        elif actor == 'stock':stock.browser_configuration(self.archive,self.root,self.root/'capture')
                        else:{'rotation':rotation.main,'rotation-media':rotation.main,'second':second.main,
                            'ordinary':ordinary.main,'lifecycle':lifecycle.main,'ui':ui.main,'matrix':matrix.main}[actor]()
                    device.assert_not_called();commands.assert_not_called()
                    self.assertFalse((self.root/'unused').exists())


class PackageSidecarBuilderTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='pen-package-sidecars-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.project = snapshot_project(self.root/'project')
        self.enterContext(patch.object(launch, 'PROJECT', self.project))
        self.enterContext(patch.object(pinyin, 'PROJECT', self.project))
        self.script = self.project/'chromium/build_miniapp.py'
        seed = self.root/'synthetic.amr'
        write_entries(seed, {'assets/browser-runtime/session-policy':b'lifetime-v1\n'})
        runtime = dict(engine='pen_browser', session_policy='lifetime-v1',
            distribution_variant='cpu-clean', gpu_kernel_policy='not-packaged')
        bind_test_assets(self, runtime)
        seal_launch_fixture(seed, {}, runtime=runtime)
        entries = archive_entries(seed)
        self.runtime = self.root/'runtime'
        for name, raw in entries.items():
            if name.startswith('assets/browser-runtime/'):
                target = self.runtime/name.removeprefix('assets/browser-runtime/')
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(raw)
                target.chmod(0o644)
        self.runtime_before = {p.relative_to(self.runtime).as_posix():p.read_bytes()
            for p in self.runtime.rglob('*') if p.is_file()}
        self.jsapi = self.root/'jsapi/libjsapi_browser.so'
        self.jsapi.parent.mkdir()
        self.jsapi.write_bytes(entries[launch.JSAPI_PATH])
        (self.jsapi.parent/'build-manifest.json').write_bytes(entries[launch.JSAPI_RECEIPT_PATH])
        self.token_file = self.root/'fake-bearer'
        self.token_file.write_text(FAKE_TOKEN)
        self.token_file.chmod(0o600)
        self.output = self.root/'packages'
        self.commands = []

    def external(self, command, **kwargs):
        self.commands.append((command, kwargs))
        if Path(command[0]).name != 'aiot-cli':
            return
        self.assertTrue(kwargs.get('capture_output'))
        stage = kwargs['cwd']
        metadata = json.loads((stage/'package.json').read_bytes())
        entries = {'manifest.json':json.dumps(dict(appid=metadata['appid'], version=metadata['version'],
            appName=metadata['appName'], props=json.loads((stage/'src/app.json').read_bytes())['props'])).encode(),
            'icon.png':(stage/'icon.png').read_bytes()}
        for directory in ('assets', 'libs'):
            for path in (stage/directory).rglob('*'):
                if path.is_file():entries[path.relative_to(stage).as_posix()] = path.read_bytes()
        write_entries(stage/launch.archive_filename(metadata['version']), entries)

    def invoke(self, flags=(), external=None):
        argv = [str(self.script), '--runtime', str(self.runtime), '--jsapi', str(self.jsapi),
            '--package-root', str(self.output), *flags]
        self.stdout, self.stderr = io.StringIO(), io.StringIO()
        loaded = set(sys.modules)
        try:
            with patch.object(sys, 'argv', argv), patch.object(sys, 'path', list(sys.path)), \
                    patch.object(subprocess, 'run', side_effect=external or self.external), \
                    patch('shutil.disk_usage', return_value=SimpleNamespace(free=4*1024**3)), \
                    contextlib.redirect_stdout(self.stdout), contextlib.redirect_stderr(self.stderr):
                return runpy.run_path(str(self.script), run_name='__main__')
        finally:
            # runpy's lazy policy imports must not retain deleted snapshot paths
            # when this suite shares an interpreter with other launch fixtures.
            for name in set(sys.modules) - loaded:
                path = getattr(sys.modules[name], '__file__', None)
                if path and Path(path).is_relative_to(self.project):
                    del sys.modules[name]

    def test_actual_builder_serializes_version_and_optional_upload_without_rebuilding_runtime(self):
        metadata = json.loads((self.project/'package.json').read_bytes())
        for index, configured in enumerate((False, True)):
            metadata['version'] = '2.17.'+str(index+308)
            (self.project/'package.json').write_text(json.dumps(metadata))
            self.output = self.root/('packages-'+str(index))
            flags = ['--log-upload-token-file', str(self.token_file)] if configured else ['--without-log-upload']
            self.invoke(flags)
            stage, = self.output.iterdir()
            archive = stage/launch.archive_filename(metadata['version'])
            receipt = json.loads((stage/'package-receipt.json').read_bytes())
            contract = launch.verify_launch_archive(archive, receipt)
            entries = archive_entries(archive)
            self.assertEqual(json.loads(entries[launch.APP_PATH]),
                dict(schema_version=1, appid=launch.APP_ID, version=metadata['version']))
            self.assertEqual(launch.UPLOAD_PATH in entries, configured)
            self.assertEqual(receipt['log_upload_configured'], configured)
            self.assertEqual(entries[launch.RUNTIME_MANIFEST_PATH], self.runtime_before['runtime-manifest.json'])
            self.assertEqual(set(contract['package_assets']),
                {launch.APP_PATH, launch.UPLOAD_PATH} if configured else {launch.APP_PATH})
            props = json.loads(entries['manifest.json'])['props']
            self.assertTrue(props['browser_input_enabled'])
            self.assertEqual(props['browser_keyboard_renderer'], 'chromium')
            self.assertFalse(props['browser_diagnostics'])
            self.assertEqual(props['browser_diagnostic_timeout_seconds'], 0)
            self.assertEqual(archive.stat().st_mode & 0o777, 0o600)
            if configured:
                self.assertEqual((stage/launch.UPLOAD_PATH).stat().st_mode & 0o777, 0o600)
                self.assertEqual(json.loads(entries[launch.UPLOAD_PATH]), dict(endpoint=launch.UPLOAD_ENDPOINT, token=FAKE_TOKEN))
            for text in (self.stdout.getvalue(), self.stderr.getvalue(), json.dumps(receipt), json.dumps(contract),
                    (stage/'package.json').read_text(), (stage/'runtime-package-source.json').read_text(),
                    repr(self.commands)):
                self.assertNotIn(FAKE_TOKEN, text)
        self.assertEqual({p.relative_to(self.runtime).as_posix():p.read_bytes()
            for p in self.runtime.rglob('*') if p.is_file()}, self.runtime_before)
        self.assertTrue(any('--read-only' in command for command, _ in self.commands))

    def test_missing_upload_choice_stops_before_commands_or_outputs(self):
        with self.assertRaises(SystemExit) as error:
            self.invoke()
        self.assertEqual(error.exception.code, 2)
        self.assertIn('Log upload credentials are required', self.stderr.getvalue())
        self.assertFalse(self.output.exists())
        self.assertEqual(self.commands, [])

    def test_offline_package_requires_explicit_choice_and_reports_warning(self):
        self.invoke(['--without-log-upload'])
        self.assertIn('OFFLINE PACKAGE', self.stderr.getvalue())
        stage, = self.output.iterdir()
        receipt = json.loads((stage/'package-receipt.json').read_bytes())
        self.assertFalse(receipt['log_upload_configured'])
        self.assertEqual(receipt['startup_diagnostics_policy'], 'consent')

    def test_beta_auto_upload_is_retired_before_staging(self):
        with self.assertRaises(SystemExit):
            self.invoke(['--beta-auto-upload', '--log-upload-token-file', str(self.token_file)])
        self.assertFalse(self.output.exists())
        self.assertEqual(self.commands, [])
    def test_conflicting_upload_flags_fail_before_staging(self):
        for flags in (['--beta-auto-upload'], ['--beta-auto-upload', '--without-log-upload'],
                ['--without-log-upload', '--log-upload-token-file', str(self.token_file)]):
            with self.subTest(flags=flags), self.assertRaises(SystemExit):
                self.invoke(flags)
            self.assertFalse(self.output.exists())
            self.assertEqual(self.commands, [])

    def test_beta_asset_cannot_exist_without_credentials_or_with_unknown_policy(self):
        with self.assertRaisesRegex(ValueError, 'explicit consent is required'):
            launch.package_assets(beta_auto_upload=True)
        for policy in ('auto', '', None, True):
            assets = launch.package_assets(FAKE_TOKEN)
            config = json.loads(assets[launch.UPLOAD_PATH])
            config['startup_policy'] = policy
            assets[launch.UPLOAD_PATH] = json.dumps(config).encode()
            with self.subTest(policy=policy), self.assertRaisesRegex(ValueError, 'invalid log upload sidecar'):
                launch.validate_package_assets(assets)

    def test_invalid_versions_stop_actual_builder_before_external_validation_or_staging(self):
        path = self.project/'package.json'
        metadata = json.loads(path.read_bytes())
        for version in ('1.2.3-beta', '1.2', '01.0.0', 123, None):
            path.write_text(json.dumps(dict(metadata, version=version)))
            with self.subTest(version=version), self.assertRaisesRegex(ValueError, 'three canonical integers'):
                self.invoke()
            self.assertFalse(self.output.exists())
            self.assertEqual(self.commands, [])

    def test_bad_external_token_files_fail_real_preflight_without_outputs_or_disclosure(self):
        for raw in (b'', b'A'*64, b'0123456789abcdef'*4, b'short', FAKE_TOKEN.encode()+b'\n', FAKE_TOKEN.encode()+b'\r\n',
                FAKE_TOKEN.encode()+b'\x00', FAKE_TOKEN.encode()+b' ', b'x'*4097, b'\xff'*32):
            self.token_file.write_bytes(raw)
            with self.subTest(size=len(raw)), self.assertRaises(ValueError):
                self.invoke(['--log-upload-token-file', str(self.token_file)])
            self.assertNotIn(FAKE_TOKEN, self.stderr.getvalue()+self.stdout.getvalue())
        self.token_file.write_text(FAKE_TOKEN)
        for mode in (0o644, 0o400, 0o660, 0o1600):
            self.token_file.chmod(mode)
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                self.invoke(['--log-upload-token-file', str(self.token_file)])
        self.token_file.chmod(0o600)
        linked = self.root/'linked-token';linked.symlink_to(self.token_file)
        linked_dir = self.root/'linked-dir';linked_dir.symlink_to(self.root, target_is_directory=True)
        hardlink = self.root/'hardlink';os.link(self.token_file, hardlink)
        fifo = self.root/'fifo';os.mkfifo(fifo, 0o600)
        for path in (Path('relative'), linked, linked_dir/self.token_file.name, self.root, fifo,
                self.root/'missing', self.token_file):
            with self.subTest(path=path.name), self.assertRaises(ValueError):
                self.invoke(['--log-upload-token-file', str(path)])
        hardlink.unlink()
        with patch.object(os, 'geteuid', return_value=os.geteuid()+1), self.assertRaises(ValueError):
            self.invoke(['--log-upload-token-file', str(self.token_file)])
        for directory in (self.project, self.runtime):
            target = directory/'fake-token'
            target.write_text(FAKE_TOKEN);target.chmod(0o600)
            with self.subTest(directory=directory.name), self.assertRaises(ValueError):
                self.invoke(['--log-upload-token-file', str(target)])
            target.unlink()
        self.assertFalse(self.output.exists())
        self.assertEqual(self.commands, [])

    def test_inline_supplied_secret_in_production_source_is_rejected(self):
        target = self.project/'src/inlined-token.txt'
        target.write_text(FAKE_TOKEN)
        with self.assertRaisesRegex(ValueError, 'credential is forbidden in production source'):
            self.invoke(['--log-upload-token-file', str(self.token_file)])
        self.assertFalse(self.output.exists())
        self.assertEqual(self.commands, [])

    def test_runtime_cache_metadata_cannot_leak_a_token_into_export_receipt(self):
        path = self.runtime/'runtime-manifest.json'
        manifest = json.loads(path.read_bytes())
        manifest['content_identity'] = dict(note=FAKE_TOKEN)
        path.write_text(json.dumps(manifest))
        with self.assertRaisesRegex(ValueError, 'credential outside'):
            self.invoke(['--log-upload-token-file', str(self.token_file)])
        self.assertFalse(self.output.exists())
        self.assertEqual(self.commands, [])

    def test_packager_failure_does_not_disclose_child_output(self):
        def fail(command, **kwargs):
            if Path(command[0]).name == 'aiot-cli':
                self.assertTrue(kwargs['capture_output'])
                raise subprocess.CalledProcessError(1, command, output=FAKE_TOKEN, stderr=FAKE_TOKEN)
            return self.external(command, **kwargs)
        with self.assertRaisesRegex(ValueError, 'output withheld') as error:
            self.invoke(['--log-upload-token-file', str(self.token_file)], external=fail)
        self.assertNotIn(FAKE_TOKEN, str(error.exception)+self.stdout.getvalue()+self.stderr.getvalue())


if __name__ == '__main__':unittest.main()
