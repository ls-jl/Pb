#!/usr/bin/env python3
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Bounded read-only MiniApp residency census; never trim, signal or attach."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import time

from native_host_resources import sample_host
from native_process_sample import stat_identity
from remote_shell import checked_shell

PACKAGE = '/userdisk/secondary/miniapp/data/mini_app/pkg/8001237796221269'
SERIALS = ('7G12000010905426', 'MEB0400008900794')


def system_memory(raw):
    values = {}
    for line in raw.splitlines():
        match = re.fullmatch(r'(MemTotal|MemAvailable|SwapTotal|SwapFree):\s+([0-9]+) kB', line)
        if match:
            assert match[1] not in values, 'Duplicate system memory counter'
            values[match[1]] = int(match[2])
    assert len(values) == 4 and values['MemTotal'] > 0, 'Incomplete system memory observation'
    assert values['MemAvailable'] <= values['MemTotal'] and values['SwapFree'] <= values['SwapTotal']
    return values


def drm_driver(shell, node):
    match = re.fullmatch(r'/dev/dri/(card[0-9]+|renderD[0-9]+)', node)
    assert match, 'Only observed DRM nodes may be resolved'
    path = '/sys/class/drm/' + match[1] + '/device/uevent'
    raw = shell('if test -r ' + path + '; then cat ' + path + '; else echo unavailable; fi')
    values = re.findall(r'^DRIVER=([A-Za-z0-9_.-]{1,64})$', raw, re.M)
    assert len(values) <= 1, 'Ambiguous DRM driver'
    return values[0] if values else None


def collect(shell, count, interval):
    assert type(count) is int and 1 <= count <= 5
    assert 1 <= interval <= 10
    assert shell('uname -m') == 'aarch64', 'Dictionary-pen ARM64 only'
    pid = shell('pidof miniapp')
    assert pid.isdecimal() and int(pid) > 1, 'One live MiniApp required'
    identity = stat_identity(shell('cat /proc/' + pid + '/stat'))
    assert identity['state'] not in ('T', 't', 'Z', 'X')
    boot = shell('cat /proc/sys/kernel/random/boot_id')
    taint = shell('cat /proc/sys/kernel/tainted')
    modules = shell("grep -E '^(bifrost_kbase|x7_gpu_dt_enable) ' /proc/modules || true")

    def idle():
        assert not shell('pidof pen_browser weston browser-supervisor pen-vis-copy || true'), 'Browser must already be stopped'
        assert shell('cat /sys/devices/platform/ff320000.gpu/power/runtime_status') == 'suspended'
        assert shell('cat /sys/devices/platform/ff320000.gpu/utilisation') == '0'

    idle()
    result = {'kind':'read_only_host_residency', 'pid':pid, 'birth':identity['birth'],
        'boot_id':boot, 'taint_before':taint, 'samples':[], 'outcome':'sampling',
        'no_device_writes_signals_attach_or_cache_operations':True, 'drm_drivers':{}}
    started = time.monotonic()
    for index in range(count):
        idle()
        sample = sample_host(shell, pid, identity['birth'], PACKAGE, residency=True)
        sample.update(index=index, at=time.monotonic() - started,
                      system_kib=system_memory(shell('cat /proc/meminfo')))
        result['samples'].append(sample)
        if index + 1 < count: time.sleep(interval)
    for node in sorted({node for sample in result['samples'] for node in sample['residency']['device_nodes']}):
        if re.fullmatch(r'/dev/dri/(card[0-9]+|renderD[0-9]+)', node):
            result['drm_drivers'][node] = drm_driver(shell, node)
    idle()
    assert shell('pidof miniapp') == pid
    assert shell('cat /proc/sys/kernel/random/boot_id') == boot
    assert shell('cat /proc/sys/kernel/tainted') == taint
    assert shell("grep -E '^(bifrost_kbase|x7_gpu_dt_enable) ' /proc/modules || true") == modules
    assert stat_identity(shell('cat /proc/' + pid + '/stat'))['birth'] == identity['birth']
    result.update(outcome='observed_not_allocator_attributed', host_and_module_identity_preserved=True,
                  elapsed_seconds=time.monotonic() - started)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial', choices=SERIALS, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--samples', type=int, choices=range(1, 6), default=3)
    parser.add_argument('--interval', type=int, choices=range(1, 11), default=2)
    args = parser.parse_args()
    args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
    sources = tuple(Path(__file__).with_name(name) for name in
        ('host_residency_trial.py', 'native_host_resources.py', 'native_process_sample.py', 'remote_shell.py'))
    def source_hashes():
        return {path.name:hashlib.sha256(path.read_bytes()).hexdigest() for path in sources}
    inputs = source_hashes()

    def shell(command):
        return checked_shell(command, lambda wrapped:subprocess.check_output(
            ['adb', '-s', args.serial, 'shell', wrapped], text=True,
            stdin=subprocess.DEVNULL, timeout=20)).strip()

    evidence = {'serial':args.serial, 'outcome':'failed', 'device_mutated':False}
    try:
        evidence.update(collect(shell, args.samples, args.interval))
    except BaseException as error:
        evidence['error_type'] = type(error).__name__
        raise
    finally:
        evidence['source_hashes'] = inputs
        evidence['source_inputs_unchanged'] = source_hashes() == inputs
        if not evidence['source_inputs_unchanged']:
            evidence.update(outcome='failed', error_type='SourceChanged')
        path = args.output / 'receipt.json'
        with path.open('x') as stream:
            path.chmod(0o600)
            json.dump(evidence, stream, indent=2)
            stream.write('\n')
        assert evidence['source_inputs_unchanged'], 'Collector sources changed during observation'
    print(json.dumps({'serial':args.serial, 'outcome':evidence['outcome'],
        'pss_swap_kib':[row['host_memory_kb']['Pss'] + row['host_memory_kb']['SwapPss'] for row in evidence['samples']]}))


if __name__ == '__main__': main()
