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
"""Own only the selected pen's diagnostic route across USB suspend/reconnect."""
import re
import shlex
import time
from urllib.error import URLError

from collect_gpu_scope import process_identity

LOCAL = 'tcp:19381'
REMOTE = 'tcp:9222'
SERIALS = ('MEB0400008900794', 'MEA2300009007113')


def socket_facts(shell, browser):
    """Only local DevTools listener state and namespaces, not site connections."""
    assert type(browser) is int and 1 < browser <= 2147483647
    root = '/proc/'+str(browser)
    def namespace(name):
        name=shlex.quote(name)
        value=shell('if test -e '+name+' || test -L '+name+'; then readlink '+name+'; else printf "unavailable\\n"; fi')
        # Some stock kernels have no CONFIG_NET_NS. This is optional socket
        # diagnosis, never an ownership/foreground or GPU-health authority.
        if value == 'unavailable':return None
        assert re.fullmatch(r'net:\[[0-9]+\]',value)
        return value
    browser_namespace = namespace(root+'/ns/net')
    observer = namespace('/proc/self/ns/net')
    command = ('for p in '+root+'/net/tcp '+root+'/net/tcp6; do\n'
        'if test -r "$p"; then awk \'NR>1 && $2 ~ /:2406$/ {print $2,$4}\' "$p"; fi\ndone')
    listeners = shell(command).splitlines()
    assert all(re.fullmatch(r'[0-9A-F]{8,32}:2406 [0-9A-F]{2}', line) for line in listeners)
    return dict(browser_namespace=browser_namespace, observer_namespace=observer, local_9222=listeners)


def wait_endpoint(read, reconnect, target, url, seconds=15):
    """Read-only GET retries while USB/DevTools settle; never retry PM or JS."""
    deadline = time.monotonic()+seconds
    record = dict(errors=[], reconnects=[], verified=False)
    while time.monotonic() < deadline:
        try:
            pages = [row for row in read() if row['type'] == 'page']
        except (ConnectionError, OSError, URLError) as error:
            record['errors'].append(type(error).__name__)
            record['reconnects'].append(reconnect())
            time.sleep(.25)
            continue
        assert len(pages) == 1 and pages[0]['id'] == target and pages[0]['url'] == url, \
            'Post-PM target changed; transport recovery must not navigate'
        record['verified'] = True
        return record
    error = AssertionError('Retained DevTools endpoint did not return after USB reconnect')
    error.transport_observation = record
    raise error


def check_processes(shell, runtime, before):
    """Authenticate the old actors before reconnecting, without maps sampling."""
    assert runtime.startswith('/userdisk/') and '..' not in runtime.split('/')
    result = {}
    for role in ('browser', 'gpu', 'weston'):
        rows = [row for row in before['processes'] if row['role'] == role]
        assert len(rows) == 1
        row = rows[0]
        assert type(row['pid']) is int and 1 < row['pid'] <= 2147483647
        assert re.fullmatch('[1-9][0-9]*', row['birth'])
        source = '/proc/'+str(row['pid'])
        first = process_identity(shell('cat '+source+'/stat'))
        assert first['birth'] == row['birth'] and first['state'] not in ('Z', 'X', 'T', 't'), role+' not retained/live'
        executable = runtime+('/weston' if role == 'weston' else '/pen_browser')
        assert shell('readlink '+shlex.quote(source+'/exe')) == executable, role+' executable changed'
        after = process_identity(shell('cat '+source+'/stat'))
        assert after['birth'] == first['birth'] and after['state'] not in ('Z', 'X', 'T', 't')
        result[role] = dict(pid=row['pid'], birth=row['birth'], executable=executable)
    return dict(verified=True, processes=result, maps_verified=False)


def routes(adb):
    rows = []
    for line in adb('forward', '--list').splitlines():
        if not line.strip():
            continue
        parts = line.split()
        assert len(parts) == 3 and all(re.fullmatch(r'[A-Za-z0-9_:./-]+', part) for part in parts), \
            'Malformed ADB forward list'
        rows.append(tuple(parts))
    matches = [row for row in rows if row[1] == LOCAL]
    assert len(matches) <= 1, 'Ambiguous diagnostic route'
    return matches


def ensure_forward(adb, serial):
    assert serial in SERIALS, 'Measured PM pen only'
    before = routes(adb)
    expected = (serial, LOCAL, REMOTE)
    assert not before or before == [expected], 'Preserve another diagnostic forward'
    if not before:
        # Reconnect only the transport. Never navigate/reload or restart a GPU.
        adb('forward', '--no-rebind', LOCAL, REMOTE)
    assert routes(adb) == [expected], 'Diagnostic forward was not restored'
    return dict(serial=serial, local=LOCAL, remote=REMOTE, created=not before,
                browser_mutated=False, verified=True)


def remove_forward(adb, serial):
    assert serial in SERIALS
    before = routes(adb)
    expected = (serial, LOCAL, REMOTE)
    assert not before or before == [expected], 'Preserve a replaced diagnostic forward'
    if before:
        adb('forward', '--remove', LOCAL)
    assert not routes(adb), 'Diagnostic forward remains'
    return dict(serial=serial, removed=bool(before), already_absent=not before, verified=True)
