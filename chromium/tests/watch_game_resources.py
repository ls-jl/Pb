#!/usr/bin/env python3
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
"""Read-only, explicit-device CPU/PSS observer for a manually operated game.

No CDP, input injection, page/body capture, GC, process termination or device
files. Private bounded host records remain independent of automatic uploads.
"""
import argparse
import base64
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import signal
import struct
import subprocess
import time

from native_process_sample import sample_processes
from remote_shell import checked_shell

APP = '/userdisk/secondary/miniapp/data/mini_app/pkg/8001237796221269'
MAX_LOG = 16 * 1024 * 1024


def cpu_rates(current, previous, clock_ticks, elapsed):
    """One-core percentage: 100 means one core, not the whole SoC."""
    result = {}
    if not previous or elapsed <= 0 or elapsed > 30 or clock_ticks <= 0:
        return result
    for pid, row in current.items():
        old = previous.get(pid)
        if not old or old['birth'] != row['birth'] or row['ticks'] < old['ticks']:
            continue
        result[pid] = 100 * (row['ticks'] - old['ticks']) / clock_ticks / elapsed
    return result


def clock_from_auxv(raw):
    if not raw or len(raw) % 16:
        raise ValueError('Malformed AArch64 auxv')
    ticks = [value for kind, value in struct.iter_unpack('<QQ', raw) if kind == 17]
    if len(ticks) != 1 or not 1 <= ticks[0] <= 1000000:
        raise ValueError('Missing AT_CLKTCK; do not guess CPU denominator')
    return ticks[0]


def atomic_json(path, value):
    temporary = path.with_name(path.name + '.tmp')
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'w') as stream:
        json.dump(value, stream, ensure_ascii=True, separators=(',', ':'))
        stream.write('\n')
    os.replace(temporary, path)


def append(path, value):
    if path.exists() and path.stat().st_size >= MAX_LOG:
        os.replace(path, path.with_suffix('.previous.jsonl'))
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'w') as stream:
        stream.write(json.dumps(value, separators=(',', ':')) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial', required=True,
                        choices=['MEB0400008900794', 'MEA2300009007113', '7G12000010905426'])
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--interval', default=5., type=float)
    args = parser.parse_args()
    if not 3 <= args.interval <= 60:
        parser.error('Use a 3..60 second interval')
    os.umask(0o077)
    args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
    running = True

    def stop(*_):
        nonlocal running
        running = False

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)

    def adb(*command, binary=False):
        return subprocess.check_output(['adb', '-s', args.serial, *command],
            stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            text=not binary, timeout=10)

    def shell(command):
        return checked_shell(command, lambda wrapped: adb('shell', wrapped)).replace('\r', '').strip()

    if shell('uname -m') != 'aarch64':
        raise ValueError('Refuse non-AArch64 observer target')
    # These firmwares do not all implement adbd's exec-out service. Use bounded
    # ASCII framing, not a PTY binary read that can translate LF bytes.
    encoded = shell('base64 /proc/self/auxv')
    if len(encoded) > 16384:
        raise ValueError('Unbounded auxv response')
    ticks = clock_from_auxv(base64.b64decode(''.join(encoded.split()), validate=True))
    online = shell('cat /sys/devices/system/cpu/online')
    cores = 0
    for group in online.split(','):
        if not re.fullmatch(r'[0-9]+(?:-[0-9]+)?', group):
            raise ValueError('Malformed online CPU list')
        bounds = list(map(int, group.split('-')))
        cores += bounds[-1] - bounds[0] + 1
    if not 1 <= cores <= 256:
        raise ValueError('Invalid core count')
    meta = dict(schema=1, device=args.serial, started=datetime.now(timezone.utc).isoformat(),
                interval_seconds=args.interval, clock_ticks=ticks, online_cores=cores,
                read_only=True, kills_processes=False, samples_bodies=False,
                cpu_units='100_percent_is_one_core', memory_units='KiB',
                memory_total='sum_Pss_and_sum_SwapPss_separately_never_sum_Rss')
    atomic_json(args.output / 'observer.json', meta)
    previous = None
    samples = 0
    peak_pss = peak_resident_swap = peak_cpu = 0
    minimum_available = None
    first_active = False
    absent_since = None
    last_state = None
    while running and not (args.output / 'stop').exists():
        begin = time.monotonic()
        state = 'waiting_for_browser'
        try:
            roots = shell('for p in $(pidof pen_browser browser-supervisor weston); do '
                          'readlink /proc/$p/exe || true; done').splitlines()
            roots = {str(Path(path).parent) for path in roots
                     if re.fullmatch(re.escape(APP) + r'/[ab]/assets/browser-runtime/(pen_browser|browser-supervisor|weston)', path)}
            if len(roots) > 1:
                raise ValueError('Concurrent app runtime slots; refuse mixed totals')
            if roots:
                absent_since = None
                sample = sample_processes(shell, roots.pop())
                elapsed = sample['at'] - previous['at'] if previous else 0
                rates = cpu_rates(sample['processes'], previous['processes'] if previous else None,
                                  ticks, elapsed)
                for pid, row in sample['processes'].items():
                    row['cpu_one_core_percent'] = rates.get(pid)
                aggregate = sum(rates.values()) if rates else None
                sample.update(utc=datetime.now(timezone.utc).isoformat(),
                    cpu_one_core_percent=aggregate,
                    cpu_machine_percent=aggregate / cores if aggregate is not None else None,
                    cpu_delta_complete=len(rates) == len(sample['processes']))
                samples += 1
                peak_pss = max(peak_pss, sample['pss_kb'])
                peak_resident_swap = max(peak_resident_swap, sample['pss_kb'] + sample['swap_pss_kb'])
                peak_cpu = max(peak_cpu, aggregate or 0)
                available = sample['system']['MemAvailable']
                minimum_available = available if minimum_available is None else min(minimum_available, available)
                state = 'critical_memory' if available < 64 * 1024 else 'warning_memory' if available < 96 * 1024 else 'observing'
                sample['state'] = state
                append(args.output / 'samples.jsonl', sample)
                atomic_json(args.output / 'latest.json', sample)
                previous = sample
                first_active = True
            else:
                previous = None
                if first_active:
                    absent_since = absent_since or time.monotonic()
                    state = 'browser_exited' if time.monotonic() - absent_since >= 15 else 'awaiting_restart'
                    if state == 'browser_exited':
                        running = False
        except (subprocess.SubprocessError, OSError, AssertionError, ValueError) as error:
            # Never turn an incomplete process census into zero memory/CPU.
            previous = None
            state = 'sample_unavailable'
            append(args.output / 'events.jsonl', dict(utc=datetime.now(timezone.utc).isoformat(),
                state=state, reason=type(error).__name__))
        summary = dict(state=state, utc=datetime.now(timezone.utc).isoformat(), samples=samples,
            peak_pss_kb=peak_pss, peak_pss_plus_swap_pss_kb=peak_resident_swap,
            peak_cpu_one_core_percent=peak_cpu, minimum_mem_available_kb=minimum_available,
            output=str(args.output), observer_pid=os.getpid())
        atomic_json(args.output / 'status.json', summary)
        if state != last_state:
            print(json.dumps(summary), flush=True)
            last_state = state
        time.sleep(max(0, args.interval - (time.monotonic() - begin)))
    meta['finished'] = datetime.now(timezone.utc).isoformat()
    atomic_json(args.output / 'observer.json', meta)


if __name__ == '__main__':
    main()
