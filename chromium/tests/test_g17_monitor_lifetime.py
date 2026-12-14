# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Real g17 monitor publication/teardown and devfreq init/unwind with kernel IO fixtures."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from test_g17_opp_power import INPUTS, function
from test_g17_opp_references import CORE, DEFS, DEVFREQ, PLATFORM, EXTRA, structure
from test_g17_platform_drain import HEADER, HEADER_SHA, extract
from test_g17_suspend_references import PATCH_NAMES as PREVIOUS_PATCHES

PROJECT = Path(__file__).resolve().parents[2]
PATCH_NAMES = (*PREVIOUS_PATCHES, '0007-g17-drain-and-unregister-per-device-monitor.patch')
MONITOR_SHA = '5ba1a649c9d2bf4245bed416e187b99d0e9b326bf5eccee3e9d6212cda6f4762'


def initializer(text, name):
    at = text.index(name + ' = {')
    start = text.rfind('\n', 0, at) + 1
    return text[start:text.index('\n};', at) + 3]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--monitor-source', type=Path, required=True)
    parser.add_argument('--work-dir', type=Path)
    args = parser.parse_args()
    monitor = args.monitor_source.read_text()
    if hashlib.sha256(args.monitor_source.read_bytes()).hexdigest() != MONITOR_SHA:
        raise ValueError('Not the pinned migrated kernel monitor; no fallback or download')
    hashes = {}
    accepted = dict(INPUTS, **EXTRA, **{HEADER: {HEADER_SHA}})
    # Its post-registration IPA unwind differs from the sparse reference tree.
    accepted[DEVFREQ] = {'ca4456f9abaf0b72c4611bdac0e8b4d2d0733a578eaa7466077f124bc7d6e6c5'}
    for name, allowed in accepted.items():
        hashes[name] = hashlib.sha256((args.source_root / name).read_bytes()).hexdigest()
        if hashes[name] not in allowed:
            raise ValueError('Requires the matched migrated g17/thermal layout: ' + name)
    patches = [PROJECT / 'chromium/driver-patches' / name for name in PATCH_NAMES]
    patch_hashes = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in patches}
    harness = Path(__file__).with_name('g17_monitor_lifetime_test.c')
    actors = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in (harness, Path(__file__))}
    rows, extracted = {}, {}
    cases = [(scenario, coefficient) for coefficient in (0, 32) for scenario in (
        'normal', 'two-devices', 'monitor-absent', 'monitor-oom', 'monitor-parse-fail',
        'profile-oom', 'opp-fail', 'table-fail', 'core-fail', 'add-fail', 'work-fail',
        'notifier-fail', 'ipa-fail', 'cooling-fail', 'power-cycle', 'power-held')]
    with tempfile.TemporaryDirectory(prefix='pen-g17-monitor-', dir=args.work_dir) as temporary:
        root = Path(temporary)
        control, patched = root / 'control', root / 'patched'
        for name in (CORE, DEFS, DEVFREQ, PLATFORM, HEADER):
            path = control / name
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(args.source_root / name, path)
        for patch in patches[:-1]:
            subprocess.run(['git', 'apply', '--check', '--whitespace=error-all', str(patch)], cwd=control, check=True)
            subprocess.run(['git', 'apply', '--whitespace=error-all', str(patch)], cwd=control, check=True)
        shutil.copytree(control, patched)
        subprocess.run(['git', 'apply', '--check', '--whitespace=error-all', str(patches[-1])], cwd=patched, check=True)
        subprocess.run(['git', 'apply', '--whitespace=error-all', str(patches[-1])], cwd=patched, check=True)
        for variant, source_root in (('control', control), ('patched', patched)):
            build = root / ('build-' + variant)
            build.mkdir()
            platform = (source_root / PLATFORM).read_text()
            _, bodies = extract(platform)
            locked = function(platform, 'static void rk_pm_power_off_locked(')
            platform_bodies = []
            if variant == 'patched':
                for definition in ('void kbase_platform_rk_monitor_lock(', 'void kbase_platform_rk_monitor_unlock(',
                                   'bool kbase_platform_rk_monitor_checked(', 'void kbase_platform_rk_monitor_register(',
                                   'void kbase_platform_rk_monitor_unregister('):
                    platform_bodies.append(function(platform, definition))
            for definition, body in bodies.items():
                if definition.startswith('static void rk_pm_power_off_delay_work'):
                    platform_bodies.append(locked)
                platform_bodies.append(body)
            header = (source_root / HEADER).read_text()
            context = header[:header.index('#ifndef')] + structure(header, 'rk_context')
            if variant == 'patched':
                context += '\n' + structure(header, 'kbase_rk_monitor_guard')
            (build / 'monitor_context.inc').write_text(context)
            (build / 'platform_monitor.inc').write_text(platform[:platform.index('#include')] + '\n' + '\n'.join(platform_bodies))
            kernel_bodies = [function(monitor, definition) for definition in (
                'void rockchip_monitor_volt_adjust_lock(', 'void rockchip_monitor_volt_adjust_unlock(',
                'struct monitor_dev_info *\nrockchip_system_monitor_register(',
                'void rockchip_system_monitor_unregister(')]
            (build / 'kernel_monitor.inc').write_text(monitor[:monitor.index('#include')] + '\n' + '\n'.join(kernel_bodies))
            driver = (source_root / DEVFREQ).read_text()
            driver_bodies = [initializer(driver, 'mali_mdevp')]
            driver_bodies.extend(function(driver, definition) for definition in (
                'static int\nkbase_devfreq_target(', 'static void kbase_devfreq_term_freq_table(',
                'static void kbase_devfreq_term_core_mask_table(', 'static void kbase_devfreq_exit(',
                'static int kbase_devfreq_work_init(', 'static void kbase_devfreq_work_term(',
                'int kbase_devfreq_init(', 'void kbase_devfreq_term('))
            core = (source_root / CORE).read_text()
            driver_bodies.append(core[:core.index('#include')] + function(core, 'void kbase_backend_devfreq_term('))
            (build / 'devfreq_monitor.inc').write_text(driver[:driver.index('#include')] + '\n' + '\n'.join(driver_bodies))
            extracted[variant] = dict(context=hashlib.sha256(context.encode()).hexdigest(),
                platform=[hashlib.sha256(body.encode()).hexdigest() for body in platform_bodies],
                kernel=[hashlib.sha256(body.encode()).hexdigest() for body in kernel_bodies],
                devfreq=[hashlib.sha256(body.encode()).hexdigest() for body in driver_bodies])
            binary = build / 'monitor'
            subprocess.run(['cc', '-std=gnu11', '-O0', '-g', '-Wall', '-Wextra', '-Werror',
                '-DMALI_OPP_REFERENCE_TRACKING=1', '-fsanitize=address,undefined', '-fno-omit-frame-pointer',
                '-fno-pie', '-no-pie', '-pthread',
                *(['-DG17_TRACKED_MONITOR_SOURCE=1'] if variant == 'patched' else []),
                '-I' + str(build), str(harness), '-o', str(binary)], check=True, timeout=60)
            selected = cases + ([(name, coefficient) for coefficient in (0, 32)
                                for name in ('held-reader', 'held-external', 'held-power-on', 'held-power-off', 'held-target')]
                                if variant == 'patched' else [])
            rows[variant] = []
            for case in selected:
                done = subprocess.run([str(binary), *map(str, case)], text=True, capture_output=True, timeout=15,
                    env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
                if done.returncode or done.stderr:
                    raise RuntimeError(f'{variant}/{case}: exit={done.returncode}: {done.stderr}')
                row = json.loads(done.stdout)
                expected = {'opp-fail': -22, 'table-fail': -14, 'core-fail': -22,
                            'add-fail': -22, 'work-fail': -12, 'notifier-fail': -22,
                            'cooling-fail': -5}.get(case[0], -5 if case == ('ipa-fail', 0) else 0)
                assert row['result'] == expected, row
                if variant == 'patched':
                    assert row['registered'] == row['unregistered'] and not row['live_monitors'], row
                    assert not row['profile_aliases'] and not row['remove_before_unregister'], row
                    if row['registered']:
                        assert row['qos_rejections'] == row['unregistered'], row
                    if case[0] in ('held-reader', 'held-power-on', 'held-power-off', 'held-target'):
                        assert row['waited_mali_reader'], row
                    if case[0] == 'held-external':
                        assert row['waited_external_reader'], row
                    if case[0] == 'cooling-fail' or case == ('ipa-fail', 0):
                        assert row['registered'] == row['unregistered'] == 1, row
                rows[variant].append(row)
    assert any(row['live_monitors'] and row['remove_before_unregister'] for row in rows['control'])
    assert any(row['profile_aliases'] for row in rows['control'] if row['scenario'] == 'two-devices')
    assert all(hashlib.sha256((args.source_root / name).read_bytes()).hexdigest() == digest for name, digest in hashes.items())
    assert all(hashlib.sha256(path.read_bytes()).hexdigest() == patch_hashes[path.name] for path in patches)
    assert all(hashlib.sha256(path.read_bytes()).hexdigest() == actors[path.name] for path in (harness, Path(__file__)))
    assert hashlib.sha256(args.monitor_source.read_bytes()).hexdigest() == MONITOR_SHA
    print(json.dumps(dict(source_sha256=hashes, monitor_source=str(args.monitor_source), monitor_sha256=MONITOR_SHA,
        patches_sha256=patch_hashes, actors_sha256=actors, extracted_sha256=extracted, results=rows,
        kernel_monitor_io_modeled=True, kernel_abi_accepted=False, hardware_accepted=False), indent=2))


if __name__ == '__main__':
    main()
