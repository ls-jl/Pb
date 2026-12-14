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
"""Read-only regression against the audit's actual historical runtime, when present."""
import hashlib
import copy
import json
from pathlib import Path
import runpy
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import package_launch as launch
import pinyin_inputs as pinyin
import package_inputs as inputs
from launch_archive_fixture import (snapshot_project, synthetic_mpp_receipts, seal_launch_fixture,
    archive_entries, write_entries)

PROJECT = Path(__file__).resolve().parents[2]
RUNTIME = Path('/srv/Pb-build/Pb/runtimes/pen-m150-c075c7b7a414-8e98b050c7085efb')


@unittest.skipUnless((RUNTIME/'runtime-manifest.json').is_file(), 'audit historical runtime not available')
class HistoricalBuildTests(unittest.TestCase):
    def test_actual_old_runtime_stays_inspectable_but_cannot_be_packaged_or_resigned(self):
        path = RUNTIME/'runtime-manifest.json'
        raw, timestamp = path.read_bytes(), path.stat().st_mtime_ns
        manifest = json.loads(raw)
        self.assertTrue(pinyin.verify_runtime(RUNTIME, manifest))
        with self.assertRaisesRegex(AssertionError, 'stale engine source/overlay'):
            pinyin.verify_package(RUNTIME, manifest)
        jsapi = Path('/srv/Pb-build/Pb/stage/jsapi/libjsapi_browser.so')
        self.assertNotIn('helper_build', manifest.get('mali_redistribution') or {})
        with self.assertRaisesRegex(ValueError, 'Current GPU package requires helper_build'):
            launch.make_launch_contract(hashlib.sha256(jsapi.read_bytes()).hexdigest(),
                hashlib.sha256(raw).hexdigest(), runtime=manifest,
                jsapi_build_text=(jsapi.parent/'build-manifest.json').read_bytes())
        with tempfile.TemporaryDirectory(prefix='pen-old-package-rejection-') as temporary:
            output = Path(temporary)/'must-not-exist'
            argv = ['build_miniapp.py', '--without-log-upload', '--runtime', str(RUNTIME), '--package-root', str(output)]
            with patch.object(sys, 'argv', argv), patch('subprocess.run') as external, \
                    patch('shutil.copytree') as copy, patch('tempfile.mkdtemp') as stage, \
                    patch.object(pinyin, 'verify_package', wraps=pinyin.verify_package) as current_sources:
                with self.assertRaisesRegex(AssertionError, '^Unsupported encoder ABI$'):
                    runpy.run_path(str(PROJECT/'chromium/build_miniapp.py'), run_name='__main__')
                current_sources.assert_not_called()
                external.assert_not_called()
                copy.assert_not_called()
                stage.assert_not_called()
            self.assertFalse(output.exists())
        self.assertEqual(path.read_bytes(), raw)
        self.assertEqual(path.stat().st_mtime_ns, timestamp)


class JsapiBuildInputsTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='pen-jsapi-build-inputs-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.project = snapshot_project(self.root/'project')
        self.node = shutil.which('node')
        self.compiler = shutil.which('cc')
        if not self.node or not self.compiler:self.skipTest('node and host C compiler required')
        self.binary = self.root/'libfixture.so'
        subprocess.run([self.compiler, '-shared', '-fPIC', '-x', 'c', '-', '-o', str(self.binary)],
            input='int package_fixture(void) { return 7; }\n', text=True, check=True, capture_output=True)
        self.receipt = self.root/'build-manifest.json'

    def command(self, operation):
        # Both are intentionally outside the script's repository.
        return subprocess.run([self.node, str(self.project/'scripts/jsapi_manifest.mjs'), operation,
            str(self.binary), str(self.receipt), self.compiler], cwd=self.root,
            env=dict(os.environ, PROJECT_ROOT=str(self.root/'old-unrelated-repository')),
            text=True, capture_output=True)

    def test_real_writer_and_checker_ignore_inherited_root_and_cwd(self):
        result = self.command('write')
        self.assertEqual(result.returncode, 0, result.stderr)
        record = json.loads(self.receipt.read_bytes())
        self.assertEqual(record['schema'], 2)
        self.assertEqual(record['source_inputs'], inputs.jsapi_inputs(self.project))
        inputs.verify_jsapi(record, inputs.sha(self.binary.read_bytes()), project=self.project)
        result = self.command('check')
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_new_header_resources_shared_inputs_and_removed_files_invalidate_real_receipt(self):
        result = self.command('write')
        self.assertEqual(result.returncode, 0, result.stderr)
        original = self.receipt.read_bytes()
        for name in ('jsapi/new-root-header.h', 'jsapi/src/jsapi_browser/new.hpp', 'jsapi/iot-miniapp-sdk/new-resource.data',
                'chromium/shared/new-header.inc'):
            path = self.project/name
            path.write_bytes(b'new production dependency\n')
            with self.subTest(name=name):
                result = self.command('check')
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('provenance mismatch', result.stderr)
                with self.assertRaisesRegex(ValueError, 'JSAPI build inputs'):
                    inputs.verify_jsapi(json.loads(original), inputs.sha(self.binary.read_bytes()), project=self.project)
            path.unlink()
        path = self.project/'jsapi/src/jsapi_browser/BrowserSpawn.cpp'
        path.unlink()
        self.assertNotEqual(self.command('check').returncode, 0)
        self.assertEqual(self.receipt.read_bytes(), original)

    def test_legacy_schema_and_changed_binary_cannot_pass_current_build_admission(self):
        result = self.command('write')
        self.assertEqual(result.returncode, 0, result.stderr)
        record = json.loads(self.receipt.read_bytes())
        record['schema'] = 1
        with self.assertRaisesRegex(ValueError, 'output/build receipt'):
            inputs.verify_jsapi(record, inputs.sha(self.binary.read_bytes()), project=self.project)
        self.binary.write_bytes(self.binary.read_bytes()+b'changed after build')
        self.assertNotEqual(self.command('check').returncode, 0)


class NativeMppBuildInputsTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='pen-package-native-inputs-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.project = snapshot_project(self.root/'project')
        replacement = patch.object(launch, 'PROJECT', self.project)
        replacement.start()
        self.addCleanup(replacement.stop)
        direct, encoder = synthetic_mpp_receipts(self.project)
        self.archive = self.root/'native.amr'
        version = encoder['inputs']['encoder_abi_version']
        write_entries(self.archive, {f'assets/browser-runtime/lib/libpen_mpp_encoder.so.{version}':b'fixture encoder output',
            'assets/browser-runtime/mpp-encoder':b'h264\n'})
        self.runtime = dict(engine='pen_browser', mpp_backend='direct', mpp_encoder_inputs=encoder)
        self.receipt = seal_launch_fixture(self.archive, {}, runtime=self.runtime)
        self.assertEqual(self.runtime['direct_mpp_inputs'], direct)

    def test_current_native_receipts_pass_build_contract_and_archive_admission(self):
        entries = archive_entries(self.archive)
        jsapi = json.loads(entries[launch.JSAPI_RECEIPT_PATH])
        inputs.verify_builds(self.runtime, jsapi, inputs.sha(entries[launch.JSAPI_PATH]), project=self.project)
        launch.verify_launch_archive(self.archive, self.receipt)
        for section, key, implementation in (('direct_mpp_inputs', 'sources', 'media/pen_mpp.cc'),
                ('mpp_encoder_inputs', 'source', 'encoder/pen_mpp_encoder.cc')):
            self.assertIn(implementation, self.runtime[section]['inputs'][key])
            self.assertNotIn('chromium/'+implementation, self.runtime['local_keyboard']['inputs'])
            self.assertNotIn('chromium/'+implementation, self.runtime['helper_inputs'])

    def test_implementation_only_change_cannot_be_resigned_or_admitted(self):
        original = archive_entries(self.archive)
        for name, label in (('media/pen_mpp.cc', 'direct MPP'), ('encoder/pen_mpp_encoder.cc', 'encoder')):
            path = self.project/'chromium'/name
            before = path.read_bytes()
            path.write_bytes(before+b'\n// implementation changed after native build\n')
            try:
                entries = copy.deepcopy(original)
                contract = json.loads(entries[launch.CONTRACT_PATH])
                with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'stale '+label+' source'):
                    launch.make_launch_contract(contract['jsapi_sha256'], contract['runtime_manifest_sha256'],
                        runtime=self.runtime, jsapi_build_text=entries[launch.JSAPI_RECEIPT_PATH])
                # Even a manually refreshed source contract must recheck native build evidence.
                contract['source_inputs'] = launch.current_source_inputs()
                entries[launch.CONTRACT_PATH] = json.dumps(contract).encode()
                write_entries(self.archive, entries)
                receipt = dict(self.receipt, archive_sha256=launch.digest(self.archive),
                    launch_contract_sha256=inputs.sha(entries[launch.CONTRACT_PATH]))
                with self.assertRaisesRegex(ValueError, 'stale '+label+' source'):
                    launch.verify_launch_archive(self.archive, receipt)
            finally:
                path.write_bytes(before)

    def test_every_receipted_native_source_is_compared(self):
        for section, key in (('direct_mpp_inputs', 'sources'), ('mpp_encoder_inputs', 'source')):
            for name in self.runtime[section]['inputs'][key]:
                path = self.project/'chromium'/name
                before = path.read_bytes()
                try:
                    path.write_bytes(before+b'\n// changed build dependency\n')
                    with self.subTest(section=section, name=name), self.assertRaisesRegex(ValueError, 'stale .* source:'):
                        inputs.verify_native_sources(self.runtime, project=self.project)
                finally:
                    path.write_bytes(before)

    def test_required_receipts_and_exact_source_inventories_cannot_be_omitted(self):
        for section, key in (('direct_mpp_inputs', 'sources'), ('mpp_encoder_inputs', 'source')):
            for fault in ('absent', 'null', 'empty', 'inputs', 'source-absent', 'source-null',
                    'source-empty', 'source-missing-entry', 'source-extra-entry', 'revision', 'license', 'kind'):
                manifest = copy.deepcopy(self.runtime)
                record = manifest[section]
                if fault == 'absent':del manifest[section]
                elif fault == 'null':manifest[section] = None
                elif fault == 'empty':manifest[section] = {}
                elif fault == 'inputs':record['inputs'] = None
                elif fault == 'source-absent':del record['inputs'][key]
                elif fault == 'source-null':record['inputs'][key] = None
                elif fault == 'source-empty':record['inputs'][key] = {}
                elif fault == 'source-missing-entry':record['inputs'][key].pop(next(iter(record['inputs'][key])))
                elif fault == 'source-extra-entry':record['inputs'][key]['../unbound.cc'] = '0'*64
                elif fault == 'revision':record['inputs']['mpp_revision'] = '0'*40
                elif fault == 'license':record['inputs']['project_license_sha256'] = '0'*64
                elif section == 'direct_mpp_inputs':record['kind'] = 'unrecognized'
                else:record['inputs']['kind'] = 'unrecognized'
                with self.subTest(section=section, fault=fault), self.assertRaises(ValueError):
                    inputs.verify_native_sources(manifest, project=self.project)

    def test_payloads_and_capability_flags_cannot_hide_missing_native_receipts(self):
        inputs.verify_native_sources(dict(mpp_backend='legacy', files=[]), project=self.project)
        for signal in (dict(mpp_backend='direct'), dict(launcher_inputs={'direct_mpp':'0'*64}),
                dict(runtime_features={'direct_mpp':True}), dict(files=[{'path':'lib/libpen_mpp.so.1'}]),
                dict(launcher_inputs={'mpp_encoder':'0'*64}), dict(runtime_features={'direct_mpp_encoder':True}),
                dict(files=[{'path':'mpp-encoder'}]), dict(files=[{'path':'lib/libpen_mpp_encoder.so.2'}])):
            with self.subTest(signal=signal), self.assertRaises(ValueError):
                inputs.verify_native_sources(signal, project=self.project)


if __name__ == '__main__':unittest.main()
