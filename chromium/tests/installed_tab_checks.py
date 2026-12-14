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
"""Opt-in installed native Tabs acceptance; the launcher actor owns admission/Home.

No entry point, device discovery, CDP, capture, database restore or page input.
Call run with the admitted ordinary launcher's existing context. target_total is
10 or 12, but at most ten tabs may be added (refuse an impossible plan upfront).
An original active row invisible at both list boundaries returns pending before input.
Private logical snapshots live only in memory and temporary read-only backups.
"""
import json
import math
from contextlib import contextmanager
from pathlib import Path
import re
import shlex
import sqlite3
import subprocess
import tempfile
import time

from installed_local_keyboard_checks import KeyboardOwner, keyboard_batch_scripts
from miniapp_rotation_trial import raw_point
from native_rotated_chrome_checks import chrome_points


TABS_BORDER = 1  # Window::tabs_scroll_ uses CreateRoundedRectBorder(1, ...).


def tabs_viewport(height, toolbar):
    return height-toolbar-(height//5 if toolbar==80 else 0)-2*TABS_BORDER


ASSERT_REASONS = {
    'Tabs log disagrees with logical DB': 'tabs_log_identity_mismatch',
    'Unexpected native scroll extent': 'tabs_scroll_extent_mismatch',
    'Unsettled native Tabs positioning': 'tabs_position_unsettled',
    'No fresh native Tabs positioning': 'tabs_position_timeout',
    'No native close-last positioning': 'close_last_position_timeout',
    'UI tab operation did not persist': 'tab_persistence_timeout',
    'Concurrent/released touch contact; stop keyboard trial': 'concurrent_touch',
    'Native log rotated/replaced; stop input': 'native_log_replaced',
    'Dialog/input transition or browser failure; leave to actor Home': 'native_interruption',
    'Existing web dialog; leave to actor Home': 'existing_web_dialog',
    'Legacy ADB payload exceeded': 'adb_payload_limit',
    'Active last tab was not positioned at bottom': 'tail_not_at_bottom',
    'Target tab is not fully visible': 'target_row_clipped',
    'Unexpected logical tab mutation': 'unexpected_tab_mutation',
    'Unexpected active tab mutation': 'unexpected_active_mutation',
    'Original tab order/URL changed': 'original_tabs_changed',
    'Original tab navigation changed': 'original_navigation_changed',
    'Original browser settings changed': 'original_settings_changed',
    'Original browser metadata changed': 'original_metadata_changed',
    'Unexpected logical ID allocation': 'logical_id_allocation_changed',
    'Original tabs/active selection not restored': 'original_active_not_restored',
    'Original navigation not restored': 'original_navigation_not_restored',
}


def failure_details(error):
    """Never serialize exception messages, transport bodies or private values."""
    if type(error) is AssertionError:
        reason = ASSERT_REASONS.get(error.args[0], 'unclassified_assertion') if (
            len(error.args) == 1 and type(error.args[0]) is str) else 'unclassified_assertion'
        return 'AssertionError', reason
    for kind, reason in ((subprocess.CalledProcessError, 'remote_command_failed'),
                         (subprocess.TimeoutExpired, 'transport_timeout'),
                         (TimeoutError, 'operation_timeout'),
                         (sqlite3.Error, 'sqlite_read_failed'),
                         (ValueError, 'invalid_encoded_evidence'),
                         (OSError, 'io_failed'), (RuntimeError, 'runtime_failed')):
        if isinstance(error, kind):
            return kind.__name__, reason
    return 'OtherError', 'unclassified_error'


def panel_geometry(command, profile):
    """Parse the actual NUL-delimited /proc cmdline, never a display-name guess."""
    args = command.split('\0')
    def one(name):
        values = [arg[len(name)+1:] for arg in args if arg.startswith(name+'=')]
        assert len(values) == 1, 'Missing/ambiguous native panel argument'
        return values[0]
    assert one('--pen-browser-mode') == 'native', 'Native mode required'
    assert not any(arg.split('=', 1)[0] in (
        '--pen-diagnostics', '--pen-diagnostic-capture', '--remote-debugging-port',
        '--remote-debugging-pipe') for arg in args), 'Ordinary non-CDP package required'
    dimensions = [one('--pen-panel-'+name) for name in ('width', 'height')]
    assert all(re.fullmatch('[1-9][0-9]{0,4}', value) for value in dimensions), 'Invalid panel dimensions'
    width, height = map(int, dimensions)
    assert (width, height) == profile.screen[:2], 'CLI panel differs from measured profile'
    toolbar = 80 if width < height else 44
    assert height > toolbar+80, 'Insufficient native Tabs viewport'
    return width, height, toolbar


def positioned(log, count, active, height, toolbar):
    rows = re.findall(r'Pen tabs positioned count=(\d+) active=(\d+) '
                      r'requested=(\d+) actual=(\d+) max=(\d+)(?=\s|$)', log)
    if not rows:
        return None
    # Transient/stale rows still fail closed. Do not accept a
    # different viewport or retry contradictory layout evidence implicitly.
    total, selected, requested, actual, maximum = map(int, rows[-1])
    assert (total, selected) == (count, active), 'Tabs log disagrees with logical DB'
    assert maximum == max(0, count*64+8-tabs_viewport(height, toolbar)), 'Unexpected native scroll extent'
    assert 0 <= actual <= maximum and requested == actual, 'Unsettled native Tabs positioning'
    return actual


def row_point(width, height, toolbar, count, index, offset, *, close=False):
    assert 0 <= index < count and 0 <= offset <= max(0, count*64+8-tabs_viewport(height, toolbar))
    top = toolbar+TABS_BORDER+8+index*64-offset
    # Do not hit a clipped row, toolbar, scrollbar or the webpage dismiss shield.
    bottom=height-(height//5 if width<height else 0)-TABS_BORDER
    assert toolbar+TABS_BORDER <= top and top+56 <= bottom, 'Target tab is not fully visible'
    left=0 if width<height else width-width//2
    return (width-TABS_BORDER-32 if close else left+TABS_BORDER+22, top+28)


def restore_edge(width, height, toolbar, count, index):
    """Only boundary offsets are reachable without ordinary drag telemetry."""
    maximum = max(0, count*64+8-tabs_viewport(height, toolbar))
    for edge, offset in (('bottom', maximum), ('top', 0)):
        try:
            row_point(width, height, toolbar, count, index, offset)
        except AssertionError:
            continue
        return edge
    return None


def read_state(path):
    """Ignore physical tab row IDs; navigation is joined to its logical owner."""
    with sqlite3.connect(Path(path).as_uri()+'?mode=ro', uri=True) as db:
        db.execute('PRAGMA query_only=ON')
        def rows(sql):
            return tuple(db.execute(sql).fetchall())
        state = dict(
            meta=rows('SELECT key,value FROM meta ORDER BY key'),
            profiles=rows('SELECT id,name,is_default FROM profiles ORDER BY id'),
            settings=rows('SELECT profile_id,key,value FROM profile_settings ORDER BY profile_id,key'),
            tabs=rows('SELECT profile_id,logical_id,position,url,active FROM tabs ORDER BY profile_id,position'),
            nav=rows('SELECT t.profile_id,t.logical_id,n.kind,n.position,n.url '
                     'FROM tab_navigation n JOIN tabs t ON t.id=n.tab_id '
                     'ORDER BY t.profile_id,t.logical_id,n.kind,n.position'),
            bookmarks=rows('SELECT profile_id,url,title,created_at FROM bookmarks ORDER BY profile_id,url'))
    value = dict(state['meta']).get('active_profile_id', '')
    assert re.fullmatch('[1-9][0-9]*', value), 'Persistent non-guest profile required'
    state['profile'] = int(value)
    tabs = current_tabs(state)
    assert tabs and len({row[1] for row in tabs}) == len(tabs), 'Invalid logical tab IDs'
    assert all(type(row[1]) is int and row[1] > 0 and row[4] in (0, 1) for row in tabs)
    assert [row[2] for row in tabs] == list(range(len(tabs))), 'Invalid logical tab order'
    assert sum(row[4] for row in tabs) == 1, 'Expected exactly one logical active tab'
    return state


def current_tabs(state):
    return [row for row in state['tabs'] if row[0] == state['profile']]


def active_id(state):
    return next(row[1] for row in current_tabs(state) if row[4])


def next_id(state):
    saved = {(p, k): v for p, k, v in state['settings']}.get((state['profile'], 'next_tab_id'))
    minimum = max(row[1] for row in current_tabs(state))+1
    assert saved is None or re.fullmatch('[1-9][0-9]*', saved), 'Invalid next logical ID'
    return max(minimum, int(saved)) if saved is not None else minimum


def assert_preserved(before, after, created, *, restored=False):
    """Do not put private rows or values into assertion messages/evidence."""
    assert before['profile'] == after['profile'], 'Active profile changed'
    for key in ('meta', 'profiles', 'bookmarks'):
        assert before[key] == after[key], 'Original browser metadata changed'
    profile = before['profile']
    def settings(state):
        return tuple(row for row in state['settings'] if row[:2] != (profile, 'next_tab_id'))
    assert settings(before) == settings(after), 'Original browser settings changed'
    expected = next_id(before)+len(created)
    actual = {(p, k): v for p, k, v in after['settings']}.get((profile, 'next_tab_id'))
    assert actual == str(expected) or (not created and actual is None), 'Unexpected logical ID allocation'
    originals = {(row[0], row[1]) for row in before['tabs']}
    def original_tabs(state):
        return tuple(row[:4] for row in state['tabs'] if row[:2] in originals)
    assert original_tabs(before) == original_tabs(after), 'Original tab order/URL changed'
    assert before['nav'] == tuple(row for row in after['nav'] if row[:2] in originals), \
        'Original tab navigation changed'
    assert tuple(row for row in before['tabs'] if row[0] != profile) == tuple(
        row for row in after['tabs'] if row[0] != profile), 'Inactive profile tabs changed'
    allowed = originals | {(profile, identifier) for identifier in created}
    assert all(row[:2] in allowed for row in after['tabs']), 'Unexpected logical tab appeared'
    if restored:
        assert before['tabs'] == after['tabs'], 'Original tabs/active selection not restored'
        assert before['nav'] == after['nav'], 'Original navigation not restored'


def run(adb, shell, read, profile, touch, runtime, work, remote, renderer, output,
        *, target_total=10, timeout=8):
    """Use only after the actor's content-bound ordinary-package launch gate.

    Errors stop input immediately, including during restoration. The enclosing
    actor must take Home; never cancel a user's beforeunload or force DB cleanup.
    DB active count is NOT independent WebContents-count telemetry.
    """
    result = dict(status='failed', target_total=target_total, added=0, closed=0,
                  taps=0, drags=0, peak_total=0, restored=False,
                  webcontents_count_verified=False)
    destination = Path(output)/'tabs-evidence.json'
    q = shlex.quote
    transport = shell
    stage = 'preflight'

    @contextmanager
    def phase(name):
        nonlocal stage
        previous = stage
        stage = previous+'.'+name
        try:
            yield
        except Exception:
            raise
        else:
            stage = previous

    def shell(command):
        assert len(('sh -c '+q(command)).encode())+512 <= 4096, 'Legacy ADB payload exceeded'
        return transport(command)
    try:
        assert type(target_total) is int and target_total in (10, 12), 'Target must be 10 or 12'
        assert 0 < timeout <= 30
        assert profile.serial in ('MEA2300009007113', '7G12000010905426'), 'Only measured Y02/Y07 admitted'
        assert touch.startswith('/dev/input/by-path/'), 'Actor-validated seat required'
        tool = q(remote+'/touch')+' '+q(touch)
        with phase('owner'):
            owner = KeyboardOwner(shell, read, runtime, work, tool, renderer)
            owner.check()
        with phase('panel_geometry'):
            assert shell(owner.code()+'uname -m') == 'aarch64', 'Native AArch64 required'
            command = bytes.fromhex(shell(owner.code()+'od -An -tx1 -v /proc/'+owner.browser+'/cmdline')).decode()
            width, height, toolbar = panel_geometry(command, profile)
        points = chrome_points(width, height, toolbar)
        log = read(work+'/chromium.log')
        # An already open dialog is also a stop, even if it predates this helper.
        dialogs = re.findall(r'Pen web dialog (open|closed) id=(\d+)', log)
        assert not dialogs or dialogs[-1][0] == 'closed', 'Existing web dialog; leave to actor Home'
        cursor = len(log)

        def guard():
            nonlocal log
            with phase('owner_guard'):
                owner.check()
            with phase('log_guard'):
                current = read(work+'/chromium.log')
                assert current.startswith(log), 'Native log rotated/replaced; stop input'
                fresh = current[cursor:]
                assert not re.search(r'Pen (?:web dialog open|keyboard open|capture consent opened|renderer stopped|session save failed)', fresh), \
                    'Dialog/input transition or browser failure; leave to actor Home'
                log = current

        def snapshot():
            guard()
            # SQLite backup takes a coherent read transaction even with a live
            # WAL. Only the disposable backup is written, never the user DB.
            backup = remote+'/tabs-readback.sqlite3'
            try:
                with phase('db_backup'):
                    shell(owner.code()+'umask 077\nsqlite3 -readonly '+q(work+'/chromium/browser.sqlite3')+
                          ' '+q('.backup '+backup))
                with tempfile.TemporaryDirectory(prefix='installed-tabs-') as temporary:
                    path = Path(temporary)/'browser.sqlite3'
                    with phase('db_pull'):
                        adb('pull', backup, path)
                    with phase('db_read'):
                        value = read_state(path)
                guard()
                return value
            finally:
                shell('rm -f '+q(backup))

        with phase('initial_snapshot'):
            before = snapshot()
        initial = current_tabs(before)
        identifiers = [row[1] for row in initial]
        original_active = active_id(before)
        additions = max(0, target_total-len(initial))
        assert additions <= 10, 'Target requires more than ten additions; no input attempted'
        result.update(initial_total=len(initial), peak_total=len(initial))
        target = identifiers.index(original_active)
        edge = restore_edge(width, height, toolbar, len(initial), target)
        maximum = max(0, len(initial)*64+8-tabs_viewport(height, toolbar))
        restore_drags = math.ceil(maximum/(tabs_viewport(height, toolbar)-64))+2 if edge == 'top' else 0
        # Ordinary Views drags do not emit positioning logs. Refuse before
        # opening Tabs or changing active state if restoration needs such logs.
        if edge is None or restore_drags > 64:
            result.update(status='pending', reason='original_active_not_edge_visible'
                          if edge is None else 'restore_drag_budget_exceeded')
            return result
        created = []
        state = before

        def wait(test, label):
            deadline = time.monotonic()+timeout
            while time.monotonic() < deadline:
                guard()
                value = test()
                if value is not None:
                    return value
                time.sleep(.1)
            raise AssertionError(label)

        def tap(point):
            guard()
            physical = raw_point(*point, *profile.screen, profile.crop)
            # Reuse the complete on-device owner/contact guard immediately at
            # each tap, not just in a separate host-side preflight RPC.
            for script in keyboard_batch_scripts(owner, [physical]):
                shell(script)
            result['taps'] += 1
            guard()

        def drag(start, end):
            guard()
            a = raw_point(*start, *profile.screen, profile.crop)
            b = raw_point(*end, *profile.screen, profile.crop)
            reply = json.loads(shell(owner.code()+tool+' swipe-guarded '+q(work+'/input-enabled')+
                ' '+q(work+'/browser-ready')+' '+q(owner.session)+f' {a[0]} {a[1]} {b[0]} {b[1]} 16 450'))
            assert reply.get('guarded_swipe_status') == 0, 'Guarded native drag failed'
            result['drags'] += 1
            guard()
            time.sleep(.25)

        def tabs():
            with phase('tabs_open'):
                mark = len(log)
                with phase('tap'):
                    tap(points['buttons'][2])
                with phase('positioned'):
                    return wait(lambda: positioned(log[mark:], len(current_tabs(state)), active_id(state), height, toolbar),
                                'No fresh native Tabs positioning')

        def persisted(ids, selected):
            def check():
                value = snapshot()
                rows = current_tabs(value)
                actual = [row[1] for row in rows]
                # Asynchronous persistence may still show the previous state.
                old = [row[1] for row in current_tabs(state)]
                assert actual in (old, ids), 'Unexpected logical tab mutation'
                if actual != ids or active_id(value) != selected:
                    assert active_id(value) in (active_id(state), selected), 'Unexpected active tab mutation'
                    return None
                assert_preserved(before, value, created)
                return value
            return wait(check, 'UI tab operation did not persist')

        stage = 'create_tabs'
        for _ in range(additions):
            tabs()
            identifier = next_id(before)+len(created)
            created.append(identifier)
            with phase('new_tap'):
                tap(points['buttons'][3])
            with phase('persisted'):
                state = persisted(identifiers+[identifier], identifier)
            identifiers.append(identifier)
            result['added'] += 1
            result['peak_total'] = len(identifiers)
        assert len(identifiers) >= target_total, 'Required total not reached'

        # Closing the active tail keeps Tabs open and positions the next active
        # tail at max. Every X is derived from a fresh native positioning log.
        stage = 'close_tabs'
        offset = tabs()
        for identifier in reversed(created):
            assert identifiers[-1] == identifier and active_id(state) == identifier
            maximum = max(0, len(identifiers)*64+8-tabs_viewport(height, toolbar))
            assert offset == maximum, 'Active last tab was not positioned at bottom'
            mark = len(log)
            with phase('close_last_tap'):
                tap(row_point(width, height, toolbar, len(identifiers), len(identifiers)-1, offset, close=True))
            identifiers.pop()
            with phase('persisted'):
                state = persisted(identifiers, identifiers[-1])
            with phase('positioned'):
                offset = wait(lambda: positioned(log[mark:], len(identifiers), identifiers[-1], height, toolbar),
                              'No native close-last positioning')
            result['closed'] += 1

        stage = 'restore_active'
        try:
            point = row_point(width, height, toolbar, len(identifiers), target, offset)
        except AssertionError:
            assert edge == 'top', 'Preflight restoration boundary changed'
            # Saturate the real list to its top, not an assumed zero after open.
            for _ in range(restore_drags):
                drag((width-64, toolbar+TABS_BORDER+32), (width-64, height-TABS_BORDER-32))
            point = row_point(width, height, toolbar, len(identifiers), target, 0)
        with phase('select_tap'):
            tap(point)
        with phase('persisted'):
            state = persisted(identifiers, original_active)
        # Reopening independently confirms the selected logical ID and count.
        tabs()
        tap(points['buttons'][2])
        stage = 'final_verification'
        state = snapshot()
        assert_preserved(before, state, created, restored=True)
        guard()
        result.update(status='passed', restored=True, final_total=len(identifiers), logical_active_count=1)
        return result
    except Exception as error:
        error_type, assert_reason = failure_details(error)
        result.update(failure_stage=stage, error_type=error_type, assert_reason=assert_reason)
        # No raw transport exception, cmdline, database row or user text escapes
        # into the outer actor's str(error) result. No more UI input on failure.
        raise RuntimeError('Installed Tabs check stopped; actor Home cleanup required') from None
    finally:
        destination.write_text(json.dumps(result, indent=2)+'\n')
        destination.chmod(0o600)
