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
"""Synthetic host validator tests only: NO device, compiler, or DRM acceptance.

Drawn images deliberately test pass/fail logic. They are never installed captures
and do not certify native glyphs, text/selection, password privacy, or hardware.
"""
import copy
import json
from pathlib import Path
import shutil
import shlex
import sqlite3
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from PIL import Image, ImageDraw

import installed_keyboard_evidence as evidence
import installed_local_keyboard_checks as actor
import remote_shell


def geometry():
    return dict(physical_size=[600, 500], logical_size=[600, 500],
        affine=[1, 0, 0, 1, 0, 0], preview=[12, 200, 480, 240],
        keys=[dict(action='language', rect=[190, 450, 80, 40])],
        popup=[118, 294, 224, 152])


def receipt(**changes):
    return dict(dict(source='retained_drm_scanout', released=True, plane=75,
        fb=42, serial=9, width=600, height=500, pitch=2400,
        contact_before=1, contact_after=1), **changes)


def synthetic_text(*, shifted=0, caret_x=150, selection=False):
    image = Image.new('RGB', (600, 500), 'white')
    draw = ImageDraw.Draw(image)
    for row in range(8):
        y = 213+row*25+shifted
        for column in range(6):
            draw.rectangle((34+column*32, y, 44+column*32+(row % 3), y+10), fill=(32, 33, 36))
    if caret_x is not None:
        draw.rectangle((caret_x, 402, caret_x+1, 424), fill=(0, 200, 83))
    if selection:
        draw.rectangle((40, 220, 100, 236), fill=(26, 115, 232))
    return image


class EvidenceChecks(unittest.TestCase):
    def test_fixture_receipts_are_only_inputs_to_validation_not_real_acceptance(self):
        result = evidence.capture_receipt(receipt(), receipt(serial=8), held=True)
        self.assertTrue(result['held_during_lease'])
        for change in (dict(source='fixture'), dict(released=False), dict(plane=0),
                       dict(serial=True), dict(contact_after=0), dict(contact_before=2),
                       dict(contact_before=True)):
            with self.subTest(change=change), self.assertRaises(AssertionError):
                evidence.capture_receipt(receipt(**change), held=True)
        for old in (receipt(serial=10), receipt(plane=76), receipt(width=601)):
            with self.assertRaises(AssertionError):
                evidence.capture_receipt(receipt(), old)

    def test_language_popup_must_be_anchored_and_have_pixels_in_expected_region(self):
        g = geometry()
        before = Image.new('RGB', (600, 500), 'white')
        after = before.copy()
        ImageDraw.Draw(after).rectangle((118, 294, 341, 445), fill='gray')
        self.assertEqual(evidence.popup_evidence(g, before, after)['panel'], g['popup'])
        for bad in (dict(popup=[118, 250, 224, 152]),
                    dict(popup=[220, 294, 224, 152]),
                    dict(popup=[118, 310, 224, 152])):
            with self.assertRaises(AssertionError):
                evidence.popup_evidence(dict(g, **bad), before, after)
        with self.assertRaises(AssertionError):
            evidence.popup_evidence(g, before, before)

    def magnifier_image(self, *, old=False, source=True, magnified=True):
        image = Image.new('RGB', (600, 500), 'white')
        draw = ImageDraw.Draw(image)
        if source:
            draw.rectangle((151, 345, 152, 367), fill=(0, 200, 83))
        top = 278 if old else 226
        draw.rounded_rectangle((90, top, 209, top+51), radius=8,
                               fill=(241, 243, 244), outline=(0, 200, 83))
        if magnified:
            draw.rectangle((150, top+10, 152, top+41), fill=(0, 200, 83))
        return image

    def test_magnifier_extra_52_and_both_current_carets_in_one_held_image(self):
        result = evidence.magnifier_evidence(geometry(), self.magnifier_image(),
                                             (150, 350), receipt())
        self.assertEqual(result['bubble'], [90, 226, 120, 52])
        self.assertTrue(result['full_offset_observed'])
        for image in (self.magnifier_image(old=True), self.magnifier_image(source=False),
                      self.magnifier_image(magnified=False)):
            with self.assertRaises(AssertionError):
                evidence.magnifier_evidence(geometry(), image, (150, 350), receipt())
        with self.assertRaises(AssertionError):
            evidence.magnifier_evidence(geometry(), self.magnifier_image(),
                                       (150, 350), receipt(contact_after=0))

    def test_scroll_requires_multiple_lines_actual_pixel_change_and_same_returned_caret(self):
        before = synthetic_text()
        moved = synthetic_text(shifted=7, caret_x=None)
        result = evidence.scroll_evidence(geometry(), before, moved, before.copy())
        self.assertTrue(result['caret_restored'])
        self.assertGreaterEqual(min(result['visible_lines']), 3)
        for during, returned in ((before, before), (moved, synthetic_text(caret_x=170)),
                                 (moved, synthetic_text(selection=True)),
                                 (moved, synthetic_text(shifted=3))):
            with self.assertRaises(AssertionError):
                evidence.scroll_evidence(geometry(), before, during, returned)

    def test_multiline_growth_is_logarithmic_bounded_and_never_uses_return(self):
        rounds = evidence.growth_rounds(geometry(), 21)
        self.assertLessEqual(rounds, 9)
        self.assertLessEqual(21*2**rounds, 8192)
        with self.assertRaises(AssertionError):
            evidence.growth_rounds(dict(geometry(), preview=[0, 0, 2000, 2000]), 1)

    def test_portrait_affine_is_applied_to_pixels_not_only_coordinates(self):
        image = Image.new('RGB', (3, 2), 'white')
        image.putpixel((2, 0), (0, 200, 83))
        g = dict(physical_size=[3, 2], logical_size=[2, 3], affine=[0, 1, -1, 0, 3, 0])
        logical = evidence.logical_image(image, g)
        self.assertEqual(logical.size, (2, 3))
        self.assertEqual(logical.getpixel((0, 0)), (0, 200, 83))
        with self.assertRaises(AssertionError):
            evidence.logical_image(image, dict(g, affine=[2, 0, 0, 1, 0, 0]))


class OwnerChecks(unittest.TestCase):
    def setUp(self):
        self.renderer = dict(session='a'*32, browser_pid=234, browser_birth='456',
                             supervisor_pid=123, supervisor_birth='789')
        self.payload = 'version=1\npid=123\npgid=123\nstarttime=789\nruntime=/runtime\nworkdir=/work'
        self.commands = []
        self.active = 0
        self.refuse = False

    def shell(self, command):
        self.commands.append(command)
        self.assertNotIn('pkill', command)
        if self.refuse:
            raise AssertionError('changed owner/session/birth/input gate')
        return json.dumps(dict(active_contacts=self.active))

    def owner(self):
        return actor.KeyboardOwner(self.shell, lambda _: self.payload,
            '/runtime', '/work', '/private/touch /dev/input/by-path/owned-seat', self.renderer)

    def test_every_guard_pins_both_pids_births_session_and_input_gate(self):
        owner = self.owner()
        owner.check()
        command = self.commands[-1]
        for required in ('/proc/123/exe', '/proc/234/exe', '/proc/123/stat',
                         '/proc/234/stat', '/work/browser-session', '/work/browser-ready',
                         '/work/browser.pid', '/work/input-enabled', '789', '456'):
            self.assertIn(required, command)
        self.refuse = True
        with self.assertRaises(AssertionError):
            owner.check()

    def test_manual_contact_or_lost_held_contact_rejected(self):
        owner = self.owner()
        self.active = 1
        with self.assertRaises(AssertionError):
            owner.check()
        owner.check(contacts=1)
        self.active = 0
        with self.assertRaises(AssertionError):
            owner.check(contacts=1)

    def test_foreign_supervisor_and_malformed_session_never_reach_shell(self):
        self.renderer['supervisor_birth'] = '790'
        with self.assertRaises(AssertionError):
            self.owner()
        self.assertFalse(self.commands)
        self.renderer['session'] = 'not-a-session'
        with self.assertRaises(AssertionError):
            self.owner()
        self.assertFalse(self.commands)


class BatchTransportChecks(unittest.TestCase):
    """Real host sh + mocked commands, never ADB, /proc reads or touch IO."""
    def owner(self, runtime='/runtime', work='/work', tool='pen_fake_touch'):
        payload = ('version=1\npid=123\npgid=123\nstarttime=789\n'
                   f'runtime={runtime}\nworkdir={work}')
        return actor.KeyboardOwner(lambda _: self.fail('No transport during planning'),
            lambda _: payload, runtime, work, tool,
            dict(session='a'*32, browser_pid=234, browser_birth='456',
                 supervisor_pid=123, supervisor_birth='789'))

    def wrapped(self, script):
        commands = []
        token = '1'*32
        with patch.object(remote_shell.secrets, 'token_hex', return_value=token):
            remote_shell.checked_shell(script, lambda text: commands.append(text) or
                '__PEN_REMOTE_EXIT_'+token+'__=0\n')
        return commands[0]

    def test_actual_checked_shell_bytes_stay_below_legacy_4k_with_realistic_paths(self):
        package = '/userdisk/secondary/miniapp/data/mini_app/pkg/8001237796221269'
        cases = [self.owner(),
            self.owner(package+'/a/assets/browser-runtime', package+'//data//browser/chromium',
                '/userdisk/chromium-launch-smoke.hP6DfY/touch /dev/input/by-path/hyn_ts'),
            self.owner("/runtime/quote'"+'x'*65, '/work/'+'long/'*16,
                       "'/private/touch tool' /dev/input/by-path/owned-seat")]
        points = [(100+i, 200+i) for i in range(32)]
        for owner in cases:
            scripts = actor.keyboard_batch_scripts(owner, points)
            self.assertLessEqual(len(scripts), 8)
            recovered = []
            for script in scripts:
                self.assertLess(len(self.wrapped(script).encode('utf-8')), 4096)
                self.assertEqual(script.count(owner.code()), 1)
                for line in script.splitlines():
                    if line.startswith('_pen_keyboard_tap '):
                        recovered.append(tuple(map(int, line.split()[1:])))
            self.assertEqual(recovered, points)
        # Reproduce the old failure without invoking a transport or device.
        old = ''.join(cases[1].code()+'pen_fake_touch tap 100 200\nsleep 0.09\n'
                      for _ in range(21))
        self.assertGreater(len(self.wrapped(old).encode('utf-8')), 20*1024)

    def test_chunking_is_preflighted_and_preserves_order(self):
        owner = self.owner()
        original = owner.code()
        # Move the fixed guard near the transport ceiling with inert shell text.
        prefix = actor.keyboard_batch_scripts(owner, [(1, 2)])[0]
        padding = 3400-len(('sh -c '+shlex.quote(prefix)).encode())
        owner.code = lambda: original+'# '+('x'*max(0,padding))+'\n'
        scripts = actor.keyboard_batch_scripts(owner, [(i, i) for i in range(32)])
        self.assertGreater(len(scripts), 1)
        self.assertLessEqual(len(scripts), 8)
        for script in scripts:
            self.assertLess(len(self.wrapped(script).encode()), 4096)
        # A guard that leaves room for only one tap would need 32 RPCs. Reject
        # that plan as a whole rather than starting partial physical input.
        owner.code = lambda: original+'# '+('x'*max(0,padding+150))+'\n'
        with self.assertRaisesRegex(AssertionError, 'RPC budget'):
            actor.keyboard_batch_scripts(owner, [(i, i) for i in range(32)])
        owner.code = lambda: original+'# '+('x'*4096)+'\n'
        with self.assertRaises(AssertionError):
            actor.keyboard_batch_scripts(owner, [(1, 2)])

    def execute_mock(self, fault=''):
        owner = self.owner()
        q = shlex.quote
        prefix = ('_pen_test_taps=0\n_pen_test_fault='+q(fault)+'\n'
            'cat() {\ncase "$1" in\n'+
            q('/work/browser-session')+'|'+q('/work/browser-ready')+')\n'
            'if [ "$_pen_test_fault" = session ] && [ "$_pen_test_taps" -gt 0 ]; '
            'then echo '+q('b'*32)+'; else echo '+q(owner.session)+'; fi;;\n'+
            q('/work/browser.pid')+') printf "%s\\n" '+q(owner.payload)+';;\n'+
            q('/work/input-enabled')+')\n'
            'if [ "$_pen_test_fault" = input ] && [ "$_pen_test_taps" -gt 0 ]; '
            'then echo 0; else echo 1; fi;;\n*) exit 66;; esac\n}\n'
            'readlink() {\ncase "$1" in\n'
            '/proc/123/exe) echo /runtime/browser-supervisor;;\n'
            '/proc/234/exe) echo /runtime/pen_browser;;\n*) exit 66;; esac\n}\n'
            'awk() {\n'
            'if [ "$_pen_test_fault" = birth ] && [ "$_pen_test_taps" -gt 0 ]; '
            'then echo 999; return; fi\n'
            'case "$2" in /proc/123/stat) echo 789;; /proc/234/stat) echo 456;; '
            '*) exit 66;; esac\n}\n'
            'sleep() { return 0; }\n'
            'pen_fake_touch() {\ncase "$1" in\ninfo)\n'
            'if [ "$_pen_test_fault" = contact ] && [ "$_pen_test_taps" -gt 0 ]; '
            'then echo \'{"active_contacts":1}\'; '
            'else echo \'{"active_contacts":0}\'; fi\n'
            'if [ "$_pen_test_fault" = info ]; then return 1; fi;;\n'
            'tap) _pen_test_taps=$((_pen_test_taps+1)); '
            'printf "TAP:%s,%s\\n" "$2" "$3";;\n*) exit 66;; esac\n}\n')
        scripts = actor.keyboard_batch_scripts(owner, [(1, 2), (3, 4), (5, 6)])
        outputs = []

        def execute(text):
            reply = subprocess.run(['sh', '-c', text], capture_output=True,
                                   text=True, check=True, timeout=5)
            outputs.append(reply.stdout)
            return reply.stdout

        try:
            for script in scripts:
                remote_shell.checked_shell(prefix+script, execute)
        except subprocess.CalledProcessError as error:
            return error.returncode, error.output
        return 0, ''.join(outputs)

    def test_posix_function_and_grep_survive_checked_shell_quoting(self):
        status, output = self.execute_mock()
        self.assertEqual(status, 0)
        self.assertEqual(output.count('TAP:'), 3)
        self.assertIn('TAP:1,2', output)
        self.assertIn('TAP:5,6', output)

    def test_per_tap_owner_and_contact_revocation_abort_without_more_input(self):
        for fault, wanted in (('session', 73), ('birth', 73), ('input', 73),
                              ('contact', 75), ('info', 75)):
            with self.subTest(fault=fault):
                status, output = self.execute_mock(fault)
                self.assertEqual(status, wanted)
                self.assertEqual(output.count('TAP:'), 0 if fault == 'info' else 1)


class DatabaseChecks(unittest.TestCase):
    def test_fingerprint_reads_only_and_detects_logical_user_state_changes(self):
        with tempfile.TemporaryDirectory() as temporary:
            db = Path(temporary)/'source.sqlite3'
            with sqlite3.connect(db) as connection:
                connection.executescript('''
                    CREATE TABLE meta(key,value);
                    CREATE TABLE profiles(id,name,is_default);
                    CREATE TABLE profile_settings(profile_id,key,value);
                    CREATE TABLE tabs(id,profile_id,logical_id,position,url,active);
                    CREATE TABLE tab_navigation(tab_id,kind,position,url);
                    CREATE TABLE visits(id,profile_id,url);
                    CREATE TABLE bookmarks(id,profile_id,url,title);
                    INSERT INTO meta VALUES('active_profile_id','1');
                    INSERT INTO tabs VALUES(1,1,1,0,'https://private.invalid/original',1);
                    INSERT INTO tab_navigation VALUES(1,'back',0,'https://private.invalid/earlier');
                ''')
            original = db.read_bytes()
            pulls = []

            def adb(action, source, destination):
                self.assertEqual(action, 'pull')
                self.assertEqual(source, '/work/chromium/browser.sqlite3')
                pulls.append(source)
                shutil.copyfile(db, destination)

            first = actor.logical_state_fingerprint(adb, lambda _: '', '/work')
            self.assertEqual(db.read_bytes(), original)
            self.assertNotIn('private', first)
            with sqlite3.connect(db) as connection:
                connection.execute('UPDATE tabs SET id=42')
                connection.execute('UPDATE tab_navigation SET tab_id=42')
            self.assertEqual(first, actor.logical_state_fingerprint(adb, lambda _: '', '/work'))
            with sqlite3.connect(db) as connection:
                connection.execute("UPDATE tabs SET url='https://private.invalid/changed'")
            self.assertNotEqual(first, actor.logical_state_fingerprint(adb, lambda _: '', '/work'))
            with sqlite3.connect(db) as connection:
                connection.execute("UPDATE tabs SET url='https://private.invalid/original'")
                connection.execute("UPDATE tab_navigation SET url='https://private.invalid/changed'")
            self.assertNotEqual(first, actor.logical_state_fingerprint(adb, lambda _: '', '/work'))
            self.assertEqual(len(pulls), 4)

    def state(self):
        return dict(stable='semantic-hash', visits=[(1, 1, 'https://fixture.invalid/')],
                    active=[(1, 'https://fixture.invalid/')])

    def test_unchanged_history_is_reported_truthfully(self):
        state = self.state()
        result = actor.assert_logical_state_preserved(state, copy.deepcopy(state))
        self.assertTrue(result['history_completely_unchanged'])
        self.assertEqual(result['initial_active_url_visits_added'], 0)

    def test_bounded_startup_visits_are_not_claimed_as_unchanged_history(self):
        before, after = self.state(), self.state()
        after['visits'] += [(i, 1, 'https://fixture.invalid/') for i in range(2, 6)]
        result = actor.assert_logical_state_preserved(before, after)
        self.assertTrue(result['existing_history_unchanged'])
        self.assertFalse(result['history_completely_unchanged'])
        self.assertEqual(result['initial_active_url_visits_added'], 4)
        self.assertNotIn('fixture.invalid', json.dumps(result))

    def test_state_or_existing_history_mutation_is_rejected(self):
        for field, replacement in (
                ('stable', 'different-settings-url-or-navigation'),
                ('visits', []), ('visits', [(1, 1, 'https://foreign.invalid/')])):
            with self.subTest(field=field, replacement=replacement):
                before, after = self.state(), self.state()
                after[field] = replacement
                with self.assertRaises(AssertionError):
                    actor.assert_logical_state_preserved(before, after)

    def test_new_foreign_url_profile_and_excessive_visits_are_rejected(self):
        for extra in ([(2, 1, 'https://foreign.invalid/')],
                      [(2, 2, 'https://fixture.invalid/')],
                      [(i, 1, 'https://fixture.invalid/') for i in range(2, 7)]):
            with self.subTest(extra=extra):
                before, after = self.state(), self.state()
                after['visits'] += extra
                with self.assertRaises(AssertionError):
                    actor.assert_logical_state_preserved(before, after)


class ActorBoundaryChecks(unittest.TestCase):
    def test_lost_owner_stops_actor_before_any_compiler_or_device_input(self):
        command = ('pen_browser\0--pen-browser-mode=native\0--pen-panel-width=600\0'
                   '--pen-panel-height=500\0').encode().hex()
        payload = 'version=1\npid=123\npgid=123\nstarttime=789\nruntime=/runtime\nworkdir=/work'
        renderer = dict(session='a'*32, browser_pid=234, browser_birth='456',
                        supervisor_pid=123, supervisor_birth='789')
        calls = []

        def shell(text):
            calls.append(text)
            if text.startswith('od '):
                return command
            raise AssertionError('changed owner')

        with patch.object(actor.subprocess, 'run', side_effect=AssertionError('No build allowed')) as build:
            with self.assertRaisesRegex(AssertionError, 'changed owner'):
                actor.run(lambda *args: self.fail('No ADB allowed'), shell,
                    lambda _: payload, SimpleNamespace(screen=(600, 500), crop=None),
                    '/dev/input/by-path/owned-seat', '/runtime', '/work', '/private',
                    '/unused', renderer, dict(portrait=False, chinese=0), address_point=(10,10))
            build.assert_not_called()
        self.assertEqual(len(calls), 2)

    def test_official_stays_manual_and_password_is_not_claimed_as_device_pass(self):
        import ast
        tree = ast.parse(Path(actor.__file__).read_text())
        source = ast.unparse(tree)
        self.assertIn("if official:", source)
        self.assertIn("phase='awaiting'", source)
        self.assertIn("password=dict(status='pending'", source)
        self.assertIn('acceptance_complete=False', source)
        self.assertNotIn('input text', source)
        self.assertNotIn('Runtime.evaluate', source)


if __name__ == '__main__':
    unittest.main()
