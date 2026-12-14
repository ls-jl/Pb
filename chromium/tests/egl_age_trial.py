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
"""Bounded Mali GBM-window component test; no browser, KMS commit or KO load."""
import argparse
import hashlib
import json
from pathlib import Path
import secrets
import shlex
import subprocess
import sys
import time

from gbm_layout_trial import run_cleanup_checks
from native_process_sample import stat_identity
from ordinary_package_trial import new_kernel_diagnostics
from remote_shell import checked_shell
from retained_gpu_trial import RetainedGpuTrial

PROJECT = Path(__file__).resolve().parents[2]


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def summary(raw, mode):
    rows = [json.loads(line) for line in raw.splitlines() if line.startswith('{')]
    assert len(rows) == 1
    row = rows[0]
    assert row['mode'] == mode and row['complete'] is True
    assert row['browser_accepted'] is False and type(row['kms_commits']) is int and row['kms_commits'] == 0
    assert all(type(row[key]) is int for key in
               ('frames', 'full', 'partial', 'mismatches', 'mmap_reads', 'gbm_reads'))
    assert all(0 <= row[key] <= 128 for key in
               ('frames', 'full', 'partial', 'mismatches', 'mmap_reads', 'gbm_reads'))
    assert row['frames'] == 128 and row['full'] + row['partial'] == 128
    assert row['mismatches'] == 0 and row['mmap_reads'] + row['gbm_reads'] == 128
    assert len(row['age_histogram']) == 5 and all(type(v) is int and v >= 0 for v in row['age_histogram'])
    assert sum(row['age_histogram']) == 128
    assert row['incremental_qualified'] is (mode == 'age' and row['partial'] > 0)
    if mode == 'control':
        assert row['full'] == 128 and row['partial'] == 0
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial', required=True, choices=('7G12000010905426', 'MEB0400008900794'))
    parser.add_argument('--runtime', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    q = shlex.quote

    def adb(*parts, timeout=40):
        return subprocess.check_output(['adb', '-s', args.serial, *map(str, parts)],
            text=True, stdin=subprocess.DEVNULL, timeout=timeout).replace('\r', '')

    def shell(command, timeout=40):
        return checked_shell(command, lambda framed: adb('shell', framed, timeout=timeout)).strip()

    def read(path):
        return shell('cat ' + q(path) + ' 2>/dev/null || true')

    assert shell('uname -m') == 'aarch64'
    assert shell('hostname').startswith('YoudaoDictionaryPen-')
    compatible = shell("tr '\\000' '\\n' </proc/device-tree/compatible").splitlines()
    expected = 'rockchip,rk3562-y07-v10' if args.serial == '7G12000010905426' else 'rockchip,rk3562-orange-v10'
    assert expected in compatible
    args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
    result = dict(kind='egl-window-age-component-v1', serial=args.serial, compatible=compatible,
        outcome='preparing', restored=False, browser_accepted=False, kms_commit_requested=False,
        kernel_modules_loaded=False, collector_sha256=digest(Path(__file__)))
    if shell('test -c /dev/mali0 && echo PRESENT || true') != 'PRESENT':
        result.update(outcome='skipped-no-gpu-node', restored=True, device_mutated=False)
        (args.output / 'receipt.json').write_text(json.dumps(result, indent=2) + '\n')
        print(json.dumps(result))
        return
    assert args.serial == '7G12000010905426', 'No unverified Orange GPU/module ownership'
    assert not shell('pidof pen_browser weston browser-supervisor wpe-drm-minimal WPEWebProcess WPENetworkProcess || true')
    subprocess.run([sys.executable, str(PROJECT / 'chromium/verify_runtime.py'),
                    str(args.runtime), '--read-only'], check=True, timeout=180)
    runtime = json.loads((args.runtime / 'runtime-manifest.json').read_text())
    gpu = RetainedGpuTrial(shell, args.serial, None, 'existing-device-only')
    assert gpu.idle() == ('suspended', '0')
    paths = dict(boot='/proc/sys/kernel/random/boot_id', taint='/proc/sys/kernel/tainted',
        crash='/tmp/app_crash_count', modules='/proc/modules', drm='/sys/kernel/debug/dri/0/state',
        clients='/sys/kernel/debug/dri/0/clients')
    before = {key: read(path) for key, path in paths.items()}
    miniapp = shell('pidof miniapp')
    assert miniapp.isdecimal()
    birth = stat_identity(read('/proc/' + miniapp + '/stat'))['birth']
    kernel = shell('dmesg')
    result.update(before=before, miniapp_pid=miniapp, miniapp_birth=birth,
                  runtime_manifest_sha256=digest(args.runtime / 'runtime-manifest.json'))
    (args.output / 'kernel-before.log').write_text(kernel + '\n')
    source = PROJECT / 'tools/diagnostics/pen_egl_age_probe.c'
    sdk = Path('/srv/Pb-build/sdk/debian12-arm64')
    baseline = Path('/srv/Pb-build/host/device-stage/lib')
    probe = args.output / 'pen-egl-age-probe'
    command = ['clang-18', '--target=aarch64-linux-gnu', '--sysroot=' + str(sdk), '-fuse-ld=lld-18',
        '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror', '-I' + str(sdk / 'usr/include/libdrm'),
        str(source), '-L' + str(baseline), '-lEGL', '-lGLESv2', '-lgbm', '-o', str(probe)]
    subprocess.run(command, check=True, timeout=60)
    elf = subprocess.check_output(['readelf', '-h', '-d', '--version-info', str(probe)], text=True)
    assert 'AArch64' in elf and 'RPATH' not in elf and 'RUNPATH' not in elf
    (args.output / 'probe-elf.txt').write_text(elf)
    source_files = (source, source.with_name('pen_egl_age_logic.h'), PROJECT / 'chromium/platform/pen-fence.h')
    result['build'] = dict(command=command, sources={str(path.relative_to(PROJECT)): digest(path) for path in source_files},
        compiler=subprocess.check_output(['clang-18', '--version'], text=True),
        compiler_sha256=digest(Path('/usr/bin/clang-18').resolve()), probe_sha256=digest(probe))
    payload = {'probe': (probe, digest(probe))}
    for name, sha in runtime['mali_redistribution']['files'].items():
        assert digest(args.runtime / name) == sha
        payload[name] = (args.runtime / name, sha)
    for name in ('lib/libdrm.so.2', 'lib/libgcc_s.so.1'):
        payload[name] = (args.runtime / name, digest(args.runtime / name))
    result['payload'] = {name: sha for name, (_, sha) in payload.items()}
    remote = '/userdisk/pen-egl-age-' + secrets.token_hex(8)
    result['owned_directory'] = remote
    created = False
    try:
        shell('mkdir -m 700 ' + q(remote))
        created = True
        for name, (path, sha) in payload.items():
            target = remote + '/' + name
            shell('mkdir -p -m 700 ' + q(str(Path(target).parent)))
            adb('push', path, target)
            assert shell('sha256sum ' + q(target)).split()[0] == sha
            shell('chmod ' + ('700' if name == 'probe' else '600') + ' ' + q(target))
        result['executions'] = []
        for mode in ('control', 'age'):
            command = ('env -i PATH=/usr/bin:/bin LANG=C HOME=' + q(remote) +
                ' LD_LIBRARY_PATH=' + q(remote + '/gpu/mali/lib:' + remote + '/lib') +
                ' LD_PRELOAD=' + q(remote + '/gpu/mali/lib/libpen-mali-gbm-compat.so') +
                ' /bin/timeout -k 2s 25s ' + q(remote + '/probe') + ' /dev/dri/card0 ' + mode)
            try:
                raw = shell(command, timeout=35)
                status = 0
            except subprocess.CalledProcessError as error:
                raw, status = error.output or '', error.returncode
            (args.output / (mode + '.log')).write_text(raw + '\n')
            execution = dict(mode=mode, exit_code=status, log_sha256=digest(args.output / (mode + '.log')))
            result['executions'].append(execution)
            assert status in ((0,) if mode == 'control' else (0, 3)), raw
            execution['summary'] = summary(raw, mode)
            assert (status == 0) == (mode == 'control' or execution['summary']['incremental_qualified'])
        result['outcome'] = 'age-component-qualified' if result['executions'][-1]['exit_code'] == 0 else 'age-unavailable-full-only'
    except BaseException as error:
        result.update(outcome='failed', error=type(error).__name__ + ': ' + str(error)[:1000])
        raise
    finally:
        primary_error = sys.exc_info()[0] is not None

        def stopped():
            matches = shell('for p in /proc/[0-9]*/exe; do e=$(readlink "$p" 2>/dev/null); case "$e" in ' +
                q(remote) + '/*) echo "$p $e";; esac; done')
            assert not matches, 'Owned probe remains; do not remove mapped files'

        def identity():
            assert shell('pidof miniapp') == miniapp
            assert stat_identity(read('/proc/' + miniapp + '/stat'))['birth'] == birth

        def unchanged(key, path):
            result.setdefault('after', {})[key] = read(path)
            assert result['after'][key] == before[key], key

        def released():
            for _ in range(40):
                if gpu.idle() == ('suspended', '0'): break
                time.sleep(.2)
            assert gpu.idle() == ('suspended', '0')
            result['gpu'] = gpu.verify_after()

        def kernel_clean():
            after = shell('dmesg')
            (args.output / 'kernel-after.log').write_text(after + '\n')
            result['new_kernel_diagnostics'] = new_kernel_diagnostics(kernel, after)
            assert not result['new_kernel_diagnostics']

        def cleanup():
            stopped()
            if created: shell('rm -r -- ' + q(remote))

        checks = [('owned_process_exit', stopped), ('miniapp_identity', identity), ('gpu_released', released)]
        checks.extend((key, lambda key=key, path=path: unchanged(key, path)) for key, path in paths.items())
        checks.append(('kernel', kernel_clean))
        errors = run_cleanup_checks(result, checks, cleanup)
        (args.output / 'receipt.json').write_text(json.dumps(result, indent=2) + '\n')
        if errors and not primary_error: raise AssertionError(errors)
    print(json.dumps({key: result[key] for key in ('outcome', 'restored', 'browser_accepted')}))


if __name__ == '__main__':
    main()
