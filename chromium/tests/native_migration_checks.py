"""Read-only metadata checks around the real integration app's first import.

User names, titles and URLs stay in memory and are never emitted in receipts.
"""
import hashlib
import re
import shlex
import time

from miniapp_rotation_trial import raw_point
from collect_gpu_scope import classify

QUERIES = {
    'profiles': 'SELECT id,hex(name),is_default,created_at,last_used_at FROM profiles ORDER BY id',
    'settings': 'SELECT profile_id,hex(key),hex(value) FROM profile_settings ORDER BY profile_id,key',
    'tabs': 'SELECT profile_id,logical_id,position,hex(url),hex(title),active FROM tabs ORDER BY profile_id,position',
    'navigation': 'SELECT t.profile_id,t.logical_id,n.kind,n.position,hex(n.url) FROM tab_navigation n JOIN tabs t ON t.id=n.tab_id ORDER BY t.profile_id,t.logical_id,n.kind,n.position',
    'history': 'SELECT id,profile_id,hex(url),hex(title),visited_at FROM visits ORDER BY id',
    'bookmarks': 'SELECT id,profile_id,hex(url),hex(title),created_at FROM bookmarks ORDER BY id',
    'meta': "SELECT hex(key),hex(value) FROM meta WHERE key!='engine' ORDER BY key",
}


def snapshot(database, shell):
    result = {}
    for name, query in QUERIES.items():
        raw = shell('sqlite3 -readonly -batch ' + shlex.quote(database) + ' ' + shlex.quote(query) + '; echo DB_STATUS:$?')
        lines = raw.strip().splitlines()
        assert lines and lines[-1] == 'DB_STATUS:0', 'Read-only metadata query failed: ' + name
        result[name] = [tuple(line.split('|')) for line in lines[:-1]]
    return result


def source_hashes(database, shell):
    result = {}
    for suffix in ('', '-wal'):
        path = shlex.quote(database + suffix)
        raw = shell('if [ -f ' + path + ' ]; then sha256sum ' + path + '; else echo absent; fi').strip()
        result[suffix or 'database'] = raw.split()[0]
    assert result['database'] != 'absent', 'WPE source missing; this is not an import trial'
    return result


def run_migration_ui(endpoint, round_number, fixture_url, shell, inject, work, source, before, evidence, capture):
    from cdp_client import Client, get_json
    deadline = time.monotonic() + 15
    ready = False
    while time.monotonic() < deadline:
        pages = [item for item in get_json(endpoint + '/json/list') if item['type'] == 'page']
        if len(pages) == 1 and pages[0]['url'] == fixture_url:
            client = Client(pages[0]['webSocketDebuggerUrl'])
            try:
                ready = client.call('Runtime.evaluate', {'expression': "document.readyState==='complete'", 'returnByValue': True})['result'].get('value')
            finally:
                client.close()
            if ready and shell('cat ' + shlex.quote(work + '/input-enabled')).strip() == '1':
                break
        time.sleep(.1)
    assert ready, 'Explicit local fixture did not become the sole active page'
    assert shell('cat ' + shlex.quote(work + '/input-enabled')).strip() == '1', 'Host input permission did not return'
    command = shell("tr '\\000' '\\n' < /proc/$(pidof browser-supervisor)/cmdline")
    assert fixture_url in command.splitlines(), 'Migration must use an explicit local startup URL'
    browser_args = None
    roles = []
    for pid in shell('pidof pen_browser').split():
        assert pid.isdecimal()
        arguments = shell("tr '\\000' '\\n' < /proc/" + pid + '/cmdline').splitlines()
        role = classify(' '.join(arguments), shell('readlink /proc/' + pid + '/exe').strip())
        roles.append({'pid': int(pid), 'role': role})
        if role == 'browser':
            assert browser_args is None, 'Multiple browser processes during migration'
            browser_args = arguments
    assert browser_args and fixture_url in browser_args
    imported = '--pen-import-wpe-db=' + source in browser_args
    assert imported == (round_number == 0), 'First-use import handoff was missing or repeated'
    loaded = re.findall(r'Pen session loaded profile=(\d+) tabs=(\d+)', shell('cat ' + shlex.quote(work + '/chromium.log')))
    assert loaded, 'No native restored-session receipt'
    profile, count = map(int, loaded[-1])
    expected = [row for row in before['tabs'] if int(row[0]) == profile]
    assert count == len(expected) and count > 1, 'Native session lost imported tabs'
    x, y = raw_point(760, 22, 960, 266, 270, (113, 378, 0, 960))
    inject(f'tap {x} {y}')
    time.sleep(.3)
    positioned = re.findall(r'Pen tabs positioned count=(\d+) active=(\d+)', shell('cat ' + shlex.quote(work + '/chromium.log')))
    assert positioned and int(positioned[-1][0]) == count, 'Actual Tabs menu did not contain restored rows'
    active = next(int(row[1]) for row in expected if row[-1] == '1')
    assert int(positioned[-1][1]) == active, 'Tabs menu selected the wrong restored logical ID'
    capture('import-tabs-' + str(round_number))
    inject(f'tap {x} {y}')
    evidence.setdefault('migration_ui', []).append({'round': round_number, 'profile': profile,
        'tabs': count, 'active_logical_id': active, 'explicit_local_page': True, 'actual_tabs_menu': True,
        'import_argument_present': imported, 'process_roles': roles})


def audit_import(before, after, fixture_url):
    for name in ('profiles', 'settings', 'bookmarks'):
        assert before[name] == after[name], 'Imported metadata changed unexpectedly: ' + name
    session_key='session_profile_mode'.encode().hex().upper()
    new_meta=list(after['meta'])
    if not any(row[0]==session_key for row in before['meta']):
        additions=[row for row in new_meta if row[0]==session_key]
        if additions:
            assert additions==[(session_key,'persistent'.encode().hex().upper())],'New normal session did not select persistent mode'
            new_meta=[row for row in new_meta if row[0]!=session_key]
    assert before['meta']==new_meta,'Imported metadata changed unexpectedly: meta'
    assert set(before['history']).issubset(after['history']), 'Original history rows lost or changed'
    assert len(before['tabs']) == len(after['tabs']), 'Imported tab count changed'
    old = {(row[0], row[1]): row for row in before['tabs']}
    new = {(row[0], row[1]): row for row in after['tabs']}
    assert old.keys() == new.keys(), 'Imported logical tab IDs changed'
    active_profile = next(bytes.fromhex(row[1]).decode() for row in before['meta']
        if bytes.fromhex(row[0]).decode() == 'active_profile_id')
    for key, row in old.items():
        if row[-1] == '0' or row[0] != active_profile:
            assert new[key] == row, 'Inactive tab metadata changed'
            assert [nav for nav in before['navigation'] if nav[:2] == key] == [nav for nav in after['navigation'] if nav[:2] == key], 'Inactive navigation stack changed'
        else:
            assert new[key][:3] == row[:3] and new[key][-1] == '1', 'Active tab/order changed'
            assert bytes.fromhex(new[key][3]).decode() == fixture_url, 'Active tab did not commit the local test page'
            prior = [nav[4] for nav in before['navigation'] if nav[:2] == key and nav[2] == '0']
            current = [nav[4] for nav in after['navigation'] if nav[:2] == key and nav[2] == '0']
            assert current[:len(prior)] == prior, 'Original active back stack lost'
    return {'profiles': len(before['profiles']), 'tabs': len(before['tabs']),
        'source_history_retained': len(before['history']), 'bookmarks': len(before['bookmarks']),
        'settings_retained': len(before['settings']), 'inactive_stacks_equal': True,
        'active_back_stack_retained': True, 'metadata_digest': hashlib.sha256(repr(before).encode()).hexdigest()}
