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
"""Execute retained-PM browser assertions with explicit device/CDP boundaries."""
from pathlib import Path
import ast
import json
import tempfile
import unittest
from unittest.mock import patch

import native_browser_pm_checks as pm
import miniapp_rotation_trial as trial
from native_profile_geometry import ProfileGeometry
from test_native_gpu_kernel_reset import KernelDevice
from test_native_stock_gpu_loss import SESSION


class BrowserPmChecks(unittest.TestCase):
    def execute(self, device, evidence, mode='devices'):
        def client(target):
            original = device.client(target)
            call = original.call
            def routed(method, params):
                if method == 'Page.navigate':
                    self.assertEqual(params, {'url': device.url})
                    return {}
                return call(method, params)
            original.call = routed
            return original
        def transaction(owner):
            self.assertEqual(owner, device.journal)
            device.resets += 1
            if device.failure == 'owner':
                device.journal['birth'] = '91'
            return dict(verified=device.failure != 'transaction', actual_joined=True)
        with patch.object(pm, 'get_json', side_effect=device.get_json), \
             patch.object(pm, 'Client', side_effect=client), \
             patch.object(pm.time, 'monotonic', side_effect=device.clock), \
             patch.object(pm.time, 'sleep'):
            pm.run_checks('endpoint', device.shell, device.inject, '/work', device.owner,
                SESSION, evidence, device.capture, device.scope, device.guard, device.geometry,
                device.output, transaction, mode, lambda before:dict(verified=True, browser_mutated=False))

    def test_actual_continuity_checks_both_geometries_and_pm_modes(self):
        for geometry in (ProfileGeometry(), ProfileGeometry(936, 280, 270, (0, 280, 0, 936))):
            for mode in ('devices', 'deep'):
                with self.subTest(width=geometry.width, mode=mode), tempfile.TemporaryDirectory() as directory:
                    device = KernelDevice(Path(directory), geometry)
                    evidence = {}
                    self.execute(device, evidence, mode)
                    value = evidence['native_browser_pm']
                    self.assertTrue(value['verified'])
                    self.assertEqual(value['requests'], 1)
                    self.assertEqual(value['after']['page']['clicks'], 2)
                    self.assertEqual(value['after']['page']['builds'], 1)
                    self.assertEqual(value['mode'], mode)

    def test_refuses_reload_replaced_context_processes_and_stale_pixels(self):
        for failure in ('reload', 'context', 'software', 'draw-error', 'no-progress', 'untrusted',
                        'browser', 'gpu', 'weston', 'owner', 'fallback', 'transaction',
                        'paint-rejected', 'no-witness', 'missing-pixels', 'old-pixels'):
            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as directory:
                device = KernelDevice(Path(directory), ProfileGeometry(), failure)
                evidence = {}
                with self.assertRaises((AssertionError, FileNotFoundError)):
                    self.execute(device, evidence)
                self.assertFalse(evidence['native_browser_pm']['verified'])
                self.assertEqual(device.resets, 1)

    def test_trial_scope_refuses_foreign_device_and_competing_workloads(self):
        from types import SimpleNamespace
        base = dict(native_stock_gpu=True, gpu_actions=True, serial='MEA2300009007113',
            device_profile='y02', fixture_directory=Path('/fixture'), stock_gpu_owner=None,
            retained_gpu_ownership=None, remote_media_host=None, media_actions=False,
            hevc_mse_actions=False, native_stock_power_rounds=0, native_stock_home_rounds=0,
            browser_pm_mode='devices', gpu_process_loss_actions=False, gpu_kernel_reset_actions=False)
        self.assertEqual(trial.native_stock_scope(SimpleNamespace(**base)), 'browser-pm')
        for change in (dict(serial='7G12000010905426'), dict(gpu_process_loss_actions=True),
                       dict(gpu_kernel_reset_actions=True), dict(media_actions=True),
                       dict(native_stock_home_rounds=1), dict(browser_pm_mode='invalid')):
            with self.subTest(change=change), self.assertRaises(AssertionError):
                trial.native_stock_scope(SimpleNamespace(**dict(base, **change)))

    def test_real_runner_preserves_pending_actor_without_cleanup_or_capture(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        tree = ast.parse(Path(trial.__file__).read_text())
        main = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'main')
        cleanup = next(node.finalbody for node in main.body if isinstance(node, ast.Try) and node.finalbody)
        code = compile(ast.fix_missing_locations(ast.Module(body=[ast.Try(body=[ast.Pass()], handlers=[],
            orelse=[], finalbody=cleanup)], type_ignores=[])), trial.__file__, 'exec')
        with tempfile.TemporaryDirectory() as directory:
            evidence = dict(outcome='failed', browser_pm_operation=dict(pending=True))
            shell, stop, close, adb = Mock(), Mock(), Mock(), Mock(return_value='')
            namespace = dict(off_start=None, remote_sender=None, fixture_server=None,
                device_fixture=SimpleNamespace(close=close),
                args=SimpleNamespace(browser_pm_mode='deep', serial='MEB0400008900794', output=Path(directory)),
                evidence=evidence, forwarded=True, adb=adb, shell=shell, owned_stop=stop, json=json)
            with self.assertRaisesRegex(RuntimeError, 'unproven'):
                exec(code, namespace)
            shell.assert_not_called(); stop.assert_not_called(); close.assert_not_called()
            self.assertEqual(adb.call_args_list, [unittest.mock.call('forward', '--list')]*2)
            self.assertTrue(json.loads((Path(directory)/'receipt.json').read_text())['cleanup_deferred'])
        handler = next(node.handlers[0] for node in main.body if isinstance(node, ast.Try) and node.finalbody)
        # Execute the actual failure handler with a pending actor: no DRM access.
        handler_code = compile(ast.fix_missing_locations(ast.Module(body=handler.body[:-1], type_ignores=[])),
                               trial.__file__, 'exec')
        capture = Mock()
        exec(handler_code, dict(error=RuntimeError('transport loss'), evidence=evidence, installed=True,
            args=SimpleNamespace(browser_pm_mode='deep'), record_failure_capture=capture))
        capture.assert_not_called()


if __name__ == '__main__':
    unittest.main()
