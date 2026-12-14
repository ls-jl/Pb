#!/usr/bin/env python3
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

platform = Path(__file__).resolve().parents[1] / 'platform'
sys.path.insert(0, str(platform))
from gates import assess


def kernel(user=True, suid=True, seccomp=True):
    return {'nonroot_user_pid_network': {'supported': user},
            'privileged_pid_network_primitives': {'supported': suid},
            'nonroot_seccomp': {'supported': seccomp},
            'kernel_feasible': seccomp and (user or suid),
            'production_sandbox_verified': False}


overlay = {'test_only': True, 'passed': True, 'physical_hole_verified': False}


class Gates(unittest.TestCase):
    def test_preflight_never_certifies_production(self):
        result = assess(kernel(), overlay, True, True)
        self.assertEqual(result['status'], 'preflight_passed')
        self.assertFalse(result['cutover_ready'])
        self.assertFalse(result['physical_hole_verified'])

    def test_setuid_cannot_substitute_for_seccomp(self):
        self.assertEqual(assess(kernel(False, True, False), overlay, True, True)['status'], 'blocked')
        self.assertEqual(assess(kernel(False, True, True), overlay, True, True)['status'], 'preflight_passed')

    def test_explicit_development_mode_defers_only_security(self):
        unsupported = kernel(False, False, False)
        self.assertEqual(assess(unsupported, overlay, True, True)['status'], 'blocked')
        result = assess(unsupported, overlay, True, True, 'development-disabled')
        self.assertEqual(result['status'], 'development_preflight_passed')
        self.assertTrue(result['security_deferred'])
        self.assertTrue(result['development_work_allowed'])
        self.assertFalse(result['kernel_feasible'])
        self.assertFalse(result['cutover_ready'])
        self.assertFalse(result['production_sandbox_verified'])
        for host_ok, drm_ok, overlay_ok in ((False, True, True), (True, False, True),
                                            (True, True, False)):
            result = assess(unsupported, dict(overlay, passed=overlay_ok), host_ok,
                            drm_ok, 'development-disabled')
            self.assertEqual(result['status'], 'blocked')
            self.assertFalse(result['development_work_allowed'])
        with self.assertRaises(ValueError):
            assess(unsupported, overlay, True, True, 'off')

    def test_mutated_host_or_display_blocks(self):
        self.assertEqual(assess(kernel(), overlay, False, True)['status'], 'blocked')
        self.assertEqual(assess(kernel(), overlay, True, False)['status'], 'blocked')

    def test_invalid_and_false_success_reports(self):
        for key, value in (('test_only', False), ('physical_hole_verified', True), ('passed', 'true')):
            bad = dict(overlay, **{key: value})
            with self.assertRaises(ValueError):
                assess(kernel(), bad, True, True)
        bad = kernel()
        bad['kernel_feasible'] = False
        with self.assertRaises(ValueError):
            assess(bad, overlay, True, True)
        bad = copy.deepcopy(kernel())
        bad['nonroot_seccomp']['supported'] = 1
        with self.assertRaises(ValueError):
            assess(bad, overlay, True, True)

    def test_actual_seccomp_probe_under_sanitizers(self):
        with tempfile.TemporaryDirectory() as temp:
            binary = str(Path(temp) / 'probe')
            subprocess.run(['cc', '-std=c11', '-Wall', '-Wextra', '-Werror', '-O1',
                '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
                str(platform / 'sandbox_probe.c'), '-o', binary], check=True, timeout=20)
            env = dict(os.environ, ASAN_OPTIONS='abort_on_error=1:handle_segv=0:detect_leaks=0',
                       UBSAN_OPTIONS='halt_on_error=1')
            result = subprocess.run([binary, '--seccomp-self-test'], check=True,
                                    text=True, capture_output=True, env=env, timeout=5)
            self.assertTrue(json.loads(result.stdout)['seccomp']['supported'])


if __name__ == '__main__':
    unittest.main()
