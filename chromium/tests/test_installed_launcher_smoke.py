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
"""Host-only launcher geometry/admission checks; never invoke ADB or a compiler."""
import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

try:
    from PIL import Image, ImageDraw
    import elftools
except ImportError:
    raise unittest.SkipTest('Requires Pillow and pyelftools from the prepared build venv')

import installed_launcher_smoke as smoke
import package_launch as launch
from capture_trial_profile import capture_trial_profile
from launch_archive_fixture import archive_entries, seal_launch_fixture, snapshot_project, write_entries
from miniapp_rotation_trial import raw_point


def screen_for(name):
    profile = capture_trial_profile(name)
    return dict(zip(('width', 'height', 'direction', 'tp_direction', 'tp_xoffset', 'tp_yoffset'),
        (*profile.screen, profile.screen[2], *profile.touch_offsets)),
        xoffset=0, yoffset=107 if name == 'meb' else 0)


class GeometryTests(unittest.TestCase):
    def test_permission_button_uses_source_qualified_live_geometry(self):
        line='[42:42:1104/120000:INFO:pen_browser/pen_window.cc:100] Pen permission toolbar count=2 panel=0 address=100,4,176,32 button=4,4,92,32'
        self.assertEqual(smoke.permission_button_point(line,280,936),(50,20))
        for bad in (line.replace('pen_window.cc','CONSOLE'),line.split('] ',1)[1],
                    line.replace('panel=0','panel=2'),line.replace('92,32','999,32'),
                    line.replace('button=4','button=-1'),line.replace('92,32','1,32')):
            with self.subTest(line=bad),self.assertRaises(AssertionError):
                smoke.permission_button_point(bad,280,936)

    def test_address_touch_uses_native_permission_aware_bounds_not_text(self):
        line='[42:42:1104/120000:INFO:pen_browser/pen_window.cc:100] Pen permission toolbar count=0 panel=0 address=36,4,240,32 button=4,4,28,32'
        self.assertEqual(smoke.permission_address_point(line,280,936),(156,20))
        for bad in (line.replace('pen_window.cc','CONSOLE'),line.split('] ',1)[1],
                    line.replace('panel=0','panel=2'),line.replace('240,32','999,32'),
                    line.replace('address=36','address=-1')):
            with self.subTest(line=bad),self.assertRaises(AssertionError):smoke.permission_address_point(bad,280,936)

    def test_live_browser_geometry_preserves_four_saved_modes(self):
        for name in ('meb','y02','y07'):
            profile = capture_trial_profile(name)
            for mode, delta in (('native',0),('rotate90',90),('rotate180',180),('rotate270',270)):
                width,height = profile.screen[:2] if delta in (0,180) else profile.screen[1::-1]
                rotation = (profile.screen[2]+delta)%360
                command = f'pen_browser\0--pen-browser-mode={mode}\0--pen-panel-width={width}\0--pen-panel-height={height}\0'
                environment = f'CHROMIUM_PANEL_WIDTH={width}\0CHROMIUM_PANEL_HEIGHT={height}\0CHROMIUM_TOUCH_ROTATION={rotation}\0'
                with self.subTest(name=name,mode=mode):
                    self.assertEqual(smoke.browser_geometry(command,environment,profile),
                        dict(mode=mode,width=width,height=height,touch_rotation=rotation))
                    for bad_command,bad_environment in ((command+'--pen-browser-mode=native\0',environment),
                        (command,environment+'CHROMIUM_TOUCH_ROTATION=0\0'),
                        (command.replace(f'--pen-panel-width={width}', '--pen-panel-width=999'),environment),
                        (command,environment.replace(f'CHROMIUM_TOUCH_ROTATION={rotation}', 'CHROMIUM_TOUCH_ROTATION=45')),
                        (command.replace(f'--pen-browser-mode={mode}', '--pen-browser-mode=last'),environment)):
                        with self.assertRaises(AssertionError):smoke.browser_geometry(bad_command,bad_environment,profile)

    def test_measured_primary_sizes_and_unchanged_two_pen_rotation(self):
        for name, size in (('meb', (480, 960)), ('y02', (280, 936)), ('y07', (568, 1210))):
            profile = capture_trial_profile(name)
            screen = screen_for(name)
            with self.subTest(name=name):
                self.assertEqual(smoke.primary_geometry(profile, screen)[0], size)
                raw = Image.new('RGB', size)
                draw = ImageDraw.Draw(raw)
                draw.rectangle((11, 17, 80, 120), fill=(19, 87, 225))
                panel = smoke.primary_panel(raw, profile, screen)
                self.assertEqual(panel.size, profile.screen[:2])
                if name != 'meb':
                    old_rotation = Image.Transpose.ROTATE_180 if name == 'y07' else Image.Transpose.ROTATE_270
                    self.assertEqual(panel.tobytes(), raw.transpose(old_rotation).tobytes())
                    del screen['xoffset'], screen['yoffset']
                    self.assertEqual(smoke.primary_panel(raw, profile, screen).tobytes(), panel.tobytes())

    def test_orange_framework_crop_uses_107_not_touch_113(self):
        profile = capture_trial_profile('meb')
        raw = Image.new('RGB', (480, 960), (121, 214, 107))
        draw = ImageDraw.Draw(raw)
        draw.rectangle((107, 0, 372, 959), fill=(12, 34, 56))
        # Independent framework mapping: logical (x,y) reads raw (y+107,959-x).
        corners = {(0, 0): (255, 0, 0), (959, 0): (0, 255, 0),
                   (0, 265): (0, 0, 255), (959, 265): (255, 255, 255)}
        for (x, y), color in corners.items():
            raw.putpixel((y + 107, 959 - x), color)
        draw.rectangle((247, 548, 282, 659), fill=(121, 214, 107))
        panel = smoke.primary_panel(raw, profile, screen_for('meb'))
        for point, color in corners.items():
            self.assertEqual(panel.getpixel(point), color)
        self.assertEqual(smoke.button(panel), (355.5, 157.5))
        self.assertEqual(raw_point(*smoke.button(panel), *profile.screen, profile.crop), (270, 604))
        self.assertEqual(raw_point(0, 0, *profile.screen, profile.crop), (113, 960))
        self.assertEqual(raw_point(959, 265, *profile.screen, profile.crop), (378, 0))
        # No launch-colored pixels outside the framework viewport can be used.
        draw.rectangle((107, 0, 372, 959), fill=(12, 34, 56))
        with self.assertRaisesRegex(AssertionError, 'No launch button'):
            smoke.button(smoke.primary_panel(raw, profile, screen_for('meb')))

    def test_unknown_geometry_offsets_and_touch_configuration_fail_closed(self):
        for name in ('meb', 'y02', 'y07'):
            profile = capture_trial_profile(name)
            screen = screen_for(name)
            for key in screen:
                bad = dict(screen)
                bad[key] += 1
                with self.subTest(name=name, field=key), self.assertRaises(AssertionError):
                    smoke.primary_geometry(profile, bad)
            for key in ('xoffset', 'yoffset'):
                for value in (True, '0', None):
                    with self.subTest(name=name, field=key, value=value), self.assertRaises(AssertionError):
                        smoke.primary_geometry(profile, dict(screen, **{key: value}))
        bad = screen_for('meb')
        del bad['yoffset']
        with self.assertRaisesRegex(AssertionError, 'Orange framework viewport'):
            smoke.primary_geometry(capture_trial_profile('meb'), bad)

    def test_primary_images_cannot_substitute_panel_size_or_alpha(self):
        for name in ('meb', 'y02', 'y07'):
            profile = capture_trial_profile(name)
            screen = screen_for(name)
            for image in (Image.new('RGB', (266, 960)), Image.new('RGBA', smoke.primary_geometry(profile, screen)[0])):
                with self.subTest(name=name, image=image.mode), self.assertRaises(AssertionError):
                    smoke.primary_panel(image, profile, screen)

    def test_touch_maxima_are_not_the_orange_crop_maxima(self):
        for name, maximum in (('meb', (480, 960)), ('y02', (279, 935)), ('y07', (568, 1210))):
            profile = capture_trial_profile(name)
            good = dict(x_max=maximum[0], y_max=maximum[1], active_contacts=0)
            smoke.validate_touch_info(good, profile)
            for bad in (dict(good, active_contacts=1), dict(good, x_max=maximum[0] - 1),
                        dict(good, y_max=maximum[1] - 1)):
                with self.subTest(name=name, bad=bad), self.assertRaises(AssertionError):
                    smoke.validate_touch_info(bad, profile)
        with self.assertRaises(AssertionError):
            smoke.validate_touch_info(dict(x_max=378, y_max=960, active_contacts=0), capture_trial_profile('meb'))


class PreservingAdmissionTests(unittest.TestCase):
    def registry(self):
        return dict(PackageList=[dict(id='8080222437664451', Category='HOME', SystemApp=True),
            dict(id=smoke.APP_ID, Category='APP'), dict(id='8001779591038449', Category='APP')])

    def test_occupied_string_or_integer_test_id_and_wpe_are_preserved(self):
        for identifier in (smoke.APP_ID, int(smoke.APP_ID)):
            registry = self.registry()
            registry['PackageList'][1]['id'] = identifier
            before = copy.deepcopy(registry)
            self.assertEqual(smoke.preserving_test_home(registry), '8080222437664451')
            self.assertEqual(registry, before)

    def test_preset_only_registry_requires_independent_occupied_slot(self):
        registry = dict(PackageList=self.registry()['PackageList'][:1])
        manifest = dict(appid=smoke.APP_ID, appName='Chromium')
        before = copy.deepcopy((registry, manifest))
        self.assertEqual(smoke.preserving_test_home(registry, manifest), '8080222437664451')
        self.assertEqual((registry, manifest), before)
        for bad in ({}, dict(appid='8001779591038449'), dict(appid=smoke.APP_ID, SystemApp=True),
                    dict(appid=smoke.APP_ID, Category='HOME'), []):
            with self.subTest(manifest=bad), self.assertRaises(AssertionError):
                smoke.preserving_test_home(registry, bad)
        with self.assertRaises(AssertionError):
            smoke.preserving_test_home(dict(PackageList=[]), manifest)

    def test_fresh_or_ambiguous_registry_never_bypasses_preserving_admission(self):
        original = self.registry()
        cases = [None, {}, dict(PackageList={}), dict(PackageList=[None]),
                 dict(PackageList=original['PackageList'][:1]),
                 dict(PackageList=original['PackageList'][1:])]
        for entry in (original['PackageList'][0], original['PackageList'][1],
                dict(id='123', Category='HOME', SystemApp=True)):
            cases.append(dict(PackageList=[*original['PackageList'], entry]))
        for fields in (dict(Category='HOME'), dict(SystemApp=True)):
            bad = copy.deepcopy(original)
            bad['PackageList'][1].update(fields)
            cases.append(bad)
        for identifier in (None, True, 0, -1, 'invalid', '\u0661', 123.0):
            bad = copy.deepcopy(original)
            bad['PackageList'][2]['id'] = identifier
            cases.append(bad)
        for registry in cases:
            before = copy.deepcopy(registry)
            with self.subTest(registry=registry), self.assertRaises(AssertionError):
                smoke.preserving_test_home(registry)
            self.assertEqual(registry, before)

    def test_explicit_fresh_admission_refuses_orphan_data_and_alternate_registry(self):
        entries = self.registry()['PackageList']
        clean = json.dumps({'PackageList': entries[:1]})
        read = lambda p: clean if p.endswith('/local_packages.json') else ''
        self.assertEqual(smoke.require_fresh_app(lambda _: 'absent', read), '8080222437664451')
        with self.assertRaisesRegex(AssertionError, 'occupied'):
            smoke.require_fresh_app(lambda cmd: 'occupied' if '/userdata/' in cmd else 'absent', read)
        with self.assertRaisesRegex(AssertionError, 'firmware registration'):
            smoke.require_fresh_app(lambda _: 'absent', lambda p: smoke.APP_ID if p.endswith('thirdparty.json') else read(p))
        with self.assertRaises(AssertionError):
            smoke.require_fresh_app(lambda _: 'absent', lambda p: json.dumps({'PackageList': entries})
                                    if p.endswith('/local_packages.json') else '')


class DeviceBoundary(Exception):
    """Host spy stops at the first would-be ADB read, without executing it."""


class ArchiveAdmissionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory(prefix='installed-launcher-host-')
        cls.addClassCleanup(temporary.cleanup)
        cls.root = Path(temporary.name)
        cls.project = snapshot_project(cls.root / 'project')
        replacement = patch.object(launch, 'PROJECT', cls.project)
        replacement.start()
        cls.addClassCleanup(replacement.stop)

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(dir=self.root)
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.archive = self.directory / 'test.amr'
        self.output = self.directory / 'output'
        self.manifest = dict(appid=smoke.APP_ID, props=dict(browser_engine='chromium',
            browser_diagnostics=False, browser_diagnostic_timeout_seconds=0,
            browser_diagnostic_capture=False, browser_input_enabled=True))
        self.receipt = dict(touch_trial=True, diagnostics=False, diagnostic_capture=False,
                            diagnostic_timeout_seconds=0)
        write_entries(self.archive, {'index.js':
            b"engine: this.pageOptions().engine === undefined ? 'chromium' : this.pageOptions().engine"})
        self.seal()

    def seal(self):
        seal_launch_fixture(self.archive, self.receipt, manifest=self.manifest)

    def run_actor(self, serial='MEB0400008900794', installed=False, keyboard=False, permission=False):
        arguments = ['installed_launcher_smoke.py', '--serial', serial, '--archive', str(self.archive),
                     '--output', str(self.output)]
        if installed:
            arguments.append('--installed')
        if keyboard:
            arguments.append('--keyboard-smoke')
        if permission:
            arguments.append('--permission-smoke')
        with patch.object(sys, 'argv', arguments), \
                patch.object(smoke.subprocess, 'check_output', side_effect=DeviceBoundary) as adb, \
                patch.object(smoke.subprocess, 'run', side_effect=AssertionError('No host compiler allowed')) as compiler:
            try:
                smoke.main()
            finally:
                self.adb_calls = adb.call_args_list
                compiler.assert_not_called()

    def assert_before_device(self):
        with self.assertRaises((AssertionError, ValueError, KeyError)):
            self.run_actor()
        self.assertEqual(self.adb_calls, [])
        self.assertFalse(self.output.exists())

    def test_all_three_serials_keep_the_real_current_source_gate(self):
        for serial in smoke.SERIAL_PROFILES:
            for installed in (False, True):
                with self.subTest(serial=serial, installed=installed), self.assertRaises(DeviceBoundary):
                    self.run_actor(serial, installed)
                command = self.adb_calls[0].args[0]
                self.assertEqual(command[:4], ['adb', '-s', serial, 'shell'])
                self.assertIn('uname -m', command[4])
                self.assertEqual(len(self.adb_calls), 1)
                self.output.rmdir()

    def test_unmeasured_serial_stops_before_device(self):
        with self.assertRaisesRegex(AssertionError, 'Unmeasured launcher pen'):
            self.run_actor('unknown')
        self.assertEqual(self.adb_calls, [])

    def test_permission_trial_keeps_archive_gate_and_rejects_keyboard_overlap(self):
        with self.assertRaises(DeviceBoundary):
            self.run_actor(permission=True)
        self.assertEqual(len(self.adb_calls),1)
        self.output.rmdir()
        with self.assertRaises(SystemExit):
            self.run_actor(permission=True,keyboard=True)
        self.assertEqual(self.adb_calls,[])
        path=self.project/'src/pages/index/index.vue'
        original=path.read_bytes()
        try:
            path.write_bytes(original+b'\n')
            with self.assertRaises((AssertionError,ValueError,KeyError)):
                self.run_actor(permission=True)
            self.assertEqual(self.adb_calls,[])
        finally:
            path.write_bytes(original)

    def test_stale_source_and_old_or_tampered_archives_stop_before_device(self):
        path = self.project / 'src/pages/index/index.vue'
        original = path.read_bytes()
        try:
            path.write_bytes(original + b'\n')
            self.assert_before_device()
        finally:
            path.write_bytes(original)
        original_entries = archive_entries(self.archive)
        for fault in ('missing-contract', 'old-contract', 'changed-jsapi'):
            entries = dict(original_entries)
            if fault == 'missing-contract':
                del entries[launch.CONTRACT_PATH]
            elif fault == 'old-contract':
                contract = json.loads(entries[launch.CONTRACT_PATH])
                contract['version'] = 'historical'
                entries[launch.CONTRACT_PATH] = json.dumps(contract).encode()
            else:
                entries[launch.JSAPI_PATH] += b'changed'
            write_entries(self.archive, entries)
            receipt = dict(self.receipt, archive_sha256=launch.digest(self.archive))
            if launch.CONTRACT_PATH in entries:
                receipt['launch_contract_sha256'] = hashlib.sha256(entries[launch.CONTRACT_PATH]).hexdigest()
            (self.archive.parent / 'package-receipt.json').write_text(json.dumps(receipt))
            with self.subTest(fault=fault):
                self.assert_before_device()

    def test_ordinary_manifest_and_receipt_gates_precede_all_device_access(self):
        original_manifest, original_receipt = copy.deepcopy(self.manifest), copy.deepcopy(self.receipt)
        faults = [('props', 'browser_input_enabled', value) for value in (False, 1, None)]
        faults += [('props', 'browser_diagnostics', True), ('props', 'browser_diagnostic_timeout_seconds', 60),
                   ('props', 'browser_diagnostic_timeout_seconds', False), ('props', 'browser_diagnostic_capture', True),
                   ('receipt', 'touch_trial', False), ('receipt', 'diagnostics', True),
                   ('receipt', 'diagnostic_capture', True), ('receipt', 'diagnostic_timeout_seconds', 60),
                   ('receipt', 'diagnostic_timeout_seconds', False)]
        for target, key, value in faults:
            self.manifest, self.receipt = copy.deepcopy(original_manifest), copy.deepcopy(original_receipt)
            (self.manifest['props'] if target == 'props' else self.receipt)[key] = value
            self.seal()
            with self.subTest(target=target, key=key, value=value):
                self.assert_before_device()

    def test_explicit_keyboard_capture_path_is_not_an_ordinary_bypass(self):
        self.manifest['props']['browser_diagnostic_capture'] = True
        self.receipt['diagnostic_capture'] = True
        self.seal()
        with self.assertRaises(DeviceBoundary):
            self.run_actor(keyboard=True)
        self.assertEqual(len(self.adb_calls), 1)
        self.output.rmdir()
        self.manifest['props']['browser_input_enabled'] = False
        self.seal()
        with self.assertRaisesRegex(AssertionError, 'touch-disabled'):
            self.run_actor(keyboard=True)
        self.assertEqual(self.adb_calls, [])


if __name__ == '__main__':
    unittest.main()
