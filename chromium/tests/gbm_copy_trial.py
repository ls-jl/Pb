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
"""Finite offscreen GBM/RGA test on measured pens, without app/DRM changes."""
import argparse
import hashlib
import json
from pathlib import Path
import secrets
import shlex
import subprocess
import sys
import time

from copy_worker_trial import idle_rga
from native_process_sample import stat_identity
from ordinary_package_trial import new_kernel_diagnostics
from remote_shell import checked_shell
from retained_gpu_trial import RetainedGpuTrial
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from visibility_copy_policy import verify_candidate as verify_worker

PROJECT = Path(__file__).resolve().parents[2]


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def summarize(raw, allocator='gbm-linear', probe_kind='gbm'):
    assert allocator in ('gbm-linear', 'cached-gem', 'dma-heap')
    assert probe_kind in ('gbm', 'visibility')
    prefix = 'gbm' if probe_kind == 'gbm' else 'visibility'
    messages = [json.loads(line) for line in raw.splitlines() if line.startswith('{"kind":')]
    assert len(messages) == 17 and messages[-1] == dict(kind=prefix+'_worker_complete', patterns=16,
        source_unchanged=True, worker_exit_confirmed=True, drm_commit=False, hardware_browser_accepted=False,
        target_allocator=allocator)
    assert type(messages[-1]['patterns']) is int
    assert all(type(messages[-1][key]) is bool for key in
               ('source_unchanged', 'worker_exit_confirmed', 'drm_commit', 'hardware_browser_accepted'))
    rows = messages[:-1]
    sizes = ((64, 64), (960, 266), (266, 960), (568, 1210))
    for i, row in enumerate(rows):
        assert row['kind'] == prefix+'_worker_pattern' and type(row['sequence']) is int and row['sequence'] == i + 1
        assert row['target_allocator'] == allocator
        assert (row['width'], row['height']) == sizes[i // 4]
        assert type(row['transparent']) is bool and row['transparent'] == bool(i % 2)
        assert all(row[key] is True for key in ('linear', 'target_equal', 'worker_mali_absent'))
        for key in ('source_pitch', 'target_pitch'):
            assert type(row[key]) is int and row[key] >= row['width'] * 4 and row[key] % 4 == 0
        timings = ('target_map_sync_verify_ns',) if probe_kind == 'gbm' else ('target_verify_ns',)
        for key in ('copy_ipc_ns', 'target_alpha_scan_ns', *timings):
            assert type(row[key]) is int and 0 < row[key] < 2_000_000_000
        if probe_kind == 'gbm':
            assert row['target_alpha_scan_ns'] <= row['target_map_sync_verify_ns']
        else:
            assert row['read_lease_ended'] is True
    return rows


def verify_probe(path):
    manifest = json.loads((path / 'manifest.json').read_text())
    assert manifest['kind'] == 'gbm_copy_probe' and manifest['production_runtime_modified'] is False
    assert manifest['hardware_browser_accepted'] is False
    assert set(manifest['outputs']) == {'probe', 'visibility-probe'}
    for name, sha in manifest['inputs'].items():
        assert digest(Path(name)) == sha, 'Stale probe input'
    for name, sha in manifest['outputs'].items():
        assert digest(path / name) == sha
    required = ('chromium/tests/pen-gbm-copy-probe.c', 'chromium/platform/pen-copy-client.c',
                'chromium/platform/pen-cached-gem.c', 'scripts/build_chromium_gbm_copy_probe.py')
    assert all(str(PROJECT / name) in manifest['inputs'] for name in required)
    command = manifest['compile_command']
    assert command[0] in manifest['inputs'] and command[-5:-1] == [
        '-fuse-ld=lld-18', str(PROJECT / required[0]), '-lgbm', '-o']
    flags = command[1:-5]
    assert '--target=aarch64-linux-gnu' in flags and '-O2' in flags
    fingerprint = hashlib.sha256(json.dumps(dict(inputs=manifest['inputs'], flags=flags), sort_keys=True).encode()).hexdigest()
    assert manifest['input_fingerprint'] == fingerprint and path.name == 'gbm-copy-probe-' + fingerprint[:16]
    assert manifest['visibility_compile_command'][:-5] == command[:-5]
    assert manifest['visibility_compile_command'][-5:-1] == [
        '-fuse-ld=lld-18', str(PROJECT / 'chromium/tests/pen-visibility-gem-probe.c'), '-lgbm', '-o']
    reference = manifest['uapi_reference']
    assert reference['revision'] == 'acdf68dc443a7c9a68be769abc6cf4d85617f283'
    assert reference['running_kernel_accepted'] is False
    assert reference['checked'] == ['GEM_CREATE', 'GEM_MAP_OFFSET', 'CACHABLE', 'DMA32']
    for name, sha in reference['evidence'].items():
        relative = Path(name)
        assert not relative.is_absolute() and '..' not in relative.parts
        assert digest(path / relative) == sha
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial', required=True, choices=('7G12000010905426', 'MEB0400008900794'))
    parser.add_argument('--probe', required=True, type=Path)
    parser.add_argument('--worker', required=True, type=Path)
    parser.add_argument('--runtime', required=True, type=Path)
    parser.add_argument('--ownership', type=Path)
    parser.add_argument('--target-allocator', choices=('gbm-linear', 'cached-gem', 'dma-heap'), default='gbm-linear')
    parser.add_argument('--probe-kind', choices=('gbm', 'visibility'), default='gbm')
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    assert args.target_allocator in (('gbm-linear', 'cached-gem') if args.probe_kind == 'gbm' else ('cached-gem', 'dma-heap'))
    probe = verify_probe(args.probe)
    worker = verify_worker(args.worker)
    subprocess.run([sys.executable, str(PROJECT / 'chromium/verify_runtime.py'),
                    str(args.runtime), '--read-only'], check=True)
    q = shlex.quote

    def adb(*command, timeout=40):
        return subprocess.check_output(['adb', '-s', args.serial, *map(str, command)], text=True,
            stdin=subprocess.DEVNULL, timeout=timeout).replace('\r', '')

    def shell(command, timeout=40):
        return checked_shell(command, lambda wrapped: adb('shell', wrapped, timeout=timeout)).strip()

    def read(path):
        return shell('cat ' + q(path) + ' 2>/dev/null || true')

    assert shell('uname -m') == 'aarch64' and shell('uname -r') == '5.10.160'
    boot = read('/proc/sys/kernel/random/boot_id')
    miniapp = shell('pidof miniapp')
    assert miniapp.isdecimal()
    birth = stat_identity(read('/proc/' + miniapp + '/stat'))['birth']
    cfg = json.loads(read('/etc/miniapp/resources/cfg.json'))['screen']
    expected = (568, 1210, 180) if args.serial == '7G12000010905426' else (960, 266, 270)
    assert tuple(cfg[key] for key in ('width', 'height', 'direction')) == expected
    assert not shell('pidof probe pen-vis-copy pen_browser weston browser-supervisor wpe-drm-minimal WPEWebProcess WPENetworkProcess || true')
    assert '--kill-after' in shell('/bin/timeout --help')
    if args.serial == 'MEB0400008900794':
        assert args.ownership, 'Explicit retained-module ownership required on Orange'
    gpu = RetainedGpuTrial(shell, args.serial, args.ownership, 'existing-device-only')
    before_kernel = shell('dmesg')
    before_state = read('/sys/kernel/debug/dri/0/state')
    before_clients = read('/sys/kernel/debug/dri/0/clients')
    taint, crash = read('/proc/sys/kernel/tainted'), read('/tmp/app_crash_count')

    def rga_idle():
        return idle_rga(read('/proc/rkrga/mm_session'), read('/proc/rkrga/request_manager'))

    rga_idle()
    remote = '/tmp/pen-gbm-copy-' + secrets.token_hex(8)
    args.output.mkdir(parents=True, mode=0o700, exist_ok=False)
    receipt = dict(kind='offscreen_gbm_worker_trial', serial=args.serial, boot=boot,
        outcome='preparing', restored=False, browser_installed=False, drm_commit_requested=False,
        target_allocator=args.target_allocator, probe_kind=args.probe_kind,
        hardware_browser_accepted=False, public_delivery_accepted=False,
        probe_manifest_sha256=digest(args.probe / 'manifest.json'),
        worker_manifest_sha256=digest(args.worker / 'manifest.json'),
        runtime_manifest_sha256=digest(args.runtime / 'runtime-manifest.json'),
        collector_inputs={str(p.relative_to(PROJECT)): digest(p) for p in
            (Path(__file__), PROJECT / 'chromium/tests/retained_gpu_trial.py',
             PROJECT / 'chromium/tests/remote_shell.py', PROJECT / 'chromium/tests/native_process_sample.py',
             PROJECT / 'chromium/tests/ordinary_package_trial.py', PROJECT / 'chromium/tests/copy_worker_trial.py',
             PROJECT / 'chromium/visibility_copy_policy.py')})
    payload = {'probe': (args.probe / 'probe', probe['outputs']['probe'])}
    if args.probe_kind == 'visibility':
        payload = {'probe': (args.probe / 'visibility-probe', probe['outputs']['visibility-probe'])}
    for name in ('root/libexec/pen-vis-copy', 'root/libexec/visibility/librga.so.2'):
        payload[name] = (args.worker / name, worker['outputs'][name])
    for name in ('lib/libdrm.so.2', 'lib/libgcc_s.so.1', 'gpu/mali/lib/libgbm.so.1', 'gpu/mali/lib/libmali.so.1'):
        destination = 'root/' + name if name.startswith('lib/') else name
        payload[destination] = (args.runtime / name, digest(args.runtime / name))
    receipt['payload'] = {name: sha for name, (_, sha) in payload.items()}
    created = False
    try:
        shell('mkdir -m 700 ' + q(remote))
        created = True
        for name, (path, sha) in payload.items():
            target = remote + '/' + name
            shell('mkdir -p -m 700 ' + q(str(Path(target).parent)))
            adb('push', path, target)
            assert shell('sha256sum ' + q(target)).split()[0] == sha
            shell('chmod ' + ('700' if name in ('probe', 'root/libexec/pen-vis-copy') else '600') + ' ' + q(target))
        trials = []
        for number in range(3):
            command = ('env -i PATH=/usr/bin:/bin LANG=C LD_LIBRARY_PATH=' +
                q(remote + '/gpu/mali/lib:' + remote + '/root/lib') +
                ' /bin/timeout -k 2s 25s ' + q(remote + '/probe') + ' ' + q(remote + '/root') +
                (' --cached-gem' if args.probe_kind == 'gbm' and args.target_allocator == 'cached-gem' else ''))
            try:
                raw = shell(command, timeout=35)
            except subprocess.CalledProcessError as error:
                (args.output / ('trial-' + str(number) + '.log')).write_text(error.output or '')
                raise
            path = args.output / ('trial-' + str(number) + '.log')
            path.write_text(raw + '\n')
            trials.append(dict(rows=summarize(raw, args.target_allocator, args.probe_kind), log_sha256=digest(path)))
        receipt.update(outcome='verified-offscreen-patterns', trials=trials)
    except BaseException as error:
        receipt.update(outcome='failed', error=type(error).__name__ + ': ' + str(error)[:256])
        raise
    finally:
        try:
            deadline = time.monotonic() + 10
            while True:
                owned = [pid for pid in shell('pidof probe pen-vis-copy || true').split()
                    if shell('readlink /proc/' + pid + '/exe 2>/dev/null || true').startswith(remote + '/')]
                if not owned:
                    break
                assert time.monotonic() < deadline, 'Owned process remains; preserve files, do not kill by name'
                time.sleep(.2)
            assert shell('pidof miniapp') == miniapp
            identity = stat_identity(read('/proc/' + miniapp + '/stat'))
            assert identity['birth'] == birth and identity['state'] not in ('T', 't', 'Z')
            assert read('/proc/sys/kernel/random/boot_id') == boot
            assert read('/proc/sys/kernel/tainted') == taint and read('/tmp/app_crash_count') == crash
            assert read('/sys/kernel/debug/dri/0/state') == before_state, 'Foreign DRM state changed'
            assert read('/sys/kernel/debug/dri/0/clients') == before_clients, 'DRM clients changed'
            for _ in range(30):
                if gpu.idle() == ('suspended', '0'):
                    break
                time.sleep(.2)
            assert gpu.idle() == ('suspended', '0')
            receipt['gpu'] = gpu.verify_after()
            receipt['rga_after'] = rga_idle()
            receipt['new_kernel_diagnostics'] = new_kernel_diagnostics(before_kernel, shell('dmesg'))
            assert not receipt['new_kernel_diagnostics']
            if created:
                shell('rm -r -- ' + q(remote))
            receipt.update(restored=True, owned_processes_stopped=True, drm_state_unchanged=True,
                           miniapp_pid=int(miniapp), miniapp_birth=birth, taint_after=taint)
        finally:
            (args.output / 'receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps({key: receipt[key] for key in ('outcome', 'serial', 'restored')}, indent=2))


if __name__ == '__main__':
    main()
