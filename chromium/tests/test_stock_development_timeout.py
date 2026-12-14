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
"""Run real package admission without compiling, staging, or executing binaries."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
import zipfile
from unittest.mock import patch

from local_keyboard_fixture import install_local_keyboard
from gpu_owner_inputs import DIAGNOSTIC_POLICY, STOCK_POLICY, SOURCE_MANIFEST, pins, source_pins

SCRIPT = Path(__file__).resolve().parents[1] / 'build_miniapp.py'


class ValidationBoundary(Exception):
    pass


class StockDevelopmentTimeoutTests(unittest.TestCase):
    def invoke(self, flags=(), **changes):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest = dict(engine='pen_browser', kind='private_experimental_runtime',
                release_accepted=False, session_policy='lifetime-v1',
                distribution_variant='gpu-private', gpu_kernel_policy=STOCK_POLICY,
                gpu_owner_protocol='native-v1', platform=dict(available='cooperative'))
            manifest.update(changes)
            install_local_keyboard(root, manifest)
            if manifest.get('wayland_frame_clock'):
                from frame_clock_policy import PATCH, PATCH_SHA
                source = dict(patches=[dict(file=PATCH, sha256=PATCH_SHA)])
                manifest.update(source=source, unstripped_content_sha256='a' * 64)
                manifest['engine_build']['inputs']['source_inputs'] = hashlib.sha256(
                    json.dumps(source, indent=2).encode()).hexdigest()
                manifest['engine_build']['outputs'] = dict(pen_browser='a' * 64)
            (root / 'runtime-manifest.json').write_text(json.dumps(manifest))
            (root / 'session-policy').write_text('lifetime-v1\n')
            (root / 'libexec').mkdir()
            for name in ('browser-supervisor', 'libexec/browser-spawn', 'jsapi.so'):
                (root / name).write_bytes(b'Preflight fixture; never executed')
            argv = [str(SCRIPT), '--without-log-upload', '--runtime', str(root), '--jsapi', str(root / 'jsapi.so'),
                '--package-root', str(root / 'must-not-stage'), *flags]
            # Only external binary validation is intercepted; every Python launch
            # policy and the keyboard source/payload binding run unchanged.
            with patch.object(sys, 'argv', argv), \
                    patch.object(subprocess, 'run', side_effect=ValidationBoundary) as validate, \
                    patch('tempfile.mkdtemp') as stage, contextlib.redirect_stderr(io.StringIO()):
                try:
                    runpy.run_path(str(SCRIPT), run_name='__main__')
                except ValidationBoundary as error:
                    trace = error.__traceback__
                    while trace and trace.tb_frame.f_code.co_filename != str(SCRIPT):
                        trace = trace.tb_next
                    self.assertIsNotNone(trace)
                    state = trace.tb_frame.f_globals
                    result = {key: state[key] for key in
                        ('args', 'timeout', 'manifest', 'validation_inputs', 'launch_source_inputs')}
                    validate.assert_called_once_with([sys.executable,
                        str(SCRIPT.parent / 'verify_runtime.py'), str(root), '--read-only',
                        *(['--diagnostic-gpu'] if '--diagnostic-gpu' in flags else [])], check=True)
                    return result
                except (AssertionError, ValueError, SystemExit):
                    validate.assert_not_called()
                    raise
                finally:
                    stage.assert_not_called()
                    self.assertFalse((root / 'must-not-stage').exists())
                self.fail('Package admission unexpectedly bypassed external validation')

    def test_ordinary_stock_defaults_to_no_cdp_no_capture_and_no_deadline(self):
        result = self.invoke()
        self.assertEqual(result['timeout'], 0)
        self.assertFalse(result['args'].diagnostics)
        self.assertFalse(result['args'].capture)
        self.assertFalse(result['args'].diagnostic_gpu)
        self.assertIs(result['args'].touch, True)
        self.assertEqual(result['args'].gpu_mode, 'auto')
        self.assertEqual(result['args'].gpu_startup_override, '')
        self.assertEqual(result['manifest']['kind'], 'private_experimental_runtime')
        self.assertIs(result['manifest']['release_accepted'], False)

    def test_ordinary_touch_cannot_be_accidentally_disabled(self):
        self.assertIs(self.invoke(['--touch'])['args'].touch, True)
        with self.assertRaises(SystemExit) as error:
            self.invoke(['--no-touch'])
        self.assertEqual(error.exception.code, 2)
        source = json.loads((SCRIPT.parents[1]/'src/app.json').read_text())
        self.assertIs(source['props']['browser_input_enabled'], True)

    def test_instrumented_touch_still_requires_opt_in(self):
        for flag in ('--capture', '--diagnostics'):
            self.assertIs(self.invoke([flag])['args'].touch, False)
            self.assertIs(self.invoke([flag, '--no-touch'])['args'].touch, False)
            self.assertIs(self.invoke([flag, '--touch'])['args'].touch, True)

    def test_preserving_installer_rejects_touchless_delivery_before_device_access(self):
        import installed_launcher_smoke as actor
        # Artifact authenticity has its own tests. Only that outer boundary is
        # mocked here; run the real installation preflight and forbid all ADB.
        for location in ('manifest', 'receipt'):
            for value in (None, False, 0, 'true'):
                with self.subTest(location=location, value=value), tempfile.TemporaryDirectory() as temporary:
                    root = Path(temporary)
                    archive = root/'fixture.amr'
                    receipt = {'touch_trial': True}
                    props = dict(browser_diagnostics=False, browser_diagnostic_timeout_seconds=0,
                                 browser_diagnostic_capture=False, browser_input_enabled=True)
                    target, key = (props, 'browser_input_enabled') if location == 'manifest' else (receipt, 'touch_trial')
                    if value is None:
                        target.pop(key)
                    else:
                        target[key] = value
                    with zipfile.ZipFile(archive, 'w') as z:
                        z.writestr('index.js', b"engine: this.pageOptions().engine === undefined ? 'chromium' : this.pageOptions().engine")
                        z.writestr('libs/libjsapi_browser_12345.so', b'fixture; never installed')
                        z.writestr('manifest.json', json.dumps({'props': props}))
                        z.writestr('assets/browser-runtime/runtime-manifest.json', json.dumps(
                            {'files': [{'path': 'pen_browser', 'sha256': '0'*64}]}))
                    (root/'package-receipt.json').write_text(json.dumps(receipt))
                    argv = ['trial', '--serial', 'MEA2300009007113', '--archive', str(archive),
                            '--output', str(root/'must-not-create')]
                    contract = {'source_inputs': {'src/pages/index/index.vue': 'fixture'}}
                    with patch.object(sys, 'argv', argv), \
                            patch.object(actor, 'verify_launch_archive', return_value=contract) as admit, \
                            patch.object(actor.subprocess, 'check_output') as adb:
                        with self.assertRaisesRegex(AssertionError, 'touch-disabled|Touch receipt'):
                            actor.main()
                        admit.assert_called_once_with(archive, receipt)
                        adb.assert_not_called()
                    self.assertFalse((root/'must-not-create').exists())

    def test_explicit_zero_is_ordinary_for_both_normal_gpu_policies(self):
        for policy in (STOCK_POLICY, 'existing-device-only'):
            for mode in ('auto', 'off'):
                with self.subTest(policy=policy, mode=mode):
                    result = self.invoke(['--diagnostic-timeout-seconds', '0', '--gpu-mode', mode],
                        gpu_kernel_policy=policy)
                    self.assertEqual(result['timeout'], 0)
                    self.assertFalse(result['args'].diagnostics or result['args'].capture)
                    self.assertEqual(result['args'].gpu_mode, mode)

    def test_instrumentation_retains_600_default_and_explicit_legal_range(self):
        for flag in ('--diagnostics', '--capture'):
            with self.subTest(flag=flag):
                self.assertEqual(self.invoke([flag])['timeout'], 600)
            for timeout in (0, 15, 600, 3600):
                with self.subTest(flag=flag, timeout=timeout):
                    self.assertEqual(self.invoke([flag, '--diagnostic-timeout-seconds', str(timeout)])['timeout'], timeout)

    def test_invalid_deadlines_and_uninstrumented_positive_values_are_rejected(self):
        for flags in ([], ['--diagnostics'], ['--capture']):
            values = (-1, 1, 14, 3601) if flags else (-1, 14, 15, 600, 3600, 3601)
            for timeout in values:
                with self.subTest(flags=flags, timeout=timeout), self.assertRaises(SystemExit) as error:
                    self.invoke([*flags, '--diagnostic-timeout-seconds', str(timeout)])
                self.assertEqual(error.exception.code, 2)

    def test_ordinary_launch_still_cannot_force_required_gpu_or_startup_override(self):
        for flags in (['--gpu-mode', 'required'], ['--gpu-startup-override', 'auto']):
            with self.subTest(flags=flags), self.assertRaises(AssertionError):
                self.invoke(flags)

    def test_fault_cohort_stays_explicit_instrumented_and_bounded(self):
        cohort = dict(gpu_kernel_policy=DIAGNOSTIC_POLICY, capture_policy='deny',
            diagnostic_gpu_owner=dict(path='share/licenses/pen-gpu-kernel/OWNER-BUILD.json',
                manifest_sha256='a' * 64, binary_sha256='b' * 64))
        flags = ['--diagnostic-gpu', '--diagnostics', '--capture', '--touch', '--test-url',
            'http://127.0.0.1:49153/rotation-seat.html?gpu=1']
        self.assertEqual(self.invoke(flags, **cohort)['timeout'], 600)
        for bad in ([], ['--diagnostic-gpu'], flags[1:],
                [*flags, '--diagnostic-timeout-seconds', '0'],
                [*flags, '--diagnostic-timeout-seconds', '601']):
            with self.subTest(flags=bad), self.assertRaises(AssertionError):
                self.invoke(bad, **cohort)
        with self.assertRaisesRegex(AssertionError, 'explicit --diagnostic-gpu'):
            self.invoke(diagnostic_gpu_owner=cohort['diagnostic_gpu_owner'])

    def test_browser_pm_keeps_its_own_deadline_on_normal_stock_policy(self):
        stock = dict(kind=STOCK_POLICY, modules=pins(),
            source_delivery=dict(source_pins(), path=SOURCE_MANIFEST),
            hardware_fault_paths_accepted=False, public_release_accepted=False)
        cohort = dict(stock_gpu_inputs=stock, browser_pm_diagnostic=dict(protocol='pm-child-v1'))
        self.assertEqual(self.invoke(['--diagnostics'], **cohort)['timeout'], 600)
        for flags in ([], ['--diagnostics', '--diagnostic-timeout-seconds', '0'],
                ['--diagnostics', '--diagnostic-timeout-seconds', '601']):
            with self.subTest(flags=flags), self.assertRaises(AssertionError):
                self.invoke(flags, **cohort)

    def test_rendering_experiments_cannot_inherit_ordinary_unbounded_admission(self):
        experiments = (
            (dict(tile_raster_trial='cpu-tiles-v1'), 'Tile raster', 3600),
            (dict(rga_output='rga-copy-v1'), 'RGA output', 600),
            (dict(gbm_allocation_trace='bounded-v1'), '', 3600),
            (dict(wayland_frame_clock='monotonic-v1'), 'Clock trial', 3600),
            (dict(repaint_window_trial_ms=7, platform=dict(available='cooperative',
                build=dict(repaint_window_trial_ms=7,
                    compile_command=['cc', '-DPEN_REPAINT_WINDOW_TRIAL=7']))), 'Repaint trial', 3600))
        for manifest, message, maximum in experiments:
            with self.subTest(manifest=manifest):
                self.assertEqual(self.invoke(['--diagnostics'], **manifest)['timeout'], 600)
                for flags in ([], ['--diagnostics', '--diagnostic-timeout-seconds', '0']):
                    with self.subTest(flags=flags), self.assertRaisesRegex((AssertionError, ValueError), message):
                        self.invoke(flags, **manifest)
                self.assertEqual(self.invoke(['--diagnostics', '--diagnostic-timeout-seconds', str(maximum)],
                    **manifest)['timeout'], maximum)
                with self.assertRaises((AssertionError, ValueError, SystemExit)):
                    self.invoke(['--diagnostics', '--diagnostic-timeout-seconds', str(maximum + 1)], **manifest)

    def test_session_manifest_and_source_binding_are_not_bypassed(self):
        for changes, message in ((dict(session_policy='old'), 'native session lifetime'),
                (dict(distribution_variant='public'), 'explicit distribution variant'),
                (dict(gpu_kernel_policy='unknown'), 'Reassemble GPU runtime')):
            with self.subTest(changes=changes), self.assertRaisesRegex(AssertionError, message):
                self.invoke(**changes)
        result = self.invoke()
        self.assertEqual(result['validation_inputs']['chromium/build_miniapp.py'],
            hashlib.sha256(SCRIPT.read_bytes()).hexdigest())
        from package_launch import current_source_inputs
        self.assertEqual(result['launch_source_inputs'], current_source_inputs())


if __name__ == '__main__':
    unittest.main()
