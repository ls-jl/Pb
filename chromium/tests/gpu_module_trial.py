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
"""Explicit, bounded owned helper trials on an authorized AArch64 pen.

Never loads Mali, changes DT, forces removal or alters MiniApp. The explicit
bootstrap mode may prepare/return rail and clocks; existing-guard does no power IO.
An incomplete cleanup is reported, never relabeled restored.
"""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shlex
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from remote_shell import checked_shell

SERIALS = ('MEA2300009007113', 'MEB0400008900794', '7G12000010905426')


def resolve_probe_backend(has_probe, owner_only=False, provider_experiment=False):
    if owner_only and not has_probe:
        raise ValueError('--owner-only requires --probe')
    if provider_experiment and not has_probe:
        raise ValueError('--provider-experiment requires --probe')
    if owner_only and provider_experiment:
        raise ValueError('owner-only and provider experiment are mutually exclusive')
    return ('provider' if provider_experiment else 'owner') if has_probe else None


def validate_bootstrap_parameters(values):
    try:
        numbers = {key: int(values[key]) for key in
                   ('probe_status', 'selector', 'opp_count', 'active_clocks', 'frequency_mhz', 'floor_uv')}
    except (KeyError, ValueError, TypeError) as error:
        raise ValueError('Malformed native bootstrap state') from error
    if (numbers['probe_status'] != 0 or not -1 <= numbers['selector'] <= 2147483647 or
            not 1 <= numbers['opp_count'] <= 32 or numbers['active_clocks'] != 4 or
            not 1 <= numbers['frequency_mhz'] <= 2147483647 or not 0 <= numbers['floor_uv'] <= 2147483647):
        raise ValueError('Native prepare-only bootstrap did not become ready')
    return numbers


def proc_birth(stat):
    fields = stat.rpartition(') ')[2].split()
    if len(fields) < 20 or not fields[19].isdigit():
        raise ValueError('Invalid process birth record')
    return fields[19]


def unexpected_taint(before, after):
    # Out-of-tree and unsigned-module admission are expected, never clear them.
    return (after & ~before) & ~((1 << 12) | (1 << 13))


def added_kernel_lines(before, after):
    old, new = before.splitlines(), after.splitlines()
    for overlap in range(min(len(old), len(new)), 0, -1):
        if old[-overlap:] == new[:overlap]:
            return new[overlap:]
    raise ValueError('Kernel log continuity lost; cannot certify new warnings')


def cleanup_complete(report, loaded):
    return (not loaded and not report['cleanup_errors'] and
            not report.get('unresolved_modules') and
            all(job['state'] == 'done' for job in report['jobs']) and
            (not report.get('directory_created') or report.get('temporary_directory_removed', False)))


def job_launch_command(command, stem):
    ready, temporary = shlex.quote(stem + '.ready'), shlex.quote(stem + '.ready.tmp')
    done, temp_done = shlex.quote(stem + '.done'), shlex.quote(stem + '.tmp')
    body = ('umask 077; trap "" HUP; printf "%s\\n" "$$" > ' + temporary +
            '; cat /proc/$$/stat >> ' + temporary + '; mv ' + temporary + ' ' + ready +
            '; ' + command + '; r=$?; printf "%s\\n" "$r" > ' + temp_done +
            '; mv ' + temp_done + ' ' + done)
    # Keep the ADB shell alive until the detached child has installed HUP handling.
    return ('umask 077; nohup setsid sh -c ' + shlex.quote(body) +
            ' < /dev/null > ' + shlex.quote(stem + '.log') + ' 2>&1 & p=$!; '
            'n=0; while test ! -f ' + ready + ' && test "$n" -lt 100; do '
            'sleep 0.02; n=$((n+1)); done; test -f ' + ready +
            ' || exit 1; printf "%s\\n" "$p"')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial', choices=SERIALS, required=True)
    parser.add_argument('--helper', type=Path, required=True)
    parser.add_argument('--probe', type=Path)
    parser.add_argument('--bootstrap-probe', type=Path)
    parser.add_argument('--layout-module', type=Path, help='Same-build platform ELF, inspected but not necessarily loaded')
    parser.add_argument('--build-receipt', type=Path)
    parser.add_argument('--platform', type=Path, help='Explicit guarded factory for a disabled, absent GPU device')
    parser.add_argument('--guard-existing', action='store_true', help='Guard/restore an enabled unbound stock device, no power probe')
    parser.add_argument('--platform-abi', type=Path)
    parser.add_argument('--owner-only', action='store_true',
                        help='Probe backing ownership without a virtual provider (default with --probe)')
    parser.add_argument('--provider-experiment', action='store_true',
                        help='Explicit unsafe-on-measured-stock diagnostic; never the default')
    parser.add_argument('--stock-module', type=Path, required=True)
    parser.add_argument('--kernel-exports', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.bootstrap_probe:
        if args.probe or args.owner_only or args.provider_experiment:
            parser.error('bootstrap is separate from readonly/provider helper probes')
        if not args.layout_module or not args.platform_abi or not args.build_receipt:
            parser.error('bootstrap requires layout-module, platform-abi and same-build receipt')
    elif args.guard_existing:
        if (not args.platform or not args.platform_abi or not args.build_receipt or args.layout_module or
                args.probe or args.owner_only or args.provider_experiment):
            parser.error('existing guard requires platform, ABI and same-build receipt, without a probe')
    elif args.layout_module or args.build_receipt:
        parser.error('layout-module/build-receipt are only used with bootstrap')
    if args.guard_existing and args.bootstrap_probe:
        parser.error('existing guard cannot run bootstrap/power probes')
    if ((args.platform and not args.platform_abi) or
            (args.platform_abi and not (args.platform or args.bootstrap_probe))):
        parser.error('--platform and --platform-abi must be paired, except bootstrap layout inspection')
    if args.platform and args.provider_experiment:
        parser.error('A guarded platform trial cannot select the provider experiment')
    try:
        backend = ('existing-guard' if args.guard_existing else 'bootstrap' if args.bootstrap_probe else
                   resolve_probe_backend(bool(args.probe), args.owner_only, args.provider_experiment))
    except ValueError as error:
        parser.error(str(error))
    args.owner_only = backend == 'owner'
    probe_name = 'pen_gpu_bootstrap' if args.bootstrap_probe else 'pen_gpu_probe'
    if args.bootstrap_probe:
        args.probe = args.bootstrap_probe
    from inspect_gpu_module import inspect, verify
    args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
    kernel_receipt = json.loads(args.kernel_exports.read_text())
    exports = kernel_receipt['exports']
    helper = verify(args.helper, args.stock_module, exports, 'helper')
    probe = verify(args.probe, args.stock_module, exports, 'bootstrap' if args.bootstrap_probe else 'probe', args.helper) if args.probe else None
    platform = verify(args.platform, args.stock_module, exports, 'platform') if args.platform else None
    layout = verify(args.layout_module, args.stock_module, exports, 'platform') if args.layout_module else platform
    if args.guard_existing and platform['metadata'].get('version') not in ('guarded-platform-3', 'guarded-platform-4'):
        raise ValueError('Enabled guard requires the current ownership/lease helper')
    abi = None
    if layout:
        from inspect_stock_platform_abi import validate_platform_abi
        abi = json.loads(args.platform_abi.read_text())
        validate_platform_abi(layout, abi, kernel_receipt)
    if args.bootstrap_probe or args.guard_existing:
        build = json.loads(args.build_receipt.read_text())
        feature = 'platform_helper' if args.guard_existing else 'bootstrap_probe'
        if (build.get('outcome') != 'linked-helper-candidate' or not build.get('inputs', {}).get(feature) or
                not all(build.get(key) is True for key in
                        ('source_unchanged', 'controller_patches_unchanged', 'toolchain_unchanged'))):
            raise ValueError('Guard/bootstrap trial requires a completed input-verified build')
        pairs = [('pen_gpu_power.ko', helper), ('pen_gpu_platform.ko', layout)]
        if args.bootstrap_probe: pairs.append(('pen_gpu_bootstrap.ko', probe))
        for name, item in pairs:
            if build.get('modules', {}).get(name, {}).get('sha256') != item['sha256']:
                raise ValueError('Trial files are not paired by the same build receipt: ' + name)
        if platform and platform['sha256'] != layout['sha256']:
            raise ValueError('Loaded factory must match the inspected layout module')
    token = secrets.token_hex(8)
    remote = '/tmp/pen-gpu-module-' + token
    report = dict(serial=args.serial, trial=token, helper=helper, probe=probe,
                  platform=platform,
                  probe_backend=backend,
                  browser_gpu_accepted=False, status='preflight', jobs=[], modules={}, cleanup_errors=[])
    created = False
    loaded = {}
    intentions = {}
    platform_inode = None

    def save():
        temp = args.output / 'receipt.tmp'
        fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, 'w') as stream: json.dump(report, stream, indent=2)
        os.replace(temp, args.output / 'receipt.json')

    def sh(command):
        return checked_shell(command, lambda wrapped: subprocess.check_output(
            ['adb', '-s', args.serial, 'shell', wrapped], text=True, timeout=20))

    def snapshot():
        miniapp = {}
        for pid in sh('pidof miniapp').split():
            if not pid.isdigit(): raise RuntimeError('Invalid MiniApp PID')
            miniapp[pid] = proc_birth(sh('cat /proc/' + pid + '/stat'))
        return dict(boot=sh('cat /proc/sys/kernel/random/boot_id').strip(),
                    taint=int(sh('cat /proc/sys/kernel/tainted').strip()),
                    miniapp=miniapp,
                    gpu_rail=sh('for d in /sys/class/regulator/regulator.*; do '
                        'if test -r "$d/name" && test "$(cat "$d/name")" = vdd_cpu_npu_gpu; then '
                        'cat "$d/num_users"; cat "$d/microvolts"; fi; done'),
                    provider_names=sh('for d in /sys/class/regulator/regulator.*; do '
                        'if test -r "$d/name"; then n=$(cat "$d/name"); case "$n" in pen-gpu-*) '
                        'printf "%s\\n" "$n";; esac; fi; done'),
                    platform_present=sh('if test -d /sys/bus/platform/devices/ff320000.gpu; '
                                        'then printf present; else printf absent; fi').strip(),
                    platform_inode=sh('if test -d /sys/bus/platform/devices/ff320000.gpu; then '
                        'stat -L -c %i /sys/bus/platform/devices/ff320000.gpu; fi').strip(),
                    platform_override=sh('if test -r /sys/bus/platform/devices/ff320000.gpu/driver_override; '
                        'then cat /sys/bus/platform/devices/ff320000.gpu/driver_override; fi').strip(),
                    dt_status=sh('base64 /sys/firmware/devicetree/base/gpu@ff320000/status').strip())

    def module_identity(name):
        found = sh('if test -d /sys/module/' + name + '; then printf present; else printf absent; fi').strip()
        if found == 'absent': return None
        raw = sh('base64 /sys/module/' + name + '/notes/.note.gnu.build-id')
        note = hashlib.sha256(base64.b64decode(''.join(raw.split()), validate=True)).hexdigest()
        return dict(note=note, inode=sh('stat -c %i /sys/module/' + name).strip(),
                    refs=int(sh('cat /sys/module/' + name + '/refcnt').strip()),
                    state=sh('cat /sys/module/' + name + '/initstate').strip())

    def refresh_job(job):
        stem = job['stem']
        text = sh('if test -f ' + stem + '.done; then cat ' + stem + '.done; else printf pending; fi').strip()
        if text == 'pending': return False
        if not re.fullmatch(r'[0-9]{1,3}', text) or int(text) > 255:
            raise RuntimeError('Invalid job completion')
        job.update(state='done', code=int(text), output=sh('cat ' + stem + '.log'))
        save()
        return True

    def operation(command, timeout=15):
        index = len(report['jobs'])
        stem = remote + '/job' + str(index)
        wrapped = job_launch_command(command, stem)
        job = dict(stem=stem, command=command, state='submitting')
        report['jobs'].append(job); save()
        pid = sh(wrapped).strip()
        if not pid.isdigit(): raise RuntimeError('Invalid trial job PID')
        job.update(pid=pid, state='running')
        child, stat = sh('cat ' + stem + '.ready').split('\n', 1)
        if not child.isdigit(): raise RuntimeError('Invalid detached child PID')
        job.update(pid=child, birth=proc_birth(stat))
        save()
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if refresh_job(job): return job['code']
            time.sleep(.1)
        job['state'] = 'timed_out'; save()
        raise RuntimeError('Kernel operation did not finish; do not restart or force-unload it')

    def unload(name):
        identity = module_identity(name)
        if identity is None:
            loaded.pop(name, None); return
        old = loaded[name]
        if identity['note'] != old['note'] or identity['inode'] != old['inode']:
            raise RuntimeError('Module identity changed; refusing removal')
        if identity['refs'] or identity['state'] != 'live':
            raise RuntimeError('Owned module still referenced or not live; never force removal')
        if name == 'pen_gpu_platform':
            if (not platform_inode or sh('stat -L -c %i /sys/bus/platform/devices/ff320000.gpu').strip() != platform_inode or
                    sh('cat /sys/bus/platform/devices/ff320000.gpu/driver_override').strip() != 'pen-gpu-hold-'+token):
                raise RuntimeError('Guarded platform identity/guard changed; refusing removal')
            sh('test ! -e /sys/bus/platform/devices/ff320000.gpu/driver')
        if operation('rmmod ' + name) or module_identity(name) is not None:
            raise RuntimeError('Normal module removal failed')
        loaded.pop(name, None)

    save()
    try:
        if sh('uname -m').strip() != 'aarch64' or sh('uname -r').strip() != '5.10.160':
            raise RuntimeError('Unsupported architecture/kernel')
        if sh('cat /proc/sys/kernel/modules_disabled').strip() != '0':
            raise RuntimeError('Module loading disabled, never bypass it')
        sh('command -v nohup; command -v setsid')
        stock = inspect(args.stock_module)
        resident = sh('base64 /sys/module/fake_keys/notes/.note.gnu.build-id')
        if hashlib.sha256(base64.b64decode(''.join(resident.split()), validate=True)).hexdigest() != stock['build_note_sha256']:
            raise RuntimeError('Resident stock scaffold does not match supplied file')
        for name in ('pen_gpu_power', 'pen_gpu_platform', 'pen_gpu_probe', 'pen_gpu_bootstrap'):
            if module_identity(name) is not None:
                raise RuntimeError('Pre-existing helper/probe is not owned by this trial')
        if abi:
            cmdline = sh('cat /proc/cmdline')
            slots = re.findall(r'(?:^|\s)androidboot.slot_suffix=(_[ab])(?:\s|$)', cmdline)
            if len(slots) != 1: raise RuntimeError('Ambiguous active boot slot')
            boot_hash = sh('sha256sum /dev/block/by-name/boot'+slots[0]).split()[0]
            if boot_hash != abi['stock_boot_sha256'] or sh('cat /proc/version').strip() != abi['kernel_version']:
                raise RuntimeError('Active stock boot/version differs from ABI evidence')
            report['platform_abi'] = dict(witness_sha256=hashlib.sha256(args.platform_abi.read_bytes()).hexdigest(),
                active_boot_sha256=boot_hash, image_sha256=abi['image_sha256'], full_kernel_abi_accepted=False)
        if args.platform and args.guard_existing:
            gate = sh('if test ! -d /sys/bus/platform/devices/ff320000.gpu; then printf gpu_platform_absent; '
                      'elif test -e /sys/bus/platform/devices/ff320000.gpu/driver; then printf gpu_driver_bound; '
                      'elif test -e /dev/mali0; then printf mali_node_already_present; else printf eligible; fi').strip()
            status = base64.b64decode(''.join(sh('base64 /sys/firmware/devicetree/base/gpu@ff320000/status').split()))
            if gate != 'eligible' or status not in (b'ok\0', b'okay\0'):
                raise RuntimeError('Enabled guard requires an existing enabled unbound GPU: '+gate)
        elif args.platform:
            gate = sh('if test -d /sys/bus/platform/devices/ff320000.gpu; then printf gpu_platform_exists; '
                      'elif test -e /dev/mali0; then printf mali_node_already_present; '
                      'else printf eligible; fi').strip()
            status = base64.b64decode(''.join(sh('base64 /sys/firmware/devicetree/base/gpu@ff320000/status').split()))
            if gate != 'eligible' or status != b'disabled\0':
                raise RuntimeError('Guarded factory admission rejected: '+gate+'; requires an absent disabled GPU')
        elif args.probe:
            gate = sh('if test ! -d /sys/bus/platform/devices/ff320000.gpu; then printf gpu_platform_absent; '
                      'elif test -e /sys/bus/platform/devices/ff320000.gpu/driver; then printf gpu_driver_bound; '
                      'elif test -e /dev/mali0; then printf mali_node_already_present; else printf eligible; fi').strip()
            if gate != 'eligible':
                raise RuntimeError('Probe admission rejected: ' + gate + '; no automatic DT/device mutation')
        report['before'] = snapshot()
        report['kernel_log_before'] = sh('dmesg')
        sh('umask 077; mkdir -m 700 ' + remote + ' && printf "%s" ' + token + ' > ' + remote + '/owner')
        created = True
        report['directory_created'] = True; save()
        files = [('pen_gpu_power', args.helper, helper)]
        if args.platform: files.append(('pen_gpu_platform', args.platform, platform))
        if args.probe: files.append((probe_name, args.probe, probe))
        for name, path, metadata in files:
            dest = remote + '/' + name + '.ko'
            subprocess.run(['adb', '-s', args.serial, 'push', str(path), dest],
                           check=True, capture_output=True, text=True, timeout=30)
            if sh('sha256sum ' + dest).split()[0] != metadata['sha256']:
                raise RuntimeError('Transferred module hash mismatch')
            sh('chmod 600 ' + dest)
            options = ' readonly_probe=1 trial=' + token if name == 'pen_gpu_probe' else ''
            if name == 'pen_gpu_platform': options = (' admit_enabled=1' if args.guard_existing else ' admit_disabled=1')+' trial='+token
            if name == 'pen_gpu_probe': options += ' owner_only=' + ('1' if args.owner_only else '0')
            if name == 'pen_gpu_bootstrap': options = ' prepare_probe=1 trial='+token
            intentions[name] = dict(metadata=metadata, job=len(report['jobs']))
            code = operation('insmod ' + shlex.quote(dest) + options)
            identity = module_identity(name)
            if identity and identity['note'] == metadata['build_note_sha256']:
                loaded[name] = identity
                report['modules'][name] = identity
            if code or name not in loaded or identity['state'] != 'live':
                raise RuntimeError('Normal module load rejected or not ready')
            if name == 'pen_gpu_platform':
                platform_inode = sh('stat -L -c %i /sys/bus/platform/devices/ff320000.gpu').strip()
                report['guarded_platform_inode'] = platform_inode
                created_values = ('N', '0') if args.guard_existing else ('Y', '1')
                if (sh('cat /sys/module/pen_gpu_platform/parameters/created').strip() not in created_values or
                        sh('cat /sys/module/pen_gpu_platform/parameters/admission_status').strip() != '0' or
                        sh('cat /sys/module/pen_gpu_platform/parameters/trial').strip() != token or
                        sh('cat /sys/bus/platform/devices/ff320000.gpu/driver_override').strip() != 'pen-gpu-hold-'+token):
                    raise RuntimeError('Guarded platform did not become ready under this trial')
                if args.guard_existing and (
                        sh('cat /sys/module/pen_gpu_platform/parameters/borrowed').strip() not in ('Y', '1') or
                        platform_inode != report['before']['platform_inode']):
                    raise RuntimeError('Enabled guard replaced the original platform object')
                sh('test ! -e /sys/bus/platform/devices/ff320000.gpu/driver')
                save()
            taint = int(sh('cat /proc/sys/kernel/tainted').strip())
            if unexpected_taint(report['before']['taint'], taint):
                raise RuntimeError('Unexpected kernel taint added during admission')
        if args.probe:
            keys = ('probe_status', 'selector', 'opp_count', 'active_clocks', 'frequency_mhz', 'floor_uv') if args.bootstrap_probe else ('probe_status', 'identity', 'voltage')
            if backend == 'provider': keys += ('voltage_count', 'voltage_step')
            report['parameters'] = {key: sh('cat /sys/module/'+probe_name+'/parameters/' + key).strip()
                                    for key in keys}
            if args.bootstrap_probe:
                report['bootstrap_parameters'] = validate_bootstrap_parameters(report['parameters'])
                report['prepared'] = snapshot()
                baseline = report['before']['gpu_rail'].splitlines()
                prepared = report['prepared']['gpu_rail'].splitlines()
                if len(baseline) != 2 or len(prepared) != 2 or int(prepared[0]) != int(baseline[0]) + 1 or int(prepared[1]) < int(report['parameters']['floor_uv']):
                    raise RuntimeError('Prepared bootstrap has unexpected shared rail lease/voltage')
            elif report['parameters']['probe_status'] != '0' or report['parameters']['identity'] != '1':
                raise RuntimeError('Readonly native probe did not become ready')
            if args.platform:
                borrowed = module_identity('pen_gpu_platform')
                if (not borrowed or borrowed['refs'] < 1 or borrowed['state'] != 'live' or
                        borrowed['note'] != platform['build_note_sha256'] or
                        borrowed['inode'] != loaded['pen_gpu_platform']['inode']):
                    raise RuntimeError('Disabled-node owner did not retain the matching factory module')
                report['factory_borrow'] = borrowed
        report['status'] = 'loaded'; save()
    except BaseException as error:
        report.update(status='failed', error=str(error)); save()
    finally:
        pending = False
        for job in report['jobs']:
            if job['state'] != 'done':
                try: pending |= not refresh_job(job)
                except BaseException as error:
                    pending = True
                    report['cleanup_errors'].append('Cannot resolve submitted job: ' + str(error))
        # A timeout is not termination. Never race rmmod against a live init/exit.
        for name, intention in intentions.items():
            if name in loaded: continue
            try:
                identity = module_identity(name)
                if identity is None: continue
                job = report['jobs'][intention['job']]
                if (not pending and job['state'] == 'done' and job['code'] == 0 and
                        identity['note'] == intention['metadata']['build_note_sha256'] and
                        sh('cat /proc/sys/kernel/random/boot_id').strip() == report['before']['boot']):
                    loaded[name] = identity
                    report['modules'][name] = identity
                else:
                    report.setdefault('unresolved_modules', []).append(name)
            except BaseException as error:
                report.setdefault('unresolved_modules', []).append(name)
                report['cleanup_errors'].append('Unresolved module admission: ' + str(error))
        for name in ('pen_gpu_bootstrap', 'pen_gpu_probe', 'pen_gpu_platform', 'pen_gpu_power'):
            if name in loaded:
                try:
                    if pending: raise RuntimeError('Kernel job remains pending; no concurrent removal')
                    if sh('cat /proc/sys/kernel/random/boot_id').strip() != report['before']['boot']:
                        raise RuntimeError('Boot changed; refusing stale module removal')
                    if args.bootstrap_probe and name == 'pen_gpu_platform':
                        backing = module_identity('pen_gpu_power')
                        if backing and backing['refs']:
                            raise RuntimeError('Bootstrap backing remains retained; keep its guarded device')
                    unload(name)
                except BaseException as error: report['cleanup_errors'].append(str(error)); save()
        try:
            report['after'] = snapshot()
            report['kernel_log_after'] = sh('dmesg')
            if 'before' in report and (report['after']['boot'] != report['before']['boot'] or
                                       report['after']['miniapp'] != report['before']['miniapp']):
                report['cleanup_errors'].append('Boot or MiniApp identity changed')
            if 'before' in report:
                before, after = report['before'], report['after']
                if before['provider_names'] != after['provider_names']:
                    report['cleanup_errors'].append('Provider nodes remain or changed')
                if before['platform_present'] != after['platform_present'] or before['dt_status'] != after['dt_status']:
                    report['cleanup_errors'].append('GPU platform device or DT status was not restored')
                if args.guard_existing and (before['platform_inode'] != after['platform_inode'] or
                        before['platform_override'] != after['platform_override']):
                    report['cleanup_errors'].append('Enabled platform identity/override was not restored')
                if before['gpu_rail'].splitlines()[:1] != after['gpu_rail'].splitlines()[:1]:
                    report['cleanup_errors'].append('Shared supply consumer count changed')
                if unexpected_taint(before['taint'], after['taint']):
                    report['cleanup_errors'].append('Unexpected kernel taint added')
                added = added_kernel_lines(report['kernel_log_before'], report['kernel_log_after'])
                report['kernel_log_added'] = added
                if args.owner_only and 'pen_gpu_probe' in report['modules'] and not any(
                        'pen_gpu_probe trial=' + token + ' ready=1 owner_only=1 ' in line for line in added):
                    report['cleanup_errors'].append('Requested owner backend has no matching native evidence')
                if 'pen_gpu_platform' in report['modules']:
                    terminal = 'returned' if args.guard_existing else 'removed'
                    if not any('pen_gpu_platform trial='+token+' '+terminal+'=1 dt_unchanged=1' in line for line in added):
                        report['cleanup_errors'].append('Platform factory teardown has no matching native evidence')
                    if 'pen_gpu_probe' in report['modules'] and not any('pen_gpu_probe trial='+token+' ready=1 owner_only=1 ' in line and
                                              'platform_owned=1' in line for line in added):
                        report['cleanup_errors'].append('Disabled GPU owner did not use the pinned factory')
                if any(re.search(r'WARNING:|BUG:|Oops:|underflow|soft lockup|refcount_t:', line) for line in added):
                    report['cleanup_errors'].append('New kernel warning/error requires review')
                if 'pen_gpu_probe' in report['modules'] and 'pen_gpu_probe' not in loaded:
                    if not any('pen_gpu_probe trial=' + token + ' exit_status=0' in line for line in added):
                        report['cleanup_errors'].append('Probe teardown did not report success')
                if 'pen_gpu_bootstrap' in report['modules']:
                    if not any('pen_gpu_bootstrap trial='+token+' ready=1 ' in line for line in added):
                        report['cleanup_errors'].append('Bootstrap has no matching native ready marker')
                    if 'pen_gpu_bootstrap' not in loaded and not any('pen_gpu_bootstrap trial='+token+' exit_status=0' in line for line in added):
                        report['cleanup_errors'].append('Bootstrap teardown did not report success')
            if created and not loaded and not report.get('unresolved_modules') and not pending:
                if sh('cat ' + remote + '/owner') != token:
                    raise RuntimeError('Trial directory ownership changed')
                names = ['owner', 'pen_gpu_power.ko', 'pen_gpu_platform.ko', 'pen_gpu_probe.ko', 'pen_gpu_bootstrap.ko']
                names += ['job'+str(i)+suffix for i in range(len(report['jobs']))
                          for suffix in ('.log', '.done', '.tmp', '.ready', '.ready.tmp')]
                sh('rm -f ' + ' '.join(remote+'/'+n for n in names) + '; rmdir ' + remote)
                report['temporary_directory_removed'] = True
        except BaseException as error:
            report['cleanup_errors'].append(str(error))
        report['owned_modules_remaining'] = sorted(loaded)
        report['cleanup_complete'] = cleanup_complete(report, loaded)
        if report['status'] == 'loaded': report['status'] = 'passed' if report['cleanup_complete'] else 'cleanup-failed'
        save()
    print(json.dumps({key: report[key] for key in ('serial', 'trial', 'status', 'probe_backend', 'cleanup_complete',
                                                  'owned_modules_remaining', 'browser_gpu_accepted')}, indent=2))
    if report['status'] != 'passed': raise SystemExit(1)


if __name__ == '__main__':
    main()
