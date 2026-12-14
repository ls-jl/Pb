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
"""Build small real helpers; receipt admission never edits existing evidence."""
import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import mali_inputs
from gpu_helper_fixture import AVAILABLE, SDK, TOOLCHAIN, SYSROOT, create_helper_fixture


@unittest.skipUnless(AVAILABLE, 'GPU helper fixture needs Clang/LLD 18 and the standalone ARM64 SDK')
class GpuHelperInputsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix='pen-gpu-helper-test-')
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.root = Path(cls.temporary.name)
        cls.stage, cls.project, cls.build = create_helper_fixture(cls.root)

    def setUp(self):
        self.project_patch = patch.object(mali_inputs, 'PROJECT', self.project)
        self.project_patch.start()
        self.addCleanup(self.project_patch.stop)
        self.receipt = self.stage / mali_inputs.HELPER_RECEIPT
        self.original = self.receipt.read_bytes()

    def test_build_stage_and_runtime_bind_the_same_real_helper_outputs(self):
        record = mali_inputs.verify_helper_build(self.build)
        report = mali_inputs.collect_mali_inputs(self.stage)
        self.assertEqual(record, report['helper_build'])
        self.assertEqual(record['sources'], mali_inputs._sources())
        self.assertEqual(set(record['outputs']), {mali_inputs._output_path(name) for name in mali_inputs.HELPERS})
        self.assertEqual(report['source']['sha256'], record['vendor']['binary_sha256'])
        self.assertIn('libexec/pen-gpu-probe', report['files'])
        self.assertIn(mali_inputs.HELPER_RECEIPT, report['files'])
        self.assertFalse(report['kernel_modules_covered'])
        self.assertFalse(report['whole_runtime_release_accepted'])
        self.assertEqual(self.receipt.read_bytes(), self.original)
        # The receipt remains sufficient after relocating outputs, without any
        # original objects/depfiles: verification only reads original SDK inputs.
        moved = self.root / 'relocated-runtime'
        shutil.copytree(self.stage, moved)
        self.addCleanup(shutil.rmtree, moved)
        with patch.object(subprocess, 'run', wraps=subprocess.run) as run:
            self.assertEqual(mali_inputs.collect_mali_inputs(moved), report)
        self.assertFalse(any('-c' in call.args[0] or '-o' in call.args[0]
                             for call in run.call_args_list))

    def test_changed_project_source_and_unlisted_header_are_rejected_without_receipt_repair(self):
        for name in ('chromium/gpu/mali-api-wrapper.c', 'chromium/gpu/mali-gbm-compat.c',
                     'chromium/runtime/pen-gpu-probe.c', 'scripts/build_gpu_helpers.sh',
                     'scripts/build-env.sh', 'chromium/gpu/helper-fixture.h'):
            path = self.project / name
            original = path.read_bytes()
            try:
                path.write_bytes(original + b'\n/* changed */\n')
                with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'source|compiler inputs'):
                    mali_inputs.collect_mali_inputs(self.stage)
                self.assertEqual(self.receipt.read_bytes(), self.original)
            finally:
                path.write_bytes(original)

    def test_every_helper_output_is_checked_not_only_facade_sonames(self):
        for name in mali_inputs.HELPERS:
            path = self.stage / mali_inputs._output_path(name)
            original = path.read_bytes()
            try:
                path.write_bytes(original + b'changed ELF bytes')
                with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'output changed'):
                    mali_inputs.collect_mali_inputs(self.stage)
            finally:
                path.write_bytes(original)

    def test_missing_receipt_or_probe_cannot_be_upgraded_from_existing_binaries(self):
        for name in (mali_inputs.HELPER_RECEIPT, 'libexec/pen-gpu-probe'):
            path = self.stage / name
            original = path.read_bytes()
            try:
                path.unlink()
                with self.subTest(name=name), self.assertRaises(FileNotFoundError):
                    mali_inputs.collect_mali_inputs(self.stage)
                self.assertFalse(path.exists())
            finally:
                path.write_bytes(original)

    def test_forged_compiler_flags_input_inventory_and_output_claims_fail(self):
        original = json.loads(self.original)
        mutations = [
            lambda row: row['compiler'].update(sha256='0' * 64),
            lambda row: row['linker'].update(sha256='0' * 64),
            lambda row: row['compiler'].update(version='forged compiler'),
            lambda row: row['commands']['libEGL.so.1']['compile'].append('-DUNBOUND=1'),
            lambda row: row['commands']['libEGL.so.1']['link'].append('-s'),
            lambda row: row['commands']['libEGL.so.1']['compile_inputs'].pop(
                str(self.project / 'chromium/gpu/helper-fixture.h')),
            lambda row: row['commands']['libEGL.so.1']['link_inputs'].clear(),
            lambda row: row['outputs'].pop('libexec/pen-gpu-probe'),
            lambda row: row['outputs'].update({'gpu/mali/lib/libEGL.so.1': '0' * 64}),
            lambda row: row['sources'].pop('scripts/build-env.sh'),
            lambda row: row['vendor'].update(binary_sha256='0' * 64),
        ]
        try:
            for index, mutate in enumerate(mutations):
                record = copy.deepcopy(original)
                mutate(record)
                self.receipt.write_bytes(mali_inputs._receipt_bytes(record))
                before = self.receipt.read_bytes()
                with self.subTest(index=index), self.assertRaises(ValueError):
                    mali_inputs.collect_mali_inputs(self.stage)
                self.assertEqual(self.receipt.read_bytes(), before)
        finally:
            self.receipt.write_bytes(self.original)

    def test_old_build_is_preserved_and_failed_build_gets_no_receipt(self):
        with self.assertRaises(FileExistsError):
            mali_inputs.build_helpers(self.build, 'clang-18', 'ld.lld-18', TOOLCHAIN,
                                      SYSROOT, self.root / 'libmali.so.1')
        self.assertEqual((self.build / 'helper-build.json').read_bytes(), self.original)
        output = self.root / 'failed-build'
        with patch.object(mali_inputs.subprocess, 'run', side_effect=subprocess.CalledProcessError(1, ['compile'])):
            with self.assertRaises(subprocess.CalledProcessError):
                mali_inputs.build_helpers(output, 'clang-18', 'ld.lld-18', TOOLCHAIN,
                                          SYSROOT, self.root / 'libmali.so.1')
        self.assertFalse((output / 'helper-build.json').exists())

    def test_linked_receipt_or_helper_is_not_admitted(self):
        for name in (mali_inputs.HELPER_RECEIPT, 'libexec/pen-gpu-probe', 'gpu/mali/lib/libEGL.so.1'):
            path = self.stage / name
            saved = self.root / 'linked-payload-backup'
            path.rename(saved)
            try:
                path.symlink_to(saved)
                with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'Linked'):
                    mali_inputs.collect_mali_inputs(self.stage)
            finally:
                path.unlink()
                saved.rename(path)

    def test_historical_vendor_only_is_readable_but_never_current_admission(self):
        historical = self.root / 'historical-runtime'
        shutil.copytree(self.stage, historical)
        self.addCleanup(shutil.rmtree, historical)
        (historical / mali_inputs.HELPER_RECEIPT).unlink()
        claimed = mali_inputs.collect_vendor_mali_inputs(historical)
        before = {path.relative_to(historical): path.read_bytes()
                  for path in historical.rglob('*') if path.is_file()}
        with patch.object(mali_inputs, '_tool') as tool:
            mali_inputs.verify_mali_inputs(historical, claimed, True)
            tool.assert_not_called()
        with self.assertRaises(FileNotFoundError):
            mali_inputs.collect_mali_inputs(historical)
        with self.assertRaises(FileNotFoundError):
            mali_inputs.verify_mali_inputs(historical, claimed, True, current=True)
        with self.assertRaisesRegex(ValueError, 'cannot omit'):
            mali_inputs.verify_mali_inputs(self.stage, claimed, True)
        after = {path.relative_to(historical): path.read_bytes()
                 for path in historical.rglob('*') if path.is_file()}
        self.assertEqual(before, after)

    def manifest(self):
        report = mali_inputs.collect_mali_inputs(self.stage)
        return dict(distribution_variant='gpu-private', mali_driver_profile=mali_inputs.PROFILE,
            mali_redistribution=report, gpu_stage_inputs=report,
            launcher_inputs=dict(gpu_stage_inputs=report,mali_driver_profile=mali_inputs.PROFILE),
            files=[dict(path=name, sha256=digest, bytes=(self.stage / name).stat().st_size)
                   for name, digest in report['files'].items()])

    def test_current_manifest_validator_needs_no_runtime_files_or_tool_execution(self):
        manifest = self.manifest()
        moved = self.root / 'away-stage'
        self.stage.rename(moved)
        try:
            with patch.object(subprocess, 'run') as run:
                self.assertEqual(mali_inputs.verify_current_helper_manifest(manifest, project=self.project),
                                 manifest['mali_redistribution']['helper_build'])
                run.assert_not_called()
        finally:
            moved.rename(self.stage)

    def test_current_manifest_rejects_legacy_receipt_and_source_output_binding_changes(self):
        manifest = self.manifest()
        mutations = [
            lambda row: row['mali_redistribution'].pop('helper_build'),
            lambda row: row.pop('gpu_stage_inputs'),
            lambda row: row['launcher_inputs'].pop('gpu_stage_inputs'),
            lambda row: row['mali_redistribution']['helper_build']['sources'].update(
                {'chromium/gpu/mali-api-wrapper.c': '0' * 64}),
            lambda row: row['mali_redistribution']['helper_build']['compiler'].update(sha256='0' * 64),
            lambda row: row['mali_redistribution']['helper_build']['outputs'].update(
                {'libexec/pen-gpu-probe': '0' * 64}),
            lambda row: row['mali_redistribution']['files'].pop(mali_inputs.HELPER_RECEIPT),
            lambda row: row['files'].pop(),
            lambda row: row['files'].append(row['files'][0]),
            lambda row: row['files'][0].update(sha256='0' * 64),
            lambda row: row['mali_redistribution'].update(whole_runtime_release_accepted=True),
        ]
        for index, mutate in enumerate(mutations):
            changed = copy.deepcopy(manifest)
            mutate(changed)
            with self.subTest(index=index), self.assertRaises(ValueError):
                mali_inputs.verify_current_helper_manifest(changed, project=self.project)

    def script_environment(self, destination):
        cache = self.root / 'downloads/mali'
        pin = json.loads((self.project / 'licenses/mali/source.json').read_bytes())
        downloads = cache / pin['sha256']
        downloads.mkdir(parents=True, exist_ok=True)
        shutil.copy2(self.root / 'libmali.so.1', downloads / 'libmali.so.1')
        return {**os.environ, 'PROJECT_ROOT': str(self.project),
            'CHROMIUM_SDK_ROOT': str(SDK), 'CHROMIUM_WORK_ROOT': str(self.root),
            'CHROMIUM_DOWNLOADS_ROOT': str(cache.parent),
            'GPU_BUILD_SOURCE': str(self.build), 'GPU_RUNTIME_DESTINATION': str(destination)}

    def test_real_build_and_stage_scripts_preserve_bound_outputs_and_old_stages(self):
        destination = self.root / 'script-stage'
        environment = self.script_environment(destination)
        build = self.root / 'script-build'
        environment['GPU_BUILD_SOURCE'] = str(build)
        subprocess.run(['bash', str(self.project / 'scripts/build_gpu_helpers.sh')],
                       env=environment, check=True, capture_output=True, timeout=30)
        subprocess.run(['bash', str(self.project / 'scripts/stage_gpu_runtime.sh')],
                       env=environment, check=True, capture_output=True, timeout=30)
        self.addCleanup(shutil.rmtree, destination)
        report = mali_inputs.collect_mali_inputs(destination)
        self.assertEqual(report['helper_build'], mali_inputs.verify_helper_build(build))
        self.assertEqual((destination / mali_inputs.HELPER_RECEIPT).read_bytes(),
                         (build / 'helper-build.json').read_bytes())
        self.assertTrue((destination / 'libexec/pen-gpu-probe').stat().st_mode & 0o111)
        for script in ('build_gpu_helpers.sh', 'stage_gpu_runtime.sh'):
            result = subprocess.run(['bash', str(self.project / 'scripts' / script)],
                                    env=environment, capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertIn('Preserving existing', result.stderr)
        self.assertEqual(mali_inputs.collect_mali_inputs(destination), report)

    def test_stage_rejects_missing_build_receipt_before_creating_output(self):
        receipt = self.build / 'helper-build.json'
        original = receipt.read_bytes()
        destination = self.root / 'rejected-stage'
        environment = self.script_environment(destination)
        receipt.unlink()
        try:
            result = subprocess.run(['bash', str(self.project / 'scripts/stage_gpu_runtime.sh')],
                                    env=environment, capture_output=True, text=True, timeout=30)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('helper-build.json', result.stderr)
            self.assertFalse(destination.exists())
            self.assertFalse(Path(str(destination) + '.preparing').exists())
            self.assertFalse(receipt.exists())
        finally:
            receipt.write_bytes(original)


class CpuHelperInputsTests(unittest.TestCase):
    def test_current_cpu_manifest_does_not_read_gpu_source_or_tools(self):
        with patch.object(mali_inputs, '_sources') as sources, \
                patch.object(mali_inputs, '_digest') as digest, \
                patch.object(subprocess, 'run') as run:
            self.assertIsNone(mali_inputs.verify_current_helper_manifest(dict(distribution_variant='cpu-clean')))
            with self.assertRaisesRegex(ValueError, 'CPU manifest'):
                mali_inputs.verify_current_helper_manifest(dict(distribution_variant='cpu-clean',
                                                                 gpu_stage_inputs={}))
            sources.assert_not_called()
            digest.assert_not_called()
            run.assert_not_called()

    def test_compiler_environment_drops_host_injection_but_preserves_proxy(self):
        injected = dict(LD_PRELOAD='/untrusted/inject.so', LD_LIBRARY_PATH='/untrusted/lib',
                        CPATH='/untrusted/include', LIBRARY_PATH='/untrusted/link',
                        HTTPS_PROXY='http://fixture-proxy.invalid:3128')
        with patch.dict(os.environ, injected):
            environment = mali_inputs._environment()
        for name in ('LD_PRELOAD', 'LD_LIBRARY_PATH', 'CPATH', 'LIBRARY_PATH'):
            self.assertNotIn(name, environment)
        self.assertEqual(environment['HTTPS_PROXY'], injected['HTTPS_PROXY'])

    def test_cpu_never_reads_stage_receipt_or_runs_gpu_tools(self):
        with patch.object(mali_inputs, 'collect_mali_inputs') as collect, \
                patch.object(mali_inputs.Path, 'open') as opened, \
                patch.object(mali_inputs.subprocess, 'run') as run:
            mali_inputs.verify_mali_inputs('/missing-or-untrusted-gpu-stage', None, False)
            mali_inputs.verify_mali_inputs('/missing-or-untrusted-gpu-stage', None, False, current=True)
            with self.assertRaises(ValueError):
                mali_inputs.verify_mali_inputs('/missing-or-untrusted-gpu-stage', {}, False)
            collect.assert_not_called()
            opened.assert_not_called()
            run.assert_not_called()


if __name__ == '__main__':
    unittest.main()
