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
"""Exercise real system-AV admission and main preflight, without device IO."""
import builtins
import ast
import contextlib
from copy import deepcopy
import io
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from launch_archive_fixture import seal_launch_fixture
from package_inputs import source_names

import miniapp_rotation_trial as main
import native_stock_capture as admission
from native_stock_capture import capture_scope, validate_package


MEASURED = (('x7-landscape', 'MEB0400008900794'), ('y02', 'MEA2300009007113'))
URL = 'http://127.0.0.1:49153/rotation-seat.html?gpu=1'
REQUIRED = ('native_stock_gpu', 'gpu_actions', 'system_av_actions')
OTHER_FLAGS = (
    'session_actions', 'gpu_frame_integrity_actions', 'diagnostic_stock_gpu',
    'gpu_fault_actions', 'gpu_process_loss_actions', 'gpu_kernel_reset_actions',
    'native_stock_passive_power', 'home_confirm_actions', 'ime_actions',
    'y07_ime_actions', 'media_actions', 'driver_search_actions', 'hevc_mse_actions',
    'capture_frame_actions', 'media_native_only', 'media_home_actions',
    'webcodecs_controls', 'display_power_actions', 'display_off_start',
    'input_resync_actions', 'host_scene_actions', 'remote_send_actions',
    'y07_volume_actions', 'chrome_actions', 'overflow_motion_actions',
    'menu_performance_actions', 'menu_frame_trace', 'dialog_actions',
    'tab_departure_actions', 'performance_actions', 'performance_heavy',
    'performance_webgl', 'performance_trace', 'performance_chromium_trace',
    'performance_gpu_raster_trace', 'performance_shader_trace',
    'performance_shader_restart', 'performance_wayland_trace',
    'performance_task_trace', 'performance_main_frame_trace',
    'performance_paint_trace', 'performance_paint_recording_trace',
    'performance_paint_cache_trace', 'performance_paint_layer_trace',
    'performance_paint_fragment_trace', 'startup_observations',
    'shader_cache_actions', 'physical_scroll_trace', 'physical_scroll_untraced',
    'native_process_sampler', 'capture_encode_actions', 'capture_gpu_actions',
    'future_actions', 'future_trace', 'unknown_flag',
)
ISOLATED_INPUTS = (
    'stock_gpu_owner', 'retained_gpu_ownership', 'browser_pm_mode',
    'kernel_fault_tool', 'kernel_reset_tool', 'remote_media_host',
    'performance_stack_engine', 'performance_stack_libc',
    'y07_ime_language_reference', 'stats_iterator_kind', 'stats_path',
    'browser_pm_tool', 'fault_path', 'remote_path', 'future_tool',
)


def options(**changes):
    fields = dict(serial=MEASURED[1][1], device_profile='y02',
        fixture_directory=Path('/not-read/fixtures'), native_stock_gpu=True,
        gpu_actions=True, system_av_actions=True, performance_layout='both',
        performance_rounds=3, performance_duration=20, performance_sampling='full',
        native_stock_power_rounds=0, native_stock_home_rounds=0)
    fields.update({name: False for name in OTHER_FLAGS})
    fields.update({name: None for name in ISOLATED_INPUTS})
    return SimpleNamespace(**{**fields, **changes})


def package(**changes):
    return dict(dict(appid='8001237796221269', gpu_mode='auto',
        distribution_variant='gpu-private', touch_trial=True, diagnostics=True,
        diagnostic_capture=True, capture_policy='system-ask',
        diagnostic_timeout_seconds=600,
        gpu_startup_override='', test_url=URL), **changes)


class CaptureScopeTests(unittest.TestCase):
    def test_only_both_measured_profiles_and_matching_packages_are_admitted(self):
        for profile, serial in MEASURED:
            for fixture in (Path('/not-read/fixtures'), '/not-read/fixtures'):
                args = options(device_profile=profile, serial=serial, fixture_directory=fixture)
                before = deepcopy(vars(args))
                receipt = package()
                original = deepcopy(receipt)
                with self.subTest(profile=profile, fixture=fixture):
                    self.assertEqual(capture_scope(args), 'system-av')
                    self.assertIsNone(validate_package(receipt, args))
                    self.assertEqual(vars(args), before)
                    self.assertEqual(receipt, original)

    def test_minimal_namespace_and_inert_main_defaults(self):
        minimal = {name: getattr(options(), name) for name in
            ('serial', 'device_profile', 'fixture_directory', *REQUIRED)}
        self.assertEqual(capture_scope(SimpleNamespace(**minimal)), 'system-av')
        args = options(archive=Path('/not-read/package.amr'), output=Path('/not-created'),
            capture_tool=Path('/not-executed/capture'))
        validate_package(package(), args)
        for name, value in (('performance_layout', 'native'), ('performance_rounds', 15),
                ('performance_duration', 60), ('performance_sampling', 'edges')):
            with self.subTest(inert=name):
                self.assertEqual(capture_scope(options(**{name: value})), 'system-av')

    def test_measured_serial_profile_fixture_and_explicit_boolean_flags_required(self):
        changes = [dict(serial=None), dict(serial='unknown'), dict(device_profile=None),
            dict(device_profile='unknown'), dict(device_profile='x7-landscape'),
            dict(serial=MEASURED[0][1]),
            dict(serial='7G12000010905426', device_profile='y07')]
        changes += [dict(fixture_directory=value) for value in (None, '', ' \t\n', False, True, 1, [])]
        changes += [{name: value} for name, value in product(REQUIRED, (False, None, 0, 1, 'true'))]
        for change in changes:
            with self.subTest(change=change), self.assertRaises(AssertionError):
                capture_scope(options(**change))
        for name in ('serial', 'device_profile', 'fixture_directory', *REQUIRED):
            fields = vars(options()).copy()
            fields.pop(name)
            with self.subTest(missing=name), self.assertRaises(AssertionError):
                capture_scope(SimpleNamespace(**fields))

    def test_every_other_true_boolean_flag_is_rejected_for_both_skus(self):
        for (profile, serial), name in product(MEASURED, OTHER_FLAGS):
            args = options(device_profile=profile, serial=serial, **{name: True})
            with self.subTest(profile=profile, flag=name), self.assertRaises(AssertionError):
                capture_scope(args)
        self.assertEqual(capture_scope(options(future_flag=False)), 'system-av')

    def test_nonboolean_actions_traces_owners_tools_remote_and_stats_fail_closed(self):
        for name, value in product((*ISOLATED_INPUTS, *OTHER_FLAGS),
                (1, 'enabled', Path('/foreign'))):
            with self.subTest(name=name, value=value), self.assertRaises(AssertionError):
                capture_scope(options(**{name: value}))
        for name, value in (('browser_pm_mode', 'devices'), ('browser_pm_mode', 'deep'),
                ('stats_iterator_kind', 'partial'), ('stats_iterator_kind', 'exhausted'),
                ('unrecognized_path', Path('/foreign'))):
            with self.subTest(name=name, value=value), self.assertRaises(AssertionError):
                capture_scope(options(**{name: value}))

    def test_lifecycle_rounds_must_be_exact_integer_zero(self):
        for name, value in product(('native_stock_power_rounds', 'native_stock_home_rounds'),
                (None, False, True, -1, 1, 3, 0.0, '0')):
            with self.subTest(name=name, value=value), self.assertRaises(AssertionError):
                capture_scope(options(**{name: value}))


class CapturePackageTests(unittest.TestCase):
    def test_required_identity_policy_and_capability_fields_are_strict(self):
        wrong = {
            'appid': ('8001779591038449', 8001237796221269, ''),
            'gpu_mode': ('off', 'required', 'AUTO'),
            'distribution_variant': ('cpu-clean', 'gpu-public', ''),
            'capture_policy': ('deny', 'system-ask-v1', True),
            'touch_trial': (False, 0, 1, 'true'),
            'diagnostics': (False, 0, 1, 'true'),
            'diagnostic_capture': (False, 0, 1, 'true'),
            'diagnostic_timeout_seconds': (True, False, 0, 599, 601, 1800, 600.0, '600'),
            'test_url': ('', 1, b'http://127.0.0.1:49153/rotation-seat.html?gpu=1'),
        }
        for name, values in wrong.items():
            for value in (*values, None):
                with self.subTest(name=name, value=value), self.assertRaises(AssertionError):
                    validate_package(package(**{name: value}), options())
            incomplete = package()
            incomplete.pop(name)
            with self.subTest(missing=name), self.assertRaises(AssertionError):
                validate_package(incomplete, options())

    def test_no_startup_override_fault_owner_or_browser_pm_capability(self):
        for name, values in (
                ('gpu_startup_override', ('off', 'auto', 'required', None, False)),
                ('diagnostic_gpu', (True, None, 0, 1, 'false')),
                ('diagnostic_gpu_owner', (None, False, {}, {'path': 'OWNER-BUILD.json'})),
                ('browser_pm_diagnostic', (None, False, {}, {'mode': 'deep'}))):
            for value in values:
                with self.subTest(name=name, value=value), self.assertRaises(AssertionError):
                    validate_package(package(**{name: value}), options())
        receipt = package(diagnostic_gpu=False)
        receipt.pop('gpu_startup_override')
        validate_package(receipt, options())

    def test_fixture_url_is_byte_exact_without_normalization_or_query_aliases(self):
        bad = (
            URL.replace('http:', 'https:'), URL.replace('127.0.0.1', 'localhost'),
            URL.replace('127.0.0.1', '[::1]'), URL.replace('49153', '49154'),
            URL.replace('127.0.0.1', 'user@127.0.0.1'),
            URL.replace('/rotation-seat.html', '/capture-av.html'),
            URL.replace('/rotation-seat.html', '/./rotation-seat.html'),
            URL.replace('/rotation-seat.html', '/%72otation-seat.html'),
            URL.replace('gpu=1', 'gpu=0'), URL.replace('gpu=1', '%67pu=1'),
            URL.replace('gpu=1', 'gpu=%31'), URL.replace('gpu=1', 'gpu=01'),
            URL.replace('gpu=1', 'gpu'), URL.replace('?gpu=1', ''),
            URL + '&gpu=1', URL + '&gpu=0', URL + '&gpu=', URL + '&',
            URL + '&unknown=1', URL + '&unknown=', URL + '&system_av=1',
            URL + '&performance=1', URL + '#', URL + '#fragment',
            ' ' + URL, URL + ' ', '\n' + URL, URL + '\x00',
            URL.replace('127.', '127.\t'),
        )
        for url in bad:
            with self.subTest(url=url), self.assertRaises(AssertionError):
                validate_package(package(test_url=url), options())

    def test_package_validation_also_requires_valid_isolated_scope(self):
        for name, value in (('system_av_actions', False), ('native_stock_gpu', False),
                ('performance_actions', True), ('remote_media_host', Path('/peer')),
                ('native_stock_home_rounds', 1), ('browser_pm_mode', 'devices')):
            with self.subTest(name=name), self.assertRaises(AssertionError):
                validate_package(package(), options(**{name: value}))
        for receipt in (None, [], 'receipt'):
            with self.subTest(receipt=receipt), self.assertRaises(AssertionError):
                validate_package(receipt, options())

    def test_archive_modules_and_live_native_ownership_are_not_faked_by_this_api(self):
        receipt = package(gpu_kernel_policy='stock-owned-development-v1',
            stock_gpu_inputs={'unverified': True}, archive_sha256='not-checked-here')
        self.assertIsNone(validate_package(receipt, options()))


class MainPreflightTests(unittest.TestCase):
    class PackageReadBoundary(RuntimeError):
        pass

    class ArchiveReadBoundary(RuntimeError):
        pass

    class UnexpectedReadBoundary(RuntimeError):
        pass

    archive = Path('/not-read/system-av/package.amr')
    source_directory = Path(__file__).resolve().parent
    real_read_bytes = staticmethod(Path.read_bytes)

    def setUp(self):
        self.source_reads = []
        self.archive_reads = []
        self.allow_archive_bytes = False
        project = self.source_directory.parent.parent
        self.production_sources = {project/name for name in source_names(project)}

    @contextlib.contextmanager
    def fresh_helpers(self):
        with patch.dict(sys.modules):
            for name in ('native_stock_capture', 'native_stock_capture_checks'):
                sys.modules.pop(name, None)
            yield

    def read_source_or_archive(self, path):
        if path == self.archive:
            self.archive_reads.append(path)
            if self.allow_archive_bytes:return self.real_read_bytes(path)
            raise self.ArchiveReadBoundary('Actual AMR integrity read reached')
        absolute = path.absolute()
        if absolute == path.resolve() and (absolute in self.production_sources or
                absolute.is_relative_to(self.source_directory)):
            self.source_reads.append(path)
            return self.real_read_bytes(path)
        raise self.UnexpectedReadBoundary('Unexpected preflight byte read: ' + str(path))

    def test_read_boundary_allows_current_sources_but_rejects_unlisted_and_early_archive_reads(self):
        project = self.source_directory.parent.parent
        source = project/'chromium/embedder/overlay.json'
        expected = self.real_read_bytes(source)
        with patch.object(Path, 'read_bytes', autospec=True, side_effect=self.read_source_or_archive):
            self.assertEqual(source.read_bytes(), expected)
            for path in (project/'README.md', project/'chromium/embedder/unlisted-input.cc',
                    project/'tools/ADB_DEVICE_MATRIX.md', Path('/proc/self/status'),
                    self.archive.parent/'package-receipt.json',
                    self.source_directory/'../embedder/overlay.json'):
                with self.subTest(path=path), self.assertRaises(self.UnexpectedReadBoundary):
                    path.read_bytes()
            with self.assertRaisesRegex(self.ArchiveReadBoundary, 'Actual AMR integrity read reached'):
                self.archive.read_bytes()
        self.assertEqual(self.source_reads, [source])
        self.assertEqual(self.archive_reads, [self.archive])

    def argv(self, profile='y02', serial=MEASURED[1][1], extra=()):
        return ['trial', '--serial', serial, '--device-profile', profile,
            '--archive', str(self.archive), '--output', '/not-created/system-av',
            '--fixture-directory', str(self.source_directory/'fixtures'), '--native-stock-gpu',
            '--gpu-actions', '--system-av-actions', *extra]

    def test_real_scope_hook_and_invalid_cli_stop_before_receipt_or_device_io(self):
        for profile, serial in MEASURED:
            self.assertEqual(main.native_stock_scope(options(device_profile=profile,
                serial=serial)), 'system-av')
        cases = [self.argv(serial='unknown'), self.argv(serial=MEASURED[0][1]),
            self.argv(profile='x7-landscape'),
            self.argv(profile='y07', serial='7G12000010905426')]
        cases += [self.argv(extra=flags) for flags in (
            ('--media-actions',), ('--performance-actions',), ('--performance-trace',),
            ('--gpu-process-loss-actions',), ('--gpu-kernel-reset-actions',),
            ('--native-stock-home-rounds', '1'), ('--native-stock-power-rounds', '1'),
            ('--stock-gpu-owner', '/foreign-owner'), ('--retained-gpu-ownership', '/legacy'),
            ('--browser-pm-mode', 'deep'), ('--kernel-fault-tool', '/fault'),
            ('--remote-media-host', '/peer'), ('--stats-iterator-kind', 'partial'),
            ('--performance-stack-engine', '/engine'))]
        for missing in ('--native-stock-gpu', '--gpu-actions'):
            cases.append([arg for arg in self.argv() if arg != missing])
        for argv in cases:
            with self.subTest(argv=argv), self.fresh_helpers(), patch.object(sys, 'argv', argv), \
                    patch.object(Path, 'read_text', side_effect=self.PackageReadBoundary) as receipt, \
                    patch.object(Path, 'read_bytes', autospec=True, side_effect=self.read_source_or_archive), \
                    patch.object(subprocess, 'check_output', side_effect=AssertionError('No device IO')) as device:
                with self.assertRaises(AssertionError):
                    main.main()
                receipt.assert_not_called()
                self.assertFalse(self.archive_reads)
                device.assert_not_called()

    def test_unknown_cli_flag_is_not_silently_accepted(self):
        with self.fresh_helpers(), patch.object(sys, 'argv', self.argv(extra=('--system-av-unknown',))), \
                patch.object(Path, 'read_text', side_effect=self.PackageReadBoundary) as receipt, \
                patch.object(subprocess, 'check_output', side_effect=AssertionError('No device IO')) as device, \
                contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
            main.main()
        self.assertEqual(error.exception.code, 2)
        receipt.assert_not_called()
        device.assert_not_called()

    def test_actual_main_fixture_selection_keeps_av_files_after_native_defaults(self):
        tree = ast.parse(Path(main.__file__).read_text())
        function = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'main')
        block = next(node for node in ast.walk(function) if isinstance(node, ast.If) and node.body and
            isinstance(node.body[0], ast.ImportFrom) and node.body[0].module == 'device_privacy_fixture' and
            any(isinstance(item, ast.Assign) and any(isinstance(target, ast.Name) and target.id == 'files'
                for target in item.targets) for item in node.body))
        # Execute main's actual selection statements, stopping before fixture IO.
        selection = ast.Module(body=block.body[1:-2], type_ignores=[])
        for enabled in (False, True):
            namespace = dict(args=options(system_av_actions=enabled), native_owned=True, media_loopback=None)
            exec(compile(selection, main.__file__, 'exec'), namespace)
            expected = ('rotation-seat.html', 'rotation-webgl.js')
            if enabled:
                expected += ('capture-av.html', 'capture-encode.js')
            with self.subTest(system_av=enabled):
                self.assertEqual(namespace['files'], expected)

    def test_actual_package_gate_refuses_bad_urls_before_archive_or_device_io(self):
        for profile, serial in MEASURED:
            for url in (URL + '&gpu=1', URL + '#', URL + '&unknown=', '\n' + URL,
                    URL.replace('127.0.0.1', 'localhost'), URL.replace('gpu=1', 'gpu=0')):
                with self.subTest(profile=profile, url=url), self.fresh_helpers(), \
                        patch.object(sys, 'argv', self.argv(profile, serial)), \
                        patch.object(Path, 'read_text', autospec=True,
                            return_value=json.dumps(package(test_url=url))) as receipt, \
                        patch.object(Path, 'read_bytes', autospec=True, side_effect=self.read_source_or_archive), \
                        patch.object(subprocess, 'check_output', side_effect=AssertionError('No device IO')) as device:
                    with self.assertRaisesRegex(AssertionError, 'Exact owned rotation fixture URL required'):
                        main.main()
                    receipt.assert_called_once_with(self.archive.parent/'package-receipt.json')
                    self.assertFalse(self.archive_reads)
                    device.assert_not_called()

    def test_valid_actual_main_verifies_sealed_archive_before_first_device_read(self):
        self.allow_archive_bytes = True
        read_text = Path.read_text
        for profile, serial in MEASURED:
            self.source_reads.clear()
            self.archive_reads.clear()
            with self.subTest(profile=profile), tempfile.TemporaryDirectory() as directory:
                self.archive=Path(directory)/'package.amr'
                sealed=seal_launch_fixture(self.archive,package())
                argv=self.argv(profile,serial)
                argv[argv.index('--output')+1]=str(Path(directory)/'output')
                receipt_path=self.archive.parent/'package-receipt.json'
                def read_receipt(path, *args, **kwargs):
                    return json.dumps(sealed) if path==receipt_path else read_text(path, *args, **kwargs)
                with self.fresh_helpers(), patch.object(sys, 'argv', argv), \
                        patch.object(Path, 'read_text', autospec=True,side_effect=read_receipt) as receipt, \
                        patch.object(Path, 'read_bytes', autospec=True, side_effect=self.read_source_or_archive), \
                        patch.object(subprocess, 'check_output', side_effect=self.ArchiveReadBoundary('First device read intercepted')) as device:
                    with self.assertRaisesRegex(self.ArchiveReadBoundary, 'First device read intercepted'):
                        main.main()
                    self.assertEqual(sum(call.args == (receipt_path,) for call in receipt.call_args_list), 1)
                    self.assertEqual(self.archive_reads,[self.archive])
                    self.assertTrue({'miniapp_rotation_trial.py', 'native_stock_capture.py',
                        'native_stock_capture_checks.py', 'native_capture_av_checks.py',
                        'native_capture_audio_checks.py', 'native_capture_camera_checks.py',
                        'capture_trial_profile.py'} <= {path.name for path in self.source_reads})
                    self.assertIn(self.source_directory.parent/'embedder/overlay.json', self.source_reads)
                    device.assert_called_once()
                    self.assertEqual(device.call_args.args[0][:4],['adb','-s',serial,'shell'])

    def test_cached_leaf_helpers_are_rejected_before_scope_or_package_or_device(self):
        for name in ('native_stock_capture', 'native_stock_capture_checks'):
            cached = SimpleNamespace(capture_scope=Mock(), run_checks=Mock())
            with self.subTest(helper=name), self.fresh_helpers(), \
                    patch.object(sys, 'argv', self.argv()), \
                    patch.object(Path, 'read_text', side_effect=self.PackageReadBoundary) as receipt, \
                    patch.object(Path, 'read_bytes', autospec=True, side_effect=self.read_source_or_archive), \
                    patch.object(subprocess, 'check_output', side_effect=AssertionError('No device IO')) as device:
                sys.modules[name] = cached
                with self.assertRaisesRegex(AssertionError, '(?i)system.?av.*(source pinning|cached|import)'):
                    main.main()
                cached.capture_scope.assert_not_called()
                cached.run_checks.assert_not_called()
                receipt.assert_not_called()
                self.assertFalse(self.archive_reads)
                device.assert_not_called()

    def test_source_mutation_during_first_import_fails_before_package_archive_or_device(self):
        for filename in ('native_stock_capture.py', 'native_stock_capture_checks.py',
                'native_capture_av_checks.py'):
            changed = False
            imports = []
            observed = []
            real_import = builtins.__import__

            def importing(name, *args, **kwargs):
                nonlocal changed
                result = real_import(name, *args, **kwargs)
                if name == 'native_stock_capture':
                    changed = True
                    imports.append(name)
                return result

            def read_bytes(path):
                raw = self.read_source_or_archive(path)
                if path.name == filename:
                    observed.append(changed)
                    if changed:
                        return raw + b'\n# Read-only mutation during first helper import.\n'
                return raw

            with self.subTest(source=filename), self.fresh_helpers(), \
                    patch.object(sys, 'argv', self.argv()), \
                    patch.object(builtins, '__import__', side_effect=importing), \
                    patch.object(Path, 'read_text', side_effect=self.PackageReadBoundary) as receipt, \
                    patch.object(Path, 'read_bytes', autospec=True, side_effect=read_bytes), \
                    patch.object(subprocess, 'check_output', side_effect=AssertionError('No device IO')) as device:
                with self.assertRaisesRegex(AssertionError, '(?i)system.?av.*changed during import'):
                    main.main()
                self.assertTrue(imports, 'The real fresh admission helper was never imported')
                self.assertIn(False, observed, 'Source was not pinned before import')
                self.assertIn(True, observed, 'Source was not checked after import')
                receipt.assert_not_called()
                self.assertFalse(self.archive_reads)
                device.assert_not_called()

    def test_main_without_opt_in_does_not_call_capture_scope_or_package_gate(self):
        argv = [arg for arg in self.argv() if arg != '--system-av-actions']
        with patch.object(sys, 'argv', argv), \
                patch.object(Path, 'read_text', side_effect=self.PackageReadBoundary) as receipt, \
                patch.object(admission, 'capture_scope', side_effect=AssertionError('No implicit capture')) as scope, \
                patch.object(admission, 'validate_package', side_effect=AssertionError('No implicit capture')) as validate, \
                patch.object(subprocess, 'check_output', side_effect=AssertionError('No device IO')) as device:
            with self.assertRaises(self.PackageReadBoundary):
                main.main()
            receipt.assert_called_once()
            scope.assert_not_called()
            validate.assert_not_called()
            device.assert_not_called()


if __name__ == '__main__':
    unittest.main()
