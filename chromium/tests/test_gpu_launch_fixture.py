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
"""Host-only GPU archive/source pins exercise real current admission, without SDK/blob."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from launch_archive_fixture import archive_entries, seal_launch_fixture, snapshot_project, write_entries
import mali_inputs as mali
import package_inputs as inputs
import package_launch as launch


class GpuLaunchFixtureTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='pen-host-only-gpu-launch-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.project = snapshot_project(self.root / 'project')
        replacement = patch.object(launch, 'PROJECT', self.project)
        replacement.start()
        self.addCleanup(replacement.stop)
        self.archive = self.root / 'host-only.amr'
        self.receipt = seal_launch_fixture(self.archive, {},
            runtime=dict(distribution_variant='gpu-private'))

    def test_host_only_gpu_archive_binds_receipt_commands_depfiles_and_all_actual_bytes(self):
        launch.verify_launch_archive(self.archive, self.receipt)
        entries = archive_entries(self.archive)
        runtime = json.loads(entries[launch.RUNTIME_MANIFEST_PATH])
        record = mali.verify_current_helper_manifest(runtime, project=self.project)
        self.assertTrue(runtime['mali_redistribution']['source']['host_only_fixture'])
        self.assertEqual(entries['assets/browser-runtime/' + mali.HELPER_RECEIPT], mali._receipt_bytes(record))
        for name, digest in runtime['mali_redistribution']['files'].items():
            self.assertEqual(inputs.sha(entries['assets/browser-runtime/' + name]), digest)
        for name, row in record['commands'].items():
            self.assertEqual(set(row['compile_inputs']), mali._dependency_names(row['compile_depfile']))
            self.assertEqual(set(row['link_inputs']) | {row['compile'][-1]},
                             mali._dependency_names(row['link_depfile']))
            self.assertEqual(row['link'][-1], record['configuration']['build_root'] + '/' + name)
        # These are not real tools or helpers and cannot pass current stage admission.
        with patch.object(mali, 'PROJECT', self.project), self.assertRaises(FileNotFoundError):
            mali.verify_helper_build(self.root, runtime=True)

    def test_missing_or_changed_receipt_and_each_archived_helper_are_rejected(self):
        original = archive_entries(self.archive)
        for name in [mali.HELPER_RECEIPT, *(mali._output_path(name) for name in mali.HELPERS)]:
            for missing in (False, True):
                entries = copy.deepcopy(original)
                target = 'assets/browser-runtime/' + name
                if missing:
                    del entries[target]
                else:
                    entries[target] += b'changed archive bytes'
                write_entries(self.archive, entries)
                receipt = dict(self.receipt, archive_sha256=inputs.sha(self.archive.read_bytes()))
                with self.subTest(name=name, missing=missing), self.assertRaises(ValueError):
                    launch.verify_launch_archive(self.archive, receipt)

    def test_current_gate_refuses_legacy_gpu_manifest_and_changed_helper_sources(self):
        entries = archive_entries(self.archive)
        runtime = json.loads(entries[launch.RUNTIME_MANIFEST_PATH])
        legacy = copy.deepcopy(runtime)
        for key in ('gpu_stage_inputs', 'mali_redistribution'):
            legacy.pop(key)
        with self.assertRaisesRegex(ValueError, 'helper_build'):
            inputs.verify_engine(legacy, project=self.project)
        path = self.project / 'chromium/gpu/mali-api-wrapper.c'
        path.write_bytes(path.read_bytes() + b'\n/* changed after the fake build */\n')
        with self.assertRaisesRegex(ValueError, 'Stale GPU helper manifest source'):
            inputs.verify_engine(runtime, project=self.project)


class DefaultLaunchFixtureTests(unittest.TestCase):
    def test_unspecified_variant_is_explicit_cpu_without_gpu_pins_or_blob(self):
        with tempfile.TemporaryDirectory(prefix='pen-cpu-launch-default-') as directory:
            archive = Path(directory) / 'cpu.amr'
            with patch.object(mali, '_sources', side_effect=AssertionError('CPU touched GPU source')):
                receipt = seal_launch_fixture(archive, {})
                launch.verify_launch_archive(archive, receipt)
            entries = archive_entries(archive)
            runtime = json.loads(entries[launch.RUNTIME_MANIFEST_PATH])
            self.assertEqual(runtime['distribution_variant'], 'cpu-clean')
            self.assertNotIn('helper_build', runtime.get('mali_redistribution') or {})
            self.assertFalse(any(name.startswith('assets/browser-runtime/gpu/') for name in entries))


if __name__ == '__main__':
    unittest.main()
