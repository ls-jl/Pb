# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Exercise the real driver actor's admission and removal decisions without IO."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from stock_mali_trial import DEVICE, Trial, can_remove, probe_payload, validate_candidate


class RemovalTrial(Trial):
    def __init__(self, output):
        super().__init__('MEB0400008900794', output, {})
        self.current = dict(note='note', inode='42', state='live', refs=0)
        self.loaded = {'bifrost_kbase': dict(self.current)}
        self.report.update(before=dict(boot='boot'), platform_inode='77')
        self.commands = []

    def identity(self, name):
        return self.current

    def sh(self, command):
        self.commands.append(command)
        return {'cat /proc/sys/kernel/random/boot_id': 'boot',
                'stat -L -c %i '+DEVICE: '77',
                'cat '+DEVICE+'/driver_override': 'pen-mali-'+self.token}[command]

    def operation(self, command, timeout=20):
        self.commands.append(command)
        self.current = None
        return 0


class StockMaliTrialTests(unittest.TestCase):
    def candidate(self):
        module = dict(sha256='mali', metadata=dict(name='bifrost_kbase', license='GPL',
            depends='pen_gpu_power', vermagic='stock'), module_bytes=640,
            name_offset=24, neutral_scaffold_sha256='scaffold', relocations=[])
        receipt = dict(kind='stock-target-reference-linked-mali', outcome='linked-stock-target-candidate',
            crc_or_vermagic_rewritten=False, module=dict(sha256='mali'),
            inputs_sha256={'/paired/pen_gpu_power.ko': 'power'})
        for key in ('inputs_unchanged', 'original_kernel_unchanged', 'vendor_source_unchanged',
                    'toolchain_unchanged', 'module_scaffold_matches',
                    'all_native_functions_and_direct_relocations_match'):
            receipt[key] = True
        return receipt, module, dict(sha256='power'), copy.deepcopy(module)

    def test_candidate_rejects_partial_link_changed_bytes_and_helper(self):
        values = self.candidate()
        validate_candidate(*values)
        for target, key, value in ((0, 'outcome', 'preparing'), (0, 'crc_or_vermagic_rewritten', True),
                (0, 'inputs_unchanged', False), (1, 'sha256', 'other'),
                (2, 'sha256', 'other'), (3, 'module_bytes', 648)):
            changed = copy.deepcopy(values)
            changed[target][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate_candidate(*changed)

    def test_y07_and_unknown_serial_never_create_an_actor(self):
        for serial in ('7G12000010905426', 'phone'):
            with self.assertRaises(ValueError):
                Trial(serial, Path('/not-created'), {})

    def test_cli_requires_explicit_driver_experiment_before_reading_files(self):
        command = ['python3', '-B', str(Path(__file__).with_name('stock_mali_trial.py')),
                   '--serial', 'MEB0400008900794']
        for name in ('mali', 'mali-receipt', 'helper', 'platform', 'helper-receipt',
                     'stock-module', 'kernel-exports', 'platform-abi', 'output'):
            command += ['--'+name, '/nonexistent']
        result = subprocess.run(command, capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 2)
        self.assertIn('--allow-reversible-driver-trial', result.stderr)

    def test_unload_uses_identity_boot_reference_and_terminal_operation(self):
        good = dict(note='note', inode='42', state='live', refs=0)
        self.assertTrue(can_remove(good, good, True, [dict(state='done')]))
        for key, value in (('note', 'other'), ('inode', '43'), ('state', 'coming'), ('refs', 1)):
            self.assertFalse(can_remove(good, dict(good, **{key: value}), True, []))
        self.assertFalse(can_remove(good, good, False, []))
        self.assertFalse(can_remove(good, None, True, []))
        for state in ('submitting', 'running', 'observation_timeout'):
            self.assertFalse(can_remove(good, good, True, [dict(state=state)]))

    def test_real_remove_refuses_pending_job_without_invoking_rmmod(self):
        with tempfile.TemporaryDirectory() as directory:
            trial = RemovalTrial(Path(directory))
            trial.report['jobs'] = [dict(state='observation_timeout')]
            with self.assertRaises(RuntimeError):
                trial.remove('bifrost_kbase')
            self.assertFalse(any(command.startswith('rmmod ') for command in trial.commands))
            self.assertIn('bifrost_kbase', trial.loaded)

    def test_real_remove_requires_nonce_and_retains_changed_ownership(self):
        with tempfile.TemporaryDirectory() as directory:
            trial = RemovalTrial(Path(directory))
            original = trial.sh
            trial.sh = lambda command: 'foreign' if command.endswith('/driver_override') else original(command)
            with self.assertRaises(RuntimeError):
                trial.remove('bifrost_kbase')
            self.assertIn('bifrost_kbase', trial.loaded)
            self.assertFalse(any(command.startswith('rmmod ') for command in trial.commands))

    def test_real_remove_only_normal_owned_module_then_rechecks_absence(self):
        with tempfile.TemporaryDirectory() as directory:
            trial = RemovalTrial(Path(directory))
            trial.remove('bifrost_kbase')
            self.assertEqual(trial.loaded, {})
            self.assertEqual(trial.commands[-1], 'rmmod bifrost_kbase')

    def test_live_browser_child_blocks_actual_cleanup_before_any_rmmod(self):
        with tempfile.TemporaryDirectory() as directory:
            trial = RemovalTrial(Path(directory))
            trial.browser_process = SimpleNamespace(poll=lambda: None)
            trial.cleanup()
            self.assertFalse(trial.report['cleanup_complete'])
            self.assertIn('bifrost_kbase', trial.loaded)
            self.assertFalse(any(command.startswith('rmmod ') for command in trial.commands))

    def test_browser_cli_refuses_partial_or_mixed_probe_configuration(self):
        command = ['python3', '-B', str(Path(__file__).with_name('stock_mali_trial.py')),
                   '--serial', 'MEB0400008900794', '--allow-reversible-driver-trial']
        for name in ('mali', 'mali-receipt', 'helper', 'platform', 'helper-receipt',
                     'stock-module', 'kernel-exports', 'platform-abi', 'output'):
            command += ['--'+name, '/nonexistent']
        for extra in (['--browser-archive', '/nonexistent'],
                ['--browser-archive', '/a', '--browser-fixtures', '/b', '--browser-capture-tool', '/c', '--runtime', '/d']):
            result = subprocess.run(command+extra, capture_output=True, text=True, timeout=5)
            self.assertEqual(result.returncode, 2)
            self.assertIn('Browser mode needs', result.stderr)

    def payload(self, root):
        names = ('gpu/mali/lib/libmali.so.1', 'libexec/pen-gpu-probe', 'lib/libdrm.so.2', 'lib/libgcc_s.so.1')
        rows = []
        for name in names:
            path = root/name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(name.encode())
            rows.append(dict(path=name, sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
        pinned = rows[0]['sha256']
        manifest = dict(files=rows, mali_redistribution=dict(grant='conditional-redistribution',
            source=dict(sha256=pinned), files={names[0]: pinned}))
        return pinned, manifest

    def test_probe_only_transfers_verified_small_closure_and_license_records(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pinned, manifest = self.payload(root)
            (root/'runtime-manifest.json').write_text(json.dumps(manifest))
            with patch('stock_mali_trial.MALI_USERSPACE_SHA', pinned):
                payload = probe_payload(root)
                self.assertEqual(set(payload), {row['path'] for row in manifest['files']})
                self.assertNotIn('pen_browser', payload)
                (root/'libexec/pen-gpu-probe').write_bytes(b'changed')
                with self.assertRaises(ValueError):
                    probe_payload(root)

    def test_probe_rejects_wrong_driver_ambiguous_rows_and_escaping_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pinned, manifest = self.payload(root)
            invalid = []
            wrong = copy.deepcopy(manifest)
            wrong['mali_redistribution']['source']['sha256'] = 'other'
            invalid.append(wrong)
            duplicate = copy.deepcopy(manifest)
            duplicate['files'].append(dict(duplicate['files'][0]))
            invalid.append(duplicate)
            escape = copy.deepcopy(manifest)
            escape['mali_redistribution']['files']['../foreign'] = 'any'
            invalid.append(escape)
            for candidate in invalid:
                (root/'runtime-manifest.json').write_text(json.dumps(candidate))
                with patch('stock_mali_trial.MALI_USERSPACE_SHA', pinned), self.assertRaises(ValueError):
                    probe_payload(root)


if __name__ == '__main__':
    unittest.main()
