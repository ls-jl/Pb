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
"""Admission ownership and terminal-state checks used by the real device actor."""
from pathlib import Path
import subprocess
import tempfile
import time
import unittest

from gpu_module_trial import (added_kernel_lines, cleanup_complete, job_launch_command,
                              proc_birth, resolve_probe_backend, unexpected_taint, validate_bootstrap_parameters)


class ModuleTrialTests(unittest.TestCase):
    def test_enabled_guard_requires_matched_platform_and_forbids_power_probe(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);output=root/'out'
            base=['python3','-B',str(Path(__file__).with_name('gpu_module_trial.py')),
                  '--serial','MEA2300009007113','--helper',str(root/'absent'),
                  '--stock-module',str(root/'absent'),'--kernel-exports',str(root/'absent'),
                  '--output',str(output),'--guard-existing']
            for extra in ([],['--platform',str(root/'x'),'--platform-abi',str(root/'y')],
                          ['--platform',str(root/'x'),'--platform-abi',str(root/'y'),
                           '--build-receipt',str(root/'z'),'--probe',str(root/'p')]):
                with self.subTest(args=extra):
                    done=subprocess.run(base+extra,text=True,capture_output=True,timeout=5)
                    self.assertEqual(done.returncode,2,done.stderr)
                    self.assertFalse(output.exists())

    def test_bootstrap_state_requires_all_clocks_and_valid_native_numbers(self):
        good=dict(probe_status='0',selector='2',opp_count='5',active_clocks='4',frequency_mhz='200',floor_uv='925000')
        self.assertEqual(validate_bootstrap_parameters(good)['active_clocks'],4)
        for key,value in (('probe_status','1'),('selector','2147483648'),('opp_count','0'),
                          ('active_clocks','3'),('frequency_mhz','0'),('floor_uv','-1'),('floor_uv','bad')):
            with self.subTest(key=key,value=value),self.assertRaises(ValueError):
                validate_bootstrap_parameters(dict(good,**{key:value}))

    def test_bootstrap_requires_independent_layout_and_build_evidence_before_io(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);output=root/'out'
            base=['python3','-B',str(Path(__file__).with_name('gpu_module_trial.py')),
                  '--serial','MEA2300009007113','--helper',str(root/'absent'),
                  '--stock-module',str(root/'absent'),'--kernel-exports',str(root/'absent'),'--output',str(output)]
            for extra in (['--bootstrap-probe',str(root/'x')],
                          ['--bootstrap-probe',str(root/'x'),'--owner-only'],
                          ['--layout-module',str(root/'x')]):
                with self.subTest(args=extra):
                    done=subprocess.run(base+extra,text=True,capture_output=True,timeout=5)
                    self.assertEqual(done.returncode,2,done.stderr)
                    self.assertFalse(output.exists())

    def test_owner_default_never_silently_selects_the_stock_provider_path(self):
        self.assertIsNone(resolve_probe_backend(False))
        self.assertEqual(resolve_probe_backend(True), 'owner')
        self.assertEqual(resolve_probe_backend(True, owner_only=True), 'owner')
        self.assertEqual(resolve_probe_backend(True, provider_experiment=True), 'provider')
        with self.assertRaises(ValueError): resolve_probe_backend(False, provider_experiment=True)
        with self.assertRaises(ValueError): resolve_probe_backend(True, True, True)

    def test_only_expected_taint_changes_are_accepted(self):
        self.assertEqual(unexpected_taint(0, 4096 | 8192), 0)
        self.assertEqual(unexpected_taint(4096, 4096), 0)
        for bit in (1, 2, 128, 512):
            self.assertEqual(unexpected_taint(4096, 4096 | bit), bit)

    def test_pid_birth_handles_spaces_and_parentheses_in_comm(self):
        stat = '52 (kernel job) worker) S ' + ' '.join(str(i) for i in range(4, 23))
        self.assertEqual(proc_birth(stat), '22')
        with self.assertRaises(ValueError): proc_birth('52 (lost) S 1')

    def test_kernel_ring_overlap_is_required(self):
        self.assertEqual(added_kernel_lines('a\nb\nc\n', 'b\nc\nd\n'), ['d'])
        self.assertEqual(added_kernel_lines('a\nb\n', 'a\nb\n'), [])
        with self.assertRaises(ValueError): added_kernel_lines('old\n', 'unrelated\n')

    def test_timed_out_submission_is_not_cleaned_even_if_module_not_visible(self):
        report = dict(cleanup_errors=[], jobs=[dict(state='timed_out')])
        self.assertFalse(cleanup_complete(report, {}))
        report['jobs'][0]['state'] = 'done'
        self.assertTrue(cleanup_complete(report, {}))

    def test_ownership_and_directory_cleanup_are_required(self):
        report = dict(cleanup_errors=[], jobs=[], directory_created=True)
        self.assertFalse(cleanup_complete(report, {}))
        report['temporary_directory_removed'] = True
        self.assertTrue(cleanup_complete(report, {}))
        self.assertFalse(cleanup_complete(report, {'pen_gpu_power': {}}))
        report['unresolved_modules'] = ['pen_gpu_probe']
        self.assertFalse(cleanup_complete(report, {}))
        report['unresolved_modules'] = []
        report['cleanup_errors'].append('Missing exit confirmation')
        self.assertFalse(cleanup_complete(report, {}))

    def test_detached_job_survives_launch_shell_and_publishes_actual_exit(self):
        with tempfile.TemporaryDirectory(prefix='pen job ') as temporary:
            stem = str(Path(temporary) / 'job0')
            launched = subprocess.run(['sh', '-c', job_launch_command('sleep 0.1; false', stem)],
                                      check=True, text=True, capture_output=True, timeout=5)
            self.assertTrue(launched.stdout.strip().isdigit())
            ready = Path(stem + '.ready').read_text().split('\n', 1)
            self.assertTrue(ready[0].isdigit())
            self.assertTrue(proc_birth(ready[1]).isdigit())
            done = Path(stem + '.done')
            deadline = time.monotonic() + 3
            while not done.exists() and time.monotonic() < deadline: time.sleep(.01)
            self.assertEqual(done.read_text(), '1\n')
            self.assertEqual(done.stat().st_mode & 0o777, 0o600)

    def test_owner_mode_requires_a_probe_before_creating_any_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            output = root / 'receipt'
            done = subprocess.run(['python3', '-B', str(Path(__file__).with_name('gpu_module_trial.py')),
                                   '--serial', 'MEA2300009007113', '--helper', str(root/'absent'),
                                   '--stock-module', str(root/'absent'), '--kernel-exports', str(root/'absent'),
                                   '--output', str(output), '--owner-only'],
                                  text=True, capture_output=True, timeout=5)
            self.assertEqual(done.returncode, 2)
            self.assertIn('--owner-only requires --probe', done.stderr)
            self.assertFalse(output.exists())

    def test_factory_requires_abi_and_forbids_provider_before_output_or_device_access(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);output=root/'out'
            base=['python3','-B',str(Path(__file__).with_name('gpu_module_trial.py')),
                  '--serial','MEB0400008900794','--helper',str(root/'absent'),
                  '--stock-module',str(root/'absent'),'--kernel-exports',str(root/'absent'),
                  '--output',str(output)]
            for extra in (['--platform',str(root/'absent')],
                          ['--platform-abi',str(root/'absent')],
                          ['--platform',str(root/'absent'),'--platform-abi',str(root/'absent'),'--provider-experiment']):
                with self.subTest(args=extra):
                    done=subprocess.run(base+extra,text=True,capture_output=True,timeout=5)
                    self.assertEqual(done.returncode,2)
                    self.assertFalse(output.exists())


if __name__ == '__main__':
    unittest.main()
