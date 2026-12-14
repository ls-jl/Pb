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
"""Run one owned build stage with a free-space guard and durable status."""
import argparse
import json
import os
import shutil
import signal
import subprocess
import time
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument('--reserve-gb', type=int, required=True)
parser.add_argument('--cwd', required=True)
parser.add_argument('--log', required=True)
parser.add_argument('--status', required=True)
parser.add_argument('command', nargs=argparse.REMAINDER)
args = parser.parse_args()
command = args.command[1:] if args.command[:1] == ['--'] else args.command
if not command or args.reserve_gb < 0:
    parser.error('A command and nonnegative disk reserve are required')
status = Path(args.status)
status.parent.mkdir(parents=True, exist_ok=True)
Path(args.log).parent.mkdir(parents=True, exist_ok=True)
start = time.monotonic()
child = None
reason = None


def signal_owned_group(sig):
    if child is not None:
        # Ninja jobs may use separate process groups within the owned session.
        groups = {child.pid}
        for entry in Path('/proc').iterdir():
            if not entry.name.isdecimal():
                continue
            try:
                pid = int(entry.name)
                if os.getsid(pid) == child.pid:
                    groups.add(os.getpgid(pid))
            except (ProcessLookupError, PermissionError):
                continue
        for group in groups:
            try:
                os.killpg(group, sig)
            except ProcessLookupError:
                pass


def publish(state, code=None):
    temporary = status.with_suffix('.tmp')
    payload = dict(state=state, command=command, cwd=args.cwd, reason=reason,
                   exit_code=code, elapsed_seconds=round(time.monotonic()-start, 1),
                   free_bytes=shutil.disk_usage(args.cwd).free,
                   pid=child.pid if child else None)
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w') as stream:
        json.dump(payload, stream, indent=2)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, status)


def stop(sig, frame):
    global reason
    reason = f'signal:{sig}'
    if child and child.poll() is None:
        signal_owned_group(signal.SIGTERM)


signal.signal(signal.SIGINT, stop)
signal.signal(signal.SIGTERM, stop)
minimum = args.reserve_gb * 1024**3
if shutil.disk_usage(args.cwd).free < minimum:
    reason = 'insufficient_space_before_start'
    publish('not_started', 75)
    raise SystemExit(75)
with open(args.log, 'ab', buffering=0) as log:
    log.write(('\n[stage start] ' + time.strftime('%Y-%m-%d %H:%M:%S%z') + '\n').encode())
    child = subprocess.Popen(command, cwd=args.cwd, stdout=log,
                             stderr=subprocess.STDOUT, start_new_session=True)
    publish('running')
    last_report = start
    stop_started = None
    while child.poll() is None:
        if not reason and shutil.disk_usage(args.cwd).free < minimum:
            reason = 'free_space_guard'
            signal_owned_group(signal.SIGTERM)
        if reason:
            if stop_started is None:
                stop_started = time.monotonic()
            elif time.monotonic() - stop_started > 20:
                signal_owned_group(signal.SIGKILL)
        if time.monotonic() - last_report > 60:
            publish('stopping' if reason else 'running')
            last_report = time.monotonic()
        time.sleep(2)
    code = child.wait()
    signal_owned_group(signal.SIGTERM)
    time.sleep(0.1)
    signal_owned_group(signal.SIGKILL)
    log.write(f'[stage end] exit_code={code} reason={reason}\n'.encode())
publish('completed' if code == 0 and not reason else 'failed', code)
raise SystemExit(75 if reason else (code if code >= 0 else 128-code))
