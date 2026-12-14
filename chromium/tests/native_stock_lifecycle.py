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
"""Physical display and Home cycles through the real native stock-GPU owner.

This observes unload/rebind across framework visibility, not bound-driver system
suspend or fatal recovery. It never signals, loads or removes a kernel module.
"""
import copy
from contextlib import nullcontext
import json
import os
import re
import shlex
import time
from pathlib import Path

from native_y07_ime_home_checks import orderly_home_receipt
from ordinary_lifecycle_trial import parse_start_reply

APP = '8001237796221269'
POWER = '/sys/class/backlight/backlight/bl_power'
KEY = '/dev/input/by-path/rk805-pwrkey'
PROCESS_QUERY = '''pids=$(pidof pen_browser weston browser-supervisor pen-gpu-owner pen-gpu-probe pen-vis-copy pen-alpha-reader)
status=$?
case "$status" in
0) [ -n "$pids" ] || exit 71;;
1) [ -z "$pids" ] || exit 72;;
*) exit 73;;
esac
printf 'PEN_STOCK_LIFECYCLE_PIDS=%s\\n' "$pids"'''


def processes(shell):
    value = shell(PROCESS_QUERY).strip()
    prefix = 'PEN_STOCK_LIFECYCLE_PIDS='
    assert value.startswith(prefix), 'Incomplete lifecycle process observation'
    pids = value[len(prefix):].split()
    assert all(pid.isdecimal() and int(pid) > 1 for pid in pids) and len(pids) == len(set(pids))
    return pids


def run_checks(shell, work, current, evidence, *, guard, tool, profile, home,
               wait_ready, check, output, power_rounds, home_rounds,
               activity=None,clock=time.monotonic, sleep=time.sleep):
    assert profile in ('x7-landscape', 'y02'), 'Only measured stock-owned power paths'
    assert type(power_rounds) is int and 0 <= power_rounds <= 3
    assert type(home_rounds) is int and 0 <= home_rounds <= 10 and power_rounds + home_rounds > 0
    assert re.fullmatch('[0-9]{16}', home) and home != APP
    assert tool.startswith('/userdisk/pen-rotation-') and tool.endswith('/display-key')
    assert current['mode'] == 'native' and re.fullmatch('[0-9a-f]{32}', current['session'])
    q = shlex.quote
    result = evidence.setdefault('native_stock_lifecycle', dict(kind='native-stock-lifecycle-v1',
        completed=False, power_cycles=[], home_cycles=[], power_keys=[], test_agent_signals=0,
        direct_module_operations=0, bound_driver_system_suspend_accepted=False,
        fatal_recovery_accepted=False, sessions=[current['session']]))
    output = Path(output)

    def save():
        path = output/'native-stock-lifecycle.tmp'
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, 'w') as stream:
            json.dump(result, stream, indent=2); stream.flush(); os.fsync(stream.fileno())
        path.replace(output/'native-stock-lifecycle.json')

    def power():
        return shell('cat '+POWER).strip()

    def key(asleep):
        result['power_keys'].append(dict(target=4 if asleep else 0, state='requesting'))
        save()
        reply = json.loads(shell(q(tool)+' '+q(KEY)+' '+q(POWER)+(' --sleep' if asleep else '')))
        assert type(reply.get('key_events')) is int and reply['key_events'] in (0, 2)
        if reply['key_events']:
            assert reply.get('released') is True and reply.get('asleep' if asleep else 'awake') is True
        else:
            assert reply.get('already_asleep' if asleep else 'already_awake') is True
        assert power() == ('4' if asleep else '0'), 'Physical display transition not observed'
        result['power_keys'][-1].update(state='observed', reply=reply)
        save()

    def terminal(record, before_log):
        deadline = clock()+15
        while True:
            remaining = processes(shell)
            observed = shell('cat '+q(work+'/browser-session')).strip()
            if observed != record['before_session']:
                record.update(unexpected_session=observed, power_at_replacement=power(),
                              replacement_pids=remaining)
                save()
                raise AssertionError('Framework started a new session before the release observation; not proof of an old-owner leak')
            if not remaining:
                break
            assert clock() < deadline, 'Native ownership not released within observation window; do not force removal'
            sleep(.1)
        after_log = shell('cat '+q(work+'/chromium.log'))
        assert after_log.startswith(before_log), 'Lifecycle replaced the old session log before its exit'
        record['exit'] = orderly_home_receipt(after_log, record['before_session'])
        assert shell('cat '+q(work+'/browser-session')).strip() == record['before_session'], 'Unexpected background restart'
        guard.capture_terminal()
        record['terminal'] = copy.deepcopy(guard.receipt['terminal'])
        record['released_at'] = clock()
        path = output/(record['label']+'-exit.log')
        with path.open('x', encoding='utf-8') as stream:
            stream.write(after_log)
        path.chmod(0o600)
        save()

    def await_next(record, label):
        # For a wake, this callback only observes natural onShow. No CLI start,
        # retry, signal, JS navigation or private visibility override is allowed.
        seconds = wait_ready('native', record['before_session'])
        assert current['session'] != record['before_session'] and current['session'] not in result['sessions'], 'Stale lifecycle session'
        check('native', seconds, label)
        record.update(after_session=current['session'], ready_seconds=seconds, verified=True)
        result['sessions'].append(current['session'])
        save()

    save()
    problem = None
    try:
        assert power() == '0' and processes(shell), 'Lifecycle must begin with a live awake browser'
        for index in range(1, power_rounds+1):
            record = dict(label='power-'+str(index), before_session=current['session'], started_at=clock(),
                          verified=False, off_samples=[], wake_trigger='physical-key/native-onShow')
            result['power_cycles'].append(record); save()
            before_log = shell('cat '+q(work+'/chromium.log'))
            first_key=len(result['power_keys'])
            with activity(record) if activity else nullcontext():
                try:
                    key(True)
                    terminal(record, before_log)
                    for _ in range(3):
                        sleep(1)
                        sample = dict(at=clock(), power=power(), pids=processes(shell), resources=guard.snapshot())
                        record['off_samples'].append(sample); save()
                        assert sample['power'] == '4', 'Display woke before the diagnostic wake key'
                        assert not sample['pids'] and sample['resources'] == guard.before, 'Off-screen resource return changed'
                        assert shell('cat '+q(work+'/browser-session')).strip() == record['before_session'], 'Browser restarted while asleep'
                    key(False)
                finally:
                    record['expected_power_presses']=sum(row.get('reply',{}).get('key_events',0)//2
                        for row in result['power_keys'][first_key:])
            await_next(record, 'power-wake-'+str(index))
        for index in range(1, home_rounds+1):
            record = dict(label='home-'+str(index), before_session=current['session'], started_at=clock(),
                          verified=False, restart_trigger='explicit-launcher/frame')
            result['home_cycles'].append(record); save()
            before_log = shell('cat '+q(work+'/chromium.log'))
            assert parse_start_reply(shell('miniapp_cli start '+q(home)+' index'))['ret'] == 0, 'Framework rejected Home'
            terminal(record, before_log)
            sleep(.5)
            assert not processes(shell) and guard.snapshot() == guard.before, 'Home followed by residual GPU/browser work'
            assert parse_start_reply(shell('miniapp_cli start '+APP+' browser'))['ret'] == 0, 'Framework rejected launcher'
            assert not processes(shell), 'Launcher automatically started a browser'
            assert parse_start_reply(shell('miniapp_cli start '+APP+' frame'))['ret'] == 0, 'Framework rejected frame'
            await_next(record, 'home-restart-'+str(index))
        result['completed'] = True
    except BaseException as error:
        problem = error; result['error'] = str(error)
        raise
    finally:
        try:
            if power_rounds:
                key(False)  # Also restore after a lost sleep reply or failed observation.
        except BaseException as error:
            result['restore_error'] = str(error)
            if problem is None:
                result['completed'] = False
                raise
        finally:
            save()
    return result
