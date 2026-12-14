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
"""Exercise actual bounded admission functions without archives or device IO."""
from copy import deepcopy
from itertools import product
from pathlib import Path
from types import SimpleNamespace
import unittest
import miniapp_rotation_trial as main
from unittest.mock import patch
from urllib.parse import urlencode

from native_stock_performance import performance_scope, validate_package


MEASURED = (('x7-landscape', 'MEB0400008900794'), ('y02', 'MEA2300009007113'))
FIXTURE = 'http://127.0.0.1:49153/rotation-seat.html'


def options(**changes):
    fields = dict(serial='MEA2300009007113', device_profile='y02',
        fixture_directory=Path('/nonexistent-owned-fixture'), gpu_actions=True,
        native_stock_gpu=True, performance_actions=True, performance_layout='both',
        performance_rounds=3, performance_duration=20, performance_sampling='full',
        performance_heavy=False, performance_webgl=False, physical_scroll_untraced=False)
    return SimpleNamespace(**{**fields, **changes})


def package(args=None, **changes):
    args = args or options()
    query = [('performance', '1'), ('duration', str(args.performance_duration * 1000)), ('gpu', '1')]
    for flag, key in (('performance_heavy', 'heavy'), ('performance_webgl', 'webgl'),
            ('physical_scroll_untraced', 'physical')):
        if getattr(args, flag, False):
            query.append((key, '1'))
    fields = dict(appid='8001237796221269', gpu_mode='auto', distribution_variant='gpu-private',
        touch_trial=True, diagnostic_capture=True, diagnostics=True,
        gpu_startup_override='', diagnostic_timeout_seconds=1800 if args.performance_rounds == 15 else 600,
        test_url=FIXTURE + '?' + urlencode(query))
    return {**fields, **changes}


def admitted_grid():
    for (profile, serial), workload, layout, rounds, duration in product(
            MEASURED, ('simple', 'heavy', 'webgl'), ('native', 'rotate90', 'both'), (1, 3), (20, 60)):
        yield 'performance', options(device_profile=profile, serial=serial, performance_layout=layout,
            performance_rounds=rounds, performance_duration=duration,
            performance_heavy=workload == 'heavy', performance_webgl=workload == 'webgl')
    for (profile, serial), workload, layout in product(MEASURED, ('heavy', 'webgl'), ('native', 'rotate90')):
        yield 'soak', options(device_profile=profile, serial=serial, performance_layout=layout,
            performance_rounds=15, performance_duration=60,
            performance_heavy=workload == 'heavy', performance_webgl=workload == 'webgl')
    for profile, serial in MEASURED:
        yield 'physical-scroll', options(device_profile=profile, serial=serial, performance_layout='native',
            performance_rounds=1, performance_duration=10, performance_heavy=True,
            physical_scroll_untraced=True)


class ScopeTests(unittest.TestCase):
    def test_all_allowed_grids_and_matching_packages(self):
        counts = {'performance': 0, 'soak': 0, 'physical-scroll': 0}
        for scope, args in admitted_grid():
            with self.subTest(scope=scope, args=vars(args)):
                self.assertEqual(performance_scope(args), scope)
                self.assertEqual(main.native_stock_scope(args), scope)
                self.assertIsNone(validate_package(package(args), args))
                counts[scope] += 1
        self.assertEqual(counts, {'performance': 72, 'soak': 8, 'physical-scroll': 2})

    def test_measured_serial_profile_gpu_and_fixture_are_mandatory(self):
        for change in ({'serial': 'unknown'}, {'serial': None}, {'device_profile': 'unknown'},
                {'serial': '7G12000010905426', 'device_profile': 'y07'},
                {'serial': 'MEB0400008900794'}, {'device_profile': 'x7-landscape'},
                {'serial': None, 'device_profile': 'unknown'},
                {'gpu_actions': False}, {'gpu_actions': 1}, {'native_stock_gpu': False},
                {'performance_actions': False}, {'fixture_directory': None}, {'fixture_directory': ''}):
            with self.subTest(change=change), self.assertRaises(AssertionError):
                performance_scope(options(**change))

    def test_legacy_namespace_defaults_and_missing_required_fields(self):
        old = SimpleNamespace(serial='MEA2300009007113', device_profile='y02',
            fixture_directory=Path('/not-read'), gpu_actions=True,
            native_stock_gpu=True, performance_actions=True)
        self.assertEqual(performance_scope(old), 'performance')
        validate_package(package(), old)
        for name in ('serial', 'device_profile', 'fixture_directory', 'gpu_actions',
                'native_stock_gpu', 'performance_actions'):
            fields = dict(vars(old))
            fields.pop(name)
            with self.subTest(missing=name), self.assertRaises(AssertionError):
                performance_scope(SimpleNamespace(**fields))

    def test_all_other_true_boolean_flags_are_rejected_in_every_scope(self):
        flags = ('session_actions', 'diagnostic_stock_gpu', 'gpu_fault_actions',
            'gpu_process_loss_actions', 'gpu_kernel_reset_actions', 'native_stock_passive_power',
            'home_confirm_actions', 'ime_actions', 'y07_ime_actions', 'media_actions',
            'driver_search_actions', 'hevc_mse_actions', 'capture_frame_actions', 'media_native_only',
            'media_home_actions', 'webcodecs_controls', 'display_power_actions', 'display_off_start',
            'input_resync_actions', 'host_scene_actions', 'remote_send_actions', 'y07_volume_actions',
            'chrome_actions', 'overflow_motion_actions', 'menu_performance_actions', 'menu_frame_trace',
            'dialog_actions', 'tab_departure_actions', 'performance_trace', 'performance_chromium_trace',
            'performance_gpu_raster_trace', 'performance_shader_trace', 'performance_shader_restart',
            'performance_wayland_trace', 'performance_task_trace', 'performance_main_frame_trace',
            'performance_paint_trace', 'performance_paint_recording_trace', 'performance_paint_cache_trace',
            'performance_paint_layer_trace', 'performance_paint_fragment_trace', 'startup_observations',
            'shader_cache_actions', 'physical_scroll_trace', 'native_process_sampler', 'future_experiment')
        representatives = (options(), options(performance_rounds=15, performance_duration=60,
            performance_heavy=True, performance_layout='rotate90'),
            options(physical_scroll_untraced=True, performance_heavy=True,
                performance_layout='native', performance_rounds=1, performance_duration=10))
        for args, flag in product(representatives, flags):
            with self.subTest(flag=flag, args=vars(args)), self.assertRaises(AssertionError):
                performance_scope(SimpleNamespace(**{**vars(args), flag: True}))
        self.assertEqual(performance_scope(options(future_experiment=False)), 'performance')

    def test_non_boolean_experiment_inputs_cannot_bypass_isolation(self):
        for name, value in (('stock_gpu_owner', Path('/parent')), ('retained_gpu_ownership', Path('/legacy')),
                ('remote_media_host', Path('/sender')), ('kernel_fault_tool', Path('/fault')),
                ('kernel_reset_tool', Path('/reset')), ('browser_pm_mode', 'devices'),
                ('browser_pm_mode', 'deep'), ('browser_pm_mode', 'unknown'),
                ('performance_stack_engine', Path('/engine')), ('performance_stack_libc', Path('/libc')),
                ('y07_ime_language_reference', Path('/reference')), ('stats_iterator_kind', 'partial'),
                ('native_stock_power_rounds', 1), ('native_stock_home_rounds', 1),
                ('native_stock_power_rounds', -1), ('native_stock_home_rounds', '0')):
            with self.subTest(name=name, value=value), self.assertRaises(AssertionError):
                performance_scope(options(**{name: value}))

    def test_invalid_steady_parameters_and_mixed_workloads(self):
        for change in ({'performance_heavy': True, 'performance_webgl': True},
                {'performance_sampling': 'edges'}, {'performance_sampling': 'paired'},
                {'performance_sampling': 'unknown'}, {'performance_layout': 'rotate180'},
                {'performance_layout': 'rotate270'}, {'performance_layout': 'unknown'},
                {'performance_rounds': 0}, {'performance_rounds': 2}, {'performance_rounds': 6},
                {'performance_rounds': True}, {'performance_rounds': 3.0}, {'performance_rounds': '3'},
                {'performance_duration': 10}, {'performance_duration': 0}, {'performance_duration': 21},
                {'performance_duration': 600}, {'performance_duration': 20.0}, {'performance_duration': '20'},
                {'performance_heavy': 1}, {'performance_webgl': '1'}, {'physical_scroll_untraced': 1}):
            with self.subTest(change=change), self.assertRaises(AssertionError):
                performance_scope(options(**change))

    def test_soak_is_exactly_fifteen_single_layout_heavy_or_webgl_windows(self):
        base = dict(performance_rounds=15, performance_duration=60,
            performance_heavy=True, performance_layout='native')
        for change in ({'performance_duration': 20}, {'performance_duration': 10},
                {'performance_duration': 61}, {'performance_layout': 'both'},
                {'performance_layout': 'rotate180'}, {'performance_heavy': False},
                {'performance_webgl': True}, {'physical_scroll_untraced': True},
                {'performance_sampling': 'edges'}, {'performance_trace': True}):
            with self.subTest(change=change), self.assertRaises(AssertionError):
                performance_scope(options(**{**base, **change}))

    def test_physical_scroll_is_only_ten_seconds_heavy_native_one_round_full(self):
        base = dict(physical_scroll_untraced=True, performance_heavy=True,
            performance_layout='native', performance_rounds=1, performance_duration=10)
        for change in ({'performance_duration': 20}, {'performance_duration': 60},
                {'performance_rounds': 3}, {'performance_rounds': 15}, {'performance_layout': 'rotate90'},
                {'performance_layout': 'both'}, {'performance_heavy': False}, {'performance_webgl': True},
                {'performance_sampling': 'edges'}, {'physical_scroll_trace': True},
                {'native_process_sampler': True}, {'performance_stack_engine': Path('/engine')}):
            with self.subTest(change=change), self.assertRaises(AssertionError):
                performance_scope(options(**{**base, **change}))


class PackageTests(unittest.TestCase):
    def test_identity_modes_required_true_flags_and_no_override(self):
        changes = [dict(appid='8001779591038449'), dict(appid=8001237796221269),
            dict(gpu_mode='off'), dict(gpu_mode='required'), dict(gpu_mode='unknown'),
            dict(distribution_variant='cpu-clean'), dict(gpu_startup_override='off'),
            dict(gpu_startup_override='required'), dict(gpu_startup_override=None)]
        for key in ('touch_trial', 'diagnostics', 'diagnostic_capture'):
            changes.extend({key: value} for value in (False, None, 1, 'true'))
            incomplete = package()
            del incomplete[key]
            with self.subTest(missing=key), self.assertRaises(AssertionError):
                validate_package(incomplete, options())
        for change in changes:
            with self.subTest(change=change), self.assertRaises(AssertionError):
                validate_package(package(**change), options())

    def test_no_diagnostic_fault_or_browser_pm_capability(self):
        for change in ({'diagnostic_gpu': True}, {'diagnostic_gpu': 'false'},
                {'diagnostic_gpu_owner': {'protocol': 'diagnostic'}}, {'diagnostic_gpu_owner': {}},
                {'browser_pm_diagnostic': {'protocol': 'browser-pm-v1'}}, {'browser_pm_diagnostic': {}}):
            with self.subTest(change=change), self.assertRaises(AssertionError):
                validate_package(package(**change), options())
        validate_package(package(diagnostic_gpu=False), options())

    def test_exact_integer_timeout_depends_on_scope_not_duration(self):
        for scope, args in admitted_grid():
            expected = 1800 if scope == 'soak' else 600
            for timeout in (None, False, True, 0, -1, expected - 1, expected + 1,
                    float(expected), str(expected), 600 if expected == 1800 else 1800):
                with self.subTest(scope=scope, timeout=timeout), self.assertRaises(AssertionError):
                    validate_package(package(args, diagnostic_timeout_seconds=timeout), args)
            receipt = package(args)
            del receipt['diagnostic_timeout_seconds']
            with self.assertRaises(AssertionError):
                validate_package(receipt, args)

    def test_only_the_exact_owned_http_fixture_endpoint(self):
        suffix = '?performance=1&duration=20000&gpu=1'
        for base in ('https://127.0.0.1:49153/rotation-seat.html',
                'http://localhost:49153/rotation-seat.html', 'http://[::1]:49153/rotation-seat.html',
                'http://192.0.2.1:49153/rotation-seat.html', 'http://127.0.0.1:49154/rotation-seat.html',
                'http://user@127.0.0.1:49153/rotation-seat.html',
                'http://127.0.0.1:49153/path/rotation-seat.html',
                'http://127.0.0.1:49153/rotation-seat.html;extra',
                'http://127.0.0.1:49153/compare-scroll.html', '//127.0.0.1:49153/rotation-seat.html',
                '\n' + FIXTURE, FIXTURE.replace('127.', '127.\t')):
            with self.subTest(base=base), self.assertRaises(AssertionError):
                validate_package(package(test_url=base + suffix), options())
        for url in (None, '', 1, 'http://[broken', FIXTURE + suffix + '#fragment', FIXTURE + suffix + '#'):
            with self.subTest(url=url), self.assertRaises(AssertionError):
                validate_package(package(test_url=url), options())

    def test_exact_query_flags_including_duplicates_and_blank_unknowns(self):
        good = 'performance=1&duration=20000&gpu=1'
        bad = ('', 'performance=1&gpu=1', 'duration=20000&gpu=1', 'performance=1&duration=20000',
            good.replace('performance=1', 'performance=0'), good.replace('gpu=1', 'gpu=0'),
            good.replace('duration=20000', 'duration=60000'), good.replace('duration=20000', 'duration_ms=20000'),
            good + '&heavy=1', good + '&webgl=1', good + '&physical=1', good + '&media=1',
            good + '&unknown=', good + '&unknown', good + '&gpu=1', good + '&gpu=0',
            good + '&duration=20000', good + '&performance=1', good + '&gpu=',
            good + '&&extra=1', good + '&%67pu=1')
        for query in bad:
            with self.subTest(query=query), self.assertRaises(AssertionError):
                validate_package(package(test_url=FIXTURE + '?' + query), options())
        validate_package(package(test_url=FIXTURE + '?gpu=1&duration=20000&performance=1'), options())

    def test_heavy_webgl_and_physical_flags_match_args_exactly(self):
        for scope, args in admitted_grid():
            for flag in ('heavy', 'webgl', 'physical'):
                receipt = package(args)
                url = receipt['test_url']
                invalid = (url.replace('&' + flag + '=1', ''), url.replace(flag + '=1', flag + '=0'),
                    url + '&' + flag + '=1') if '&' + flag + '=1' in url else (
                    url + '&' + flag + '=1', url + '&' + flag + '=0', url + '&' + flag + '=')
                for wrong in invalid:
                    with self.subTest(scope=scope, flag=flag, url=wrong), self.assertRaises(AssertionError):
                        validate_package({**receipt, 'test_url': wrong}, args)

    def test_package_validation_cannot_skip_scope_admission(self):
        for change in ({'gpu_actions': False}, {'serial': 'unknown'}, {'performance_trace': True},
                {'native_process_sampler': True}, {'browser_pm_mode': 'deep'}):
            with self.subTest(change=change), self.assertRaises(AssertionError):
                validate_package(package(), options(**change))

    def test_no_archive_module_policy_claim_or_device_io_and_no_mutation(self):
        args = options()
        receipt = package()
        before = deepcopy((vars(args), receipt))
        # The retired ordinary receipt has no module-policy proof fields either.
        self.assertNotIn('gpu_kernel_policy', receipt)
        self.assertNotIn('archive_sha256', receipt)
        with patch('builtins.open', side_effect=AssertionError('No file IO')) as files, \
                patch.object(Path, 'open', side_effect=AssertionError('No path IO')) as paths, \
                patch('socket.socket', side_effect=AssertionError('No network IO')) as network, \
                patch('subprocess.Popen', side_effect=AssertionError('No process/device IO')) as processes:
            self.assertEqual(performance_scope(args), 'performance')
            self.assertIsNone(validate_package(receipt, args))
            for mock in (files, paths, network, processes):
                mock.assert_not_called()
        self.assertEqual((vars(args), receipt), before)


if __name__ == '__main__':
    unittest.main()
