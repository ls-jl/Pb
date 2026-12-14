# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 Pb 测试编排、项目参数及结果核对。
# Only Pb test orchestration, project parameters and result checks.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Host-only SQLite/state/seat protocol tests; never run an installed device."""
import copy
import inspect
import json
from pathlib import Path
import re
import shlex
import shutil
import sqlite3
import subprocess
import tempfile
import unittest
from unittest.mock import patch

try:
    import PIL
    import elftools
except ImportError:
    raise unittest.SkipTest('Requires Pillow and pyelftools from the prepared build venv')

from capture_trial_profile import capture_trial_profile
from installed_local_keyboard_checks import KeyboardOwner, keyboard_batch_scripts
from miniapp_rotation_trial import raw_point
from remote_shell import checked_shell
import installed_tab_checks as trial


def fixture(count=2, active=0):
    return dict(profile=3, meta=(('active_profile_id', '3'), ('ui_theme', 'light')),
        profiles=((3, 'PRIVATE PROFILE', 1),),
        settings=((3, 'home_url', 'https://private.invalid/home'), (3, 'next_tab_id', str(101+count))),
        tabs=tuple((3, 101+i, i, 'https://private.invalid/'+str(i), int(i == active)) for i in range(count)),
        nav=((3, 101, 0, 0, 'https://private.invalid/back'),
             (3, 101, 1, 0, 'https://private.invalid/forward')),
        bookmarks=((3, 'https://private.invalid/bookmark', 'PRIVATE BOOKMARK', 123),))


def write_fixture(path, state):
    with sqlite3.connect(path) as db:
        db.executescript('''
            CREATE TABLE meta(key,value);
            CREATE TABLE profiles(id,name,is_default);
            CREATE TABLE profile_settings(profile_id,key,value);
            CREATE TABLE tabs(id INTEGER PRIMARY KEY,profile_id,logical_id,position,url,active);
            CREATE TABLE tab_navigation(tab_id,kind,position,url);
            CREATE TABLE bookmarks(id INTEGER PRIMARY KEY,profile_id,url,title,created_at);
        ''')
        db.executemany('INSERT INTO meta VALUES(?,?)', state['meta'])
        db.executemany('INSERT INTO profiles VALUES(?,?,?)', state['profiles'])
        db.executemany('INSERT INTO profile_settings VALUES(?,?,?)', state['settings'])
        db.executemany('INSERT INTO tabs VALUES(?,?,?,?,?,?)',
                       [(501+i, *row) for i, row in enumerate(state['tabs'])])
        physical = {row[:2]: 501+i for i, row in enumerate(state['tabs'])}
        db.executemany('INSERT INTO tab_navigation VALUES(?,?,?,?)',
                       [(physical[row[:2]], *row[2:]) for row in state['nav']])
        db.executemany('INSERT INTO bookmarks VALUES(?,?,?,?,?)',
                       [(600+i, *row) for i, row in enumerate(state['bookmarks'])])


class StateTests(unittest.TestCase):
    def test_real_sqlite_read_is_logical_and_read_only(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)/'browser.sqlite3'
            expected = fixture()
            write_fixture(path, expected)
            original = path.read_bytes()
            self.assertEqual(trial.read_state(path), expected)
            self.assertEqual(path.read_bytes(), original)
            with sqlite3.connect(path) as db:
                db.execute('UPDATE tabs SET id=id+10000')
                db.execute('UPDATE tab_navigation SET tab_id=tab_id+10000')
                db.execute('UPDATE bookmarks SET id=id+10000')
            self.assertEqual(trial.read_state(path), expected)

    def test_count_active_id_and_order_are_real_database_checks(self):
        mutations = ('UPDATE tabs SET active=0', 'UPDATE tabs SET active=1',
                     'UPDATE tabs SET logical_id=101', 'UPDATE tabs SET position=0',
                     "UPDATE meta SET value='0' WHERE key='active_profile_id'")
        for sql in mutations:
            with self.subTest(sql=sql), tempfile.TemporaryDirectory() as temporary:
                path = Path(temporary)/'db'
                write_fixture(path, fixture())
                with sqlite3.connect(path) as db:
                    db.execute(sql)
                with self.assertRaises(AssertionError):
                    trial.read_state(path)

    def test_original_url_navigation_settings_bookmarks_and_active_preserved(self):
        before = fixture()
        trial.assert_preserved(before, copy.deepcopy(before), [], restored=True)
        for field, replacement in (
            ('tabs', ((3, 101, 0, 'https://changed.invalid/', 1), before['tabs'][1])),
            ('tabs', (before['tabs'][1], before['tabs'][0])),
            ('nav', ()), ('bookmarks', ()), ('meta', ()), ('profiles', ()),
            ('settings', ((3, 'home_url', 'https://changed.invalid/'), (3, 'next_tab_id', '103')))):
            after = dict(before, **{field: replacement})
            with self.subTest(field=field), self.assertRaises(AssertionError) as error:
                trial.assert_preserved(before, after, [], restored=True)
            self.assertNotIn('https://', str(error.exception))
        after = dict(before, tabs=tuple(row[:4]+(1-row[4],) for row in before['tabs']))
        with self.assertRaisesRegex(AssertionError, 'active'):
            trial.assert_preserved(before, after, [], restored=True)

    def test_only_exact_next_id_allocation_is_allowed_not_counter_rewind(self):
        before = fixture()
        after = dict(before, settings=(before['settings'][0], (3, 'next_tab_id', '105')))
        trial.assert_preserved(before, after, [103, 104], restored=True)
        for counter in ('103', '104', '106'):
            after['settings'] = (before['settings'][0], (3, 'next_tab_id', counter))
            with self.assertRaisesRegex(AssertionError, 'allocation'):
                trial.assert_preserved(before, after, [103, 104], restored=True)

    def test_other_profile_is_not_implicitly_profile_one_or_ignored(self):
        before = fixture()
        before['tabs'] += ((8, 77, 0, 'https://private.invalid/other', 1),)
        after = copy.deepcopy(before)
        after['tabs'] = after['tabs'][:-1]
        with self.assertRaises(AssertionError):
            trial.assert_preserved(before, after, [])


class CoordinateTests(unittest.TestCase):
    def test_actual_cli_native_geometry_and_both_real_touch_transforms(self):
        for name in ('y02', 'y07'):
            profile = capture_trial_profile(name)
            width, height = profile.screen[:2]
            command = f'pen_browser\0--pen-browser-mode=native\0--pen-panel-width={width}\0--pen-panel-height={height}\0'
            geometry = trial.panel_geometry(command, profile)
            self.assertEqual(geometry, (width, height, profile.inset))
            physical = raw_point(width-32, height-36, *profile.screen, profile.crop)
            self.assertTrue(all(type(v) is int for v in physical))
            for extra in ('--pen-browser-mode=other', '--pen-panel-width=1', '--remote-debugging-port=0',
                          '--pen-diagnostics', '--pen-diagnostic-capture'):
                with self.subTest(extra=extra), self.assertRaises(AssertionError):
                    trial.panel_geometry(command+extra+'\0', profile)

    def test_tail_coordinate_uses_real_count_and_scroll_not_old_eight_rows(self):
        for width, height, toolbar, count in ((936, 280, 44, 10), (568, 1210, 80, 12),
                                              (568, 1210, 80, 20)):
            viewport = height-toolbar-2-(height//5 if width < height else 0)
            maximum = max(0, count*64+8-viewport)
            log = f'prefix Pen tabs positioned count={count} active=99 requested={maximum} actual={maximum} max={maximum}\n'
            offset = trial.positioned(log, count, 99, height, toolbar)
            self.assertEqual(offset, maximum)
            point = trial.row_point(width, height, toolbar, count, count-1, offset, close=True)
            self.assertEqual(point, (width-33, toolbar+1+8+(count-1)*64-offset+28))
            self.assertLess(point[1], height)
        self.assertIsNone(trial.positioned('no event', 10, 99, 280, 44))
        with self.assertRaisesRegex(AssertionError, 'visible'):
            trial.row_point(936, 280, 44, 10, 0, 414)

    def test_stale_count_wrong_active_range_and_unsettled_position_fail_closed(self):
        log = 'Pen tabs positioned count=10 active=99 requested=414 actual=414 max=414\n'
        for changed in (log.replace('count=10', 'count=9'), log.replace('active=99', 'active=98'),
                        log.replace('actual=414', 'actual=0'), log.replace('max=414', 'max=415')):
            with self.subTest(log=changed), self.assertRaises(AssertionError):
                trial.positioned(changed, 10, 99, 280, 44)

    def test_real_y02_eight_tabs_286_and_border_origin_regression(self):
        log = 'Pen tabs positioned count=8 active=7 requested=286 actual=286 max=286\n'
        self.assertEqual(trial.tabs_viewport(280, 44), 234)
        self.assertEqual(trial.positioned(log, 8, 7, 280, 44), 286)
        self.assertEqual(trial.row_point(936, 280, 44, 8, 7, 286, close=True), (903, 243))
        self.assertEqual(trial.row_point(936, 280, 44, 8, 0, 0), (491, 81))
        with self.assertRaisesRegex(AssertionError, 'scroll extent'):
            trial.positioned(log.replace('286', '284'), 8, 7, 280, 44)
        source = (Path(trial.__file__).parents[1]/'embedder/pen_window.cc').read_text()
        self.assertRegex(source, r'tabs_scroll_->SetBorder\(views::CreateRoundedRectBorder\(1,')

    def test_native_tabs_viewport_oracle_with_asan_ubsan(self):
        compiler = shutil.which('clang++') or shutil.which('c++')
        if compiler is None:
            self.skipTest('Host C++ compiler required for native sanitizer oracle')
        embedder = Path(trial.__file__).parents[1]/'embedder'
        source = '''#include "pen_ui_geometry.h"
            #include <cassert>
            int main() {
              const auto panel = pen::Geometry(936, 280, true).Panel(true);
              const int viewport = panel.height - 2;
              assert(viewport == 233);
              assert(pen::TabsContentHeight(8) - viewport == 287);
              assert(pen::TabsSelectionOffset(8, 6, viewport) == 287);
              assert(pen::TabsSelectionOffset(8, 7, viewport) == 287);
              assert(pen::TabsContentHeight(10) - viewport == 415);
              assert(panel.y + 1 + 8 + 7*64 - 287 + 28 == 243);
              const auto portrait = pen::Geometry(280, 936, true).Panel(true);
              assert(portrait.x == 0 && portrait.width == 280);
              assert(portrait.y == 80 && portrait.height == 669);
              assert(936 - portrait.y - portrait.height == 187);
              assert(pen::TabsContentHeight(12) - (portrait.height - 2) == 109);
            }
        '''
        with tempfile.TemporaryDirectory(prefix='installed-tabs-asan-') as temporary:
            binary = Path(temporary)/'geometry'
            subprocess.run([compiler, '-std=c++17', '-fsanitize=address,undefined',
                '-fno-omit-frame-pointer', '-fno-pie', '-no-pie',
                '-I'+str(embedder), '-x', 'c++', '-', '-o', str(binary)],
                input=source, text=True, capture_output=True, check=True, timeout=30)
            subprocess.run([str(binary)], capture_output=True, check=True, timeout=10)

    def test_restore_preflight_requires_a_fully_visible_boundary_row(self):
        self.assertEqual([trial.restore_edge(936, 280, 44, 8, i) for i in range(8)],
                         ['top', 'top', 'top', None, None, 'bottom', 'bottom', 'bottom'])
        self.assertEqual([trial.restore_edge(568, 1210, 80, 3, i) for i in range(3)],
                         ['bottom']*3)
        self.assertIsNone(trial.restore_edge(568, 1210, 80, 40, 19))

    def test_real_checked_shell_envelope_and_every_tap_fit_legacy_four_kib(self):
        package = '/userdisk/secondary/miniapp/data/mini_app/pkg/8001237796221269'
        runtime, work = package+'/a/assets/browser-runtime', package+'/data/browser/chromium'
        renderer = dict(session='a'*32, browser_pid=234, browser_birth='456',
                        supervisor_pid=123, supervisor_birth='789')
        payload = f'version=1\npid=123\npgid=123\nstarttime=789\nruntime={runtime}\nworkdir={work}'
        owner = KeyboardOwner(None, lambda _: payload, runtime, work,
            '/userdisk/chromium-launch-smoke.ABCDEF/touch /dev/input/by-path/hyn_ts', renderer)
        for script in keyboard_batch_scripts(owner, [(111, 222)]):
            captured = []
            checked_shell(script, lambda wrapped: captured.append(wrapped) or
                '__PEN_REMOTE_EXIT_'+re.search(r"printf '__PEN_REMOTE_EXIT_%s%s__=%d\\n' (\w+) (\w+)", wrapped)[1]+
                re.search(r"printf '__PEN_REMOTE_EXIT_%s%s__=%d\\n' (\w+) (\w+)", wrapped)[2]+'__=0\n')
            self.assertLess(len(captured[0].encode()), 4096)
            self.assertIn(owner.code(), script)
            self.assertIn('active_contacts', script)


class Seat:
    """Independent native panel/list model; only injected physical points act."""
    def __init__(self, name='y02', count=2, active=0):
        self.profile = capture_trial_profile(name)
        self.state = fixture(count, active)
        self.original = copy.deepcopy(self.state)
        self.renderer = dict(session='a'*32, browser_pid=234, browser_birth='456',
                             supervisor_pid=123, supervisor_birth='789')
        self.payload = 'version=1\npid=123\npgid=123\nstarttime=789\nruntime=/runtime\nworkdir=/work'
        self.log = ''
        self.panel = False
        self.offset = 0
        self.inputs = []
        self.commands = []
        self.contacts = 0
        self.owner_lost = False
        self.fault = None
        self.old = None
        self.stale_once = False
        self.drag_noop = False
        w, h = self.profile.screen[:2]
        self.command = f'pen_browser\0--pen-browser-mode=native\0--pen-panel-width={w}\0--pen-panel-height={h}\0'

    def read(self, path):
        if path == '/work/browser.pid':
            return self.payload
        assert path == '/work/chromium.log'
        return self.log

    def snapshot(self, _):
        if self.stale_once and self.old is not None:
            value, self.old = self.old, None
            return copy.deepcopy(value)
        return copy.deepcopy(self.state)

    def adb(self, *args):
        assert args[0] == 'pull' and args[1] == '/private/tabs-readback.sqlite3'

    def emit_position(self, position_current=False):
        rows = trial.current_tabs(self.state)
        active = trial.active_id(self.state)
        index = [row[1] for row in rows].index(active)
        h, toolbar = self.profile.screen[1], self.profile.inset
        w = self.profile.screen[0]
        viewport = h-toolbar-2-(h//5 if w < h else 0)
        maximum = max(0, len(rows)*64+8-viewport)
        if position_current:
            self.offset = 0 if index == 0 else maximum if index == len(rows)-1 else max(0, min(maximum, 8+index*64+28-viewport//2))
        else:
            self.offset = min(maximum, self.offset)
        self.log += f'Pen tabs positioned count={len(rows)} active={active} requested={self.offset} actual={self.offset} max={maximum}\n'

    def physical(self, point):
        return raw_point(*point, *self.profile.screen, self.profile.crop)

    def shell(self, command):
        self.commands.append(command)
        if command.startswith('rm -f '):
            return ''
        assert '/work/browser-ready' in command and '/proc/234/stat' in command
        if self.owner_lost:
            raise RuntimeError('private owner detail https://private.invalid/')
        if command.endswith(' info'):
            return json.dumps(dict(active_contacts=self.contacts))
        if command.endswith('uname -m'):
            return 'aarch64'
        if 'od -An -tx1 -v' in command:
            return self.command.encode().hex()
        if 'sqlite3 -readonly ' in command:
            assert '.backup /private/tabs-readback.sqlite3' in command
            return ''
        if ' swipe-guarded ' in command:
            assert self.panel
            self.inputs.append('drag')
            # The helper's saturation gestures move down the actual list panel.
            if not self.drag_noop:
                w, h = self.profile.screen[:2]
                viewport = h-self.profile.inset-2-(h//5 if w < h else 0)
                self.offset = max(0, self.offset-(viewport-64))
            return '{"guarded_swipe_status":0}'
        matches = re.findall(r'^_pen_keyboard_tap (\d+) (\d+)$', command, re.M)
        assert len(matches) == 1 and 'active_contacts' in command
        point = tuple(map(int, matches[0]))
        width, height = self.profile.screen[:2]
        toolbar = self.profile.inset
        controls = trial.chrome_points(width, height, toolbar)
        self.old = copy.deepcopy(self.state)
        rows = list(self.state['tabs'])
        if point == self.physical(controls['buttons'][2]):
            self.inputs.append('tabs')
            self.panel = not self.panel
            if self.panel:
                self.emit_position(True)
        elif point == self.physical(controls['buttons'][3]):
            assert self.panel
            self.inputs.append('new')
            identifier = trial.next_id(self.state)
            rows = [row[:4]+(0,) for row in rows]
            rows.append((3, identifier, len(rows), 'https://private.invalid/home', 1))
            self.state['tabs'] = tuple(rows)
            self.state['settings'] = (self.state['settings'][0], (3, 'next_tab_id', str(identifier+1)))
            self.panel = False
        else:
            assert self.panel
            for index, row in enumerate(rows):
                y = toolbar+1+8+index*64-self.offset+28
                if point == self.physical((width-33, y)):
                    assert index == len(rows)-1 and row[1] not in {r[1] for r in self.original['tabs']}
                    self.inputs.append('close:'+str(row[1]))
                    rows.pop()
                    rows[-1] = rows[-1][:4]+(1,)
                    self.state['tabs'] = tuple(rows)
                    self.emit_position()
                    break
                if point == self.physical((23 if width < height else width-width//2+23, y)):
                    self.inputs.append('select:'+str(row[1]))
                    self.state['tabs'] = tuple(r[:4]+(int(i == index),) for i, r in enumerate(rows))
                    self.panel = False
                    break
            else:
                raise AssertionError('Physical input missed actual UI row')
        if self.fault and self.inputs[-1] == 'new':
            self.fault(self)
        return ''

    def run(self, output, **options):
        with patch.object(trial, 'read_state', side_effect=self.snapshot), patch.object(trial.time, 'sleep'):
            return trial.run(self.adb, self.shell, self.read, self.profile,
                '/dev/input/by-path/owned-seat', '/runtime', '/work', '/private',
                self.renderer, output, timeout=.02, **options)


class ProtocolTests(unittest.TestCase):
    def test_exact_main_actor_signature(self):
        self.assertEqual(list(inspect.signature(trial.run).parameters)[:10],
            ['adb', 'shell', 'read', 'profile', 'touch', 'runtime', 'work', 'remote', 'renderer', 'output'])

    def test_first_tap_layout_failures_have_controlled_stage_type_and_reason(self):
        cases = (
            (lambda log: log.replace('max=286', 'max=284'), 'tabs_scroll_extent_mismatch'),
            (lambda log: log.replace('count=8', 'count=7'), 'tabs_log_identity_mismatch'),
            (lambda log: log.replace('actual=286', 'actual=284'), 'tabs_position_unsettled'),
            (lambda log: '', 'tabs_position_timeout'))
        for transform, reason in cases:
            with self.subTest(reason=reason), tempfile.TemporaryDirectory() as output:
                seat = Seat('y02', 8, 6)
                emit = seat.emit_position
                def altered(position_current=False):
                    emit(position_current)
                    seat.log = transform(seat.log)
                with patch.object(seat, 'emit_position', side_effect=altered):
                    with self.assertRaisesRegex(RuntimeError, 'Home cleanup'):
                        seat.run(output)
                result = json.loads((Path(output)/'tabs-evidence.json').read_text())
                self.assertEqual(result['failure_stage'], 'create_tabs.tabs_open.positioned')
                self.assertEqual(result['error_type'], 'AssertionError')
                self.assertEqual(result['assert_reason'], reason)
                self.assertEqual((result['added'], result['closed'], result['peak_total']), (0, 0, 8))
                self.assertEqual(seat.inputs, ['tabs'])
                self.assertEqual(seat.state, seat.original)
                self.assertNotIn('private', json.dumps(result))

    def test_delayed_layout_log_waits_without_repeating_the_tabs_tap(self):
        with tempfile.TemporaryDirectory() as output:
            seat = Seat('y02', 8, 6)
            emit, read = seat.emit_position, seat.read
            pending = dict(log=None, reads=0, delays=0)
            def delayed_emit(position_current=False):
                previous = seat.log
                emit(position_current)
                pending.update(log=seat.log, reads=2)
                seat.log = previous
            def delayed_read(path):
                if path == '/work/chromium.log' and pending['log'] is not None:
                    if pending['reads']:
                        pending['reads'] -= 1
                        pending['delays'] += 1
                    else:
                        seat.log, pending['log'] = pending['log'], None
                return read(path)
            with patch.object(seat, 'emit_position', side_effect=delayed_emit), \
                 patch.object(seat, 'read', side_effect=delayed_read):
                result = seat.run(output)
            self.assertEqual(result['status'], 'passed')
            self.assertGreater(pending['delays'], 0)
            self.assertEqual(seat.inputs.count('new'), 2)
            self.assertEqual(seat.inputs.count('tabs'), 5)
            self.assertEqual(seat.state['tabs'], seat.original['tabs'])

    def test_error_diagnostics_never_emit_unknown_exception_text_or_transport_output(self):
        secret = 'https://private.invalid/ PRIVATE USER TEXT /private/path'
        errors = (AssertionError(secret), RuntimeError(secret), ValueError(secret),
                  sqlite3.OperationalError(secret),
                  subprocess.CalledProcessError(73, secret, output=secret, stderr=secret),
                  Exception(secret))
        for error in errors:
            kind, reason = trial.failure_details(error)
            self.assertNotIn('private', json.dumps((kind, reason)))
            self.assertNotIn('TEXT', json.dumps((kind, reason)))
        self.assertEqual(trial.failure_details(AssertionError(secret)),
                         ('AssertionError', 'unclassified_assertion'))
        with tempfile.TemporaryDirectory() as output:
            seat = Seat()
            seat.owner_lost = True
            with self.assertRaises(RuntimeError) as error:
                seat.run(output)
            self.assertNotIn(secret, str(error.exception))
            result = json.loads((Path(output)/'tabs-evidence.json').read_text())
            self.assertEqual(result['failure_stage'], 'preflight.owner')
            self.assertEqual((result['error_type'], result['assert_reason']), ('RuntimeError', 'runtime_failed'))
            self.assertNotIn('private', json.dumps(result))

    def test_y02_ten_y07_twelve_ui_only_reverse_cleanup_and_restore(self):
        for name, count, active, target in (('y02', 3, 0, 10), ('y07', 2, 0, 12),
                                            ('y02', 1, 0, 10), ('y02', 3, 1, 10),
                                            ('y02', 8, 5, 10), ('y02', 8, 6, 10), ('y02', 8, 7, 10),
                                            ('y07', 3, 0, 12), ('y07', 3, 1, 12), ('y07', 3, 2, 12)):
            with self.subTest(name=name, count=count, active=active), tempfile.TemporaryDirectory() as output:
                seat = Seat(name, count, active)
                seat.stale_once = True
                result = seat.run(output, target_total=target)
                self.assertEqual(result['status'], 'passed')
                self.assertTrue(result['restored'])
                self.assertEqual(result['peak_total'], target)
                self.assertEqual(result['added'], target-count)
                self.assertEqual(result['closed'], target-count)
                self.assertEqual(result['logical_active_count'], 1)
                self.assertFalse(result['webcontents_count_verified'])
                closes = [int(value.split(':')[1]) for value in seat.inputs if value.startswith('close:')]
                self.assertEqual(closes, list(range(101+target-1, 101+count-1, -1)))
                self.assertEqual(seat.state['tabs'], seat.original['tabs'])
                self.assertEqual(seat.state['nav'], seat.original['nav'])
                self.assertFalse(seat.panel)
                report = (Path(output)/'tabs-evidence.json').read_text()
                self.assertNotIn('private', report)
                self.assertNotIn('https://', report)
                self.assertEqual((Path(output)/'tabs-evidence.json').stat().st_mode & 0o777, 0o600)
                self.assertTrue(all(len(('sh -c '+shlex.quote(c)).encode())+512 <= 4096 for c in seat.commands))
                self.assertFalse(any('UPDATE ' in c or 'DELETE ' in c or 'INSERT ' in c for c in seat.commands))

    def test_restore_first_really_drags_y02_long_list_instead_of_assuming_top(self):
        for active in (0, 1, 2):
            with self.subTest(active=active), tempfile.TemporaryDirectory() as output:
                seat = Seat('y02', 8, active)
                # Ordinary drags emit no positioning event in this model.
                result = seat.run(output)
                self.assertGreater(result['drags'], 0)
                self.assertIn('select:'+str(101+active), seat.inputs)
                self.assertTrue(result['restored'])
                self.assertEqual(seat.state['tabs'], seat.original['tabs'])

    def test_middle_original_active_refuses_before_any_ui_input_or_state_change(self):
        for name, count, active in (('y02', 8, 3), ('y02', 8, 4), ('y02', 10, 5), ('y07', 40, 19)):
            with self.subTest(name=name, active=active), tempfile.TemporaryDirectory() as output:
                seat = Seat(name, count, active)
                result = seat.run(output)
                self.assertEqual(result['status'], 'pending')
                self.assertEqual(result['reason'], 'original_active_not_edge_visible')
                self.assertEqual((result['added'], result['closed'], result['taps'], result['drags']), (0, 0, 0, 0))
                self.assertFalse(seat.inputs)
                self.assertEqual(seat.state, seat.original)
                self.assertEqual(json.loads((Path(output)/'tabs-evidence.json').read_text()), result)

    def test_top_saturation_must_still_verify_the_actual_selected_logical_id(self):
        with tempfile.TemporaryDirectory() as output:
            seat = Seat('y02', 8, 0)
            seat.drag_noop = True
            with self.assertRaisesRegex(RuntimeError, 'Home cleanup'):
                seat.run(output)
            self.assertIn('drag', seat.inputs)
            self.assertNotEqual(trial.active_id(seat.state), trial.active_id(seat.original))
            result = json.loads((Path(output)/'tabs-evidence.json').read_text())
            self.assertEqual(result['status'], 'failed')
            self.assertFalse(result['restored'])

    def test_impossible_twelve_from_one_refuses_before_any_tap(self):
        with tempfile.TemporaryDirectory() as output:
            seat = Seat('y07', 1)
            with self.assertRaisesRegex(RuntimeError, 'Home cleanup'):
                seat.run(output, target_total=12)
            self.assertFalse(seat.inputs)

    def test_existing_ten_are_not_closed_and_no_new_tabs_are_required(self):
        with tempfile.TemporaryDirectory() as output:
            seat = Seat('y02', 10, 9)
            result = seat.run(output)
            self.assertEqual(result['added'], 0)
            self.assertEqual(result['closed'], 0)
            self.assertEqual(seat.state, seat.original)

    def test_beforeunload_human_contact_owner_change_or_foreign_mutation_stops_all_input(self):
        def beforeunload(seat):
            seat.log += 'Pen web dialog open id=8 type=1 before_unload=1\n'
        def contact(seat):
            seat.contacts = 1
        def ownership(seat):
            seat.owner_lost = True
        def foreign(seat):
            seat.state['tabs'] = tuple(r[:3]+('https://changed.invalid/', r[4]) for r in seat.state['tabs'])
        for fault in (beforeunload, contact, ownership, foreign):
            with self.subTest(fault=fault.__name__), tempfile.TemporaryDirectory() as output:
                seat = Seat()
                seat.fault = fault
                with self.assertRaises(RuntimeError) as error:
                    seat.run(output)
                self.assertNotIn('private', str(error.exception))
                self.assertEqual(seat.inputs, ['tabs', 'new'])
                report = json.loads((Path(output)/'tabs-evidence.json').read_text())
                self.assertEqual(report['status'], 'failed')
                self.assertFalse(report['restored'])
                self.assertFalse(any(value.startswith(('close:', 'select:')) for value in seat.inputs))

    def test_existing_beforeunload_and_contact_stop_before_input(self):
        for field in ('dialog', 'contact', 'owner', 'cdp', 'mode'):
            with self.subTest(field=field), tempfile.TemporaryDirectory() as output:
                seat = Seat()
                if field == 'dialog':
                    seat.log = 'Pen web dialog open id=1 type=1 before_unload=1\n'
                elif field == 'contact':
                    seat.contacts = 1
                elif field == 'owner':
                    seat.owner_lost = True
                elif field == 'cdp':
                    seat.command += '--remote-debugging-port=9222\0'
                else:
                    seat.command = seat.command.replace('mode=native', 'mode=diagnostic')
                with self.assertRaises(RuntimeError):
                    seat.run(output)
                self.assertFalse(seat.inputs)


if __name__ == '__main__':
    unittest.main()
