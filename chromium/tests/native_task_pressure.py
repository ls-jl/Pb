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
"""Bounded read-only proc diagnostics; never a performance acceptance window."""
import hashlib
import json
from pathlib import Path
import re
import shlex
import subprocess

ROLES = {'browser', 'renderer', 'gpu', 'weston'}
COUNTS = {'state', 'ticks', 'minor_faults', 'major_faults'}


def integer(value, low=0, high=2**64-1):
    assert type(value) is int and low <= value <= high, 'Invalid task-pressure counter'
    return value


def check_owners(owners):
    assert type(owners) is list and 1 <= len(owners) <= 4
    assert len({o['role'] for o in owners}) == len({o['pid'] for o in owners}) == len(owners)
    for owner in owners:
        assert set(owner) == {'role', 'pid', 'birth'} and owner['role'] in ROLES
        integer(owner['pid'], 2, 2**31-1)
        assert type(owner['birth']) is str and re.fullmatch('[1-9][0-9]*', owner['birth'])
        assert int(owner['birth']) < 2**64


def command(probe, duration_ms, period_ms, session_file, session, runtime, owners):
    assert re.fullmatch(r'/userdisk/pen-[A-Za-z0-9_.-]+/task-pressure', probe)
    assert re.fullmatch('[0-9a-f]{32}', session)
    for path in (session_file, runtime):
        assert path.startswith('/userdisk/') and not any(p in ('.', '..', '') for p in path.split('/')[1:])
        assert not any(c in path for c in '\0\n\r')
    integer(duration_ms, 1000, 60000); integer(period_ms, 100, 1000)
    assert duration_ms % period_ms == 0 and duration_ms // period_ms <= 600
    check_owners(owners)
    args = [probe, duration_ms, period_ms, session_file, session, runtime, 'owners']
    for owner in owners:
        args.extend((owner['role'], owner['pid'], owner['birth']))
    return '/bin/timeout -s TERM -k 3 ' + str(duration_ms//1000+5) + ' ' + ' '.join(shlex.quote(str(v)) for v in args)


def decode(raw):
    assert type(raw) is str and len(raw.encode('utf-8')) <= 4*1024*1024
    def unique(pairs):
        result = {}
        for key, value in pairs:
            assert key not in result, 'Duplicate task-pressure field'
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=unique)


def validate(value, session, owners, duration_ms, period_ms):
    assert set(value) == {'version', 'complete', 'reason', 'clock', 'period_ms', 'duration_ms',
        'started_ns', 'finished_ns', 'observer_cpu_ns', 'storage_bytes', 'skipped_deadlines',
        'clock_ticks', 'session', 'owners', 'tasks', 'samples'}
    assert type(value['version']) is int and value['version'] == 2
    assert type(value['complete']) is bool
    assert value['reason'] in ('duration_complete', 'cancelled', 'clock_failed', 'session_changed', 'owner_changed_or_stopped')
    assert value['complete'] == (value['reason'] == 'duration_complete')
    assert value['clock'] == 'CLOCK_MONOTONIC' and value['session'] == session
    assert re.fullmatch('[0-9a-f]{32}', session)
    check_owners(owners); assert value['owners'] == owners
    integer(duration_ms, 1000, 60000); integer(period_ms, 100, 1000)
    assert duration_ms % period_ms == 0 and duration_ms // period_ms <= 600
    for key, expected in (('duration_ms', duration_ms), ('period_ms', period_ms)):
        assert type(value[key]) is int and value[key] == expected
    start = integer(value['started_ns'], 1); end = integer(value['finished_ns'], start)
    if value['complete']: assert end - start >= duration_ms*1_000_000
    integer(value['observer_cpu_ns']); integer(value['storage_bytes'], 1, 4*1024*1024)
    integer(value['skipped_deadlines']); integer(value['clock_ticks'], 1, 1000000)
    tasks = value['tasks']; assert type(tasks) is list and len(owners) <= len(tasks) <= 12
    seen = set(); mains = set()
    for task in tasks:
        assert set(task) == {'owner', 'tid', 'birth', 'kind'}
        index = integer(task['owner'], 0, len(owners)-1); integer(task['tid'], 2, 2**31-1)
        assert task['tid'] not in seen; seen.add(task['tid'])
        assert type(task['birth']) is str and re.fullmatch('[1-9][0-9]*', task['birth']) and int(task['birth']) < 2**64
        assert task['kind'] in ('main', 'Compositor', 'VizCompositorTh')
        if task['kind'] == 'main':
            assert task['tid'] == owners[index]['pid'] and task['birth'] == owners[index]['birth']
            assert index not in mains; mains.add(index)
        else: assert task['tid'] != owners[index]['pid']
    assert mains == set(range(len(owners)))
    rows = value['samples']; assert type(rows) is list and len(rows) <= duration_ms//period_ms
    previous_end = start; previous = {}; known = {}
    def counts(row, identity):
        assert set(row) == COUNTS and row['state'] in ('R', 'S', 'D', 'I', 'W', 'P')
        for name in COUNTS - {'state'}:
            integer(row[name]); key = (identity, name)
            assert row[name] >= previous.get(key, 0), 'Task counter went backwards'
            previous[key] = row[name]
    for row in rows:
        assert set(row) == {'begin_ns', 'end_ns', 'owners', 'tasks', 'memory_kb', 'vm_counters', 'memory_psi_us'}
        begin = integer(row['begin_ns'], previous_end); previous_end = integer(row['end_ns'], begin, end)
        assert type(row['owners']) is list and len(row['owners']) == len(owners)
        assert type(row['tasks']) is list and len(row['tasks']) == len(tasks)
        for i, data in enumerate(row['owners']): counts(data, ('process', i))
        for i, data in enumerate(row['tasks']):
            if data is None:
                assert tasks[i]['kind'] != 'main'
                continue
            assert set(data) == {'counts', 'sched', 'wchan'}
            counts(data['counts'], ('task', i))
            if data['sched'] is not None:
                assert type(data['sched']) is list and len(data['sched']) == 3
                for index, number in enumerate(data['sched']):
                    integer(number); key = ('sched', i, index)
                    assert number >= previous.get(key, 0); previous[key] = number
            assert data['wchan'] is None or (type(data['wchan']) is str and re.fullmatch('[A-Za-z0-9_]{1,95}', data['wchan']))
        for name, size in (('memory_kb', 2), ('vm_counters', 3), ('memory_psi_us', 2)):
            data = row[name]
            if data is None: continue
            assert type(data) is list and len(data) == size
            for index, number in enumerate(data):
                integer(number)
                if name != 'memory_kb':
                    key = (name, index); assert number >= known.get(key, 0); known[key] = number
    if value['complete']: assert rows, 'No usable task-pressure observations'
    return dict(complete=value['complete'], reason=value['reason'], samples=len(rows),
        observer_cpu_ns=value['observer_cpu_ns'], elapsed_ns=end-start,
        collection_ns=sum(row['end_ns']-row['begin_ns'] for row in rows),
        max_collection_ns=max((row['end_ns']-row['begin_ns'] for row in rows), default=None),
        skipped_deadlines=value['skipped_deadlines'], performance_accepted=False,
        limits=['Non-atomic read-only proc samples, not causal stacks or exclusive GPU utilization.',
            'Only initially selected main/compositor threads; other and later-created threads remain unobserved.',
            'Absent counters remain null; zero wchan/scheduler wait does not prove no blocking.',
            'Collection CPU excludes result serialization and transport; diagnostic observer effects remain possible.'])


def build_probe(project, output):
    source = Path(project)/'tools/diagnostics/pen_task_pressure.c'
    binary = Path(output)/'task-pressure'
    assert not binary.exists() and not binary.is_symlink()
    digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
    before = digest(source)
    args = ['clang-18', '--target=aarch64-linux-gnu', '--sysroot=/srv/Pb-build/sdk/debian12-arm64',
        '-fuse-ld=lld-18', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror', str(source), '-o', str(binary)]
    subprocess.run(args, check=True, timeout=60)
    subprocess.run(['node', str(Path(project)/'scripts/verify_elf_abi.mjs'), str(binary)], check=True, timeout=30)
    assert digest(source) == before
    return binary, dict(source_sha256=before, binary_sha256=digest(binary), adapter_sha256=digest(__file__),
        command=args, read_only=True, ptrace=False, performance_accepted=False)
