# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Real g17 platform context/PM worker lifecycle; explicit pinned external input."""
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
from test_g17_power_init import PATCH_NAMES as PREVIOUS_PATCHES

PROJECT = Path(__file__).resolve().parents[2]
HEADER = 'drivers/gpu/arm/bifrost/platform/rk/mali_kbase_rk.h'
HEADER_SHA = 'afbb2466fb80642e96dd9d9e6715967140ef7015fa327a64236e297eaea4018e'
PATCH_NAMES = (*PREVIOUS_PATCHES, '0005-g17-drain-platform-power-before-detach.patch')


def extract(text):
    definitions = (
        'static int rk_pm_enable_regulator(struct kbase_device *kbdev)\n{',
        'static void rk_pm_disable_regulator(struct kbase_device *kbdev)\n{',
        'static int rk_pm_enable_clk(struct kbase_device *kbdev)\n{',
        'static void rk_pm_disable_clk(struct kbase_device *kbdev)\n{',
        'static int kbase_platform_rk_create_sysfs_files(struct device *dev)\n{',
        'static void kbase_platform_rk_remove_sysfs_files(struct device *dev)\n{',
        'static void rk_pm_power_off_delay_work(',
        'static int kbase_platform_rk_init(', 'static void kbase_platform_rk_term(',
        'static int rk_pm_callback_power_on(', 'static void rk_pm_callback_power_off(')
    bodies = {definition: function(text, definition) for definition in definitions}
    return text[:text.index('#include')] + '\n' + '\n'.join(bodies.values()), bodies


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--work-dir', type=Path)
    args = parser.parse_args()
    hashes = {}
    for name, allowed in dict(INPUTS, **EXTRA, **{HEADER: {HEADER_SHA}}).items():
        hashes[name] = hashlib.sha256((args.source_root / name).read_bytes()).hexdigest()
        if hashes[name] not in allowed:
            raise ValueError('Not a pinned source: ' + name)
    patches = [PROJECT / 'chromium/driver-patches' / name for name in PATCH_NAMES]
    patch_hashes = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in patches}
    harness = Path(__file__).with_name('g17_platform_drain_test.c')
    harness_hash = hashlib.sha256(harness.read_bytes()).hexdigest()
    cases = [(scenario, count, repeat) for count in (1, 2) for repeat in (0, 1) for scenario in (
        'alloc-fail', 'wq-fail', 'sysfs-first', 'sysfs-second', 'idle',
        'queued', 'unqueued', 'completed', 'running', 'late-suspended', 'no-monitor', 'cycles',
        'off-fail', 'foreign-active', 'reg-disable-fail', 'pm-disabled')]
    results, bodies_hash = {}, {}
    with tempfile.TemporaryDirectory(prefix='pen-g17-drain-', dir=args.work_dir) as temporary:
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
            text, bodies = extract((source_root / PLATFORM).read_text())
            header = (source_root / HEADER).read_text()
            context = header[:header.index('#ifndef')] + structure(header, 'rk_context')
            (build / 'platform_drain.inc').write_text(text)
            (build / 'rk_context.inc').write_text(context)
            bodies_hash[variant] = {name: hashlib.sha256(body.encode()).hexdigest() for name, body in bodies.items()}
            binary = build / 'drain'
            subprocess.run(['cc', '-std=gnu11', '-O0', '-g', '-Wall', '-Wextra', '-Werror',
                '-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-fno-pie', '-no-pie',
                '-pthread', '-I' + str(build), str(harness), '-o', str(binary)], check=True, timeout=60)
            rows = []
            for case in cases:
                done = subprocess.run([str(binary), *map(str, case)], text=True, capture_output=True,
                    timeout=15, env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
                if done.returncode or done.stderr:
                    raise RuntimeError(f'{variant}/{case}: exit={done.returncode}: {done.stderr}')
                row = json.loads(done.stdout)
                if variant == 'patched':
                    assert not row['context_leaks'] and not row['sysfs_context_missing'] and not row['free_before_sysfs_remove'], row
                    assert row['pm_disables'] == (0 if row['result'] else 1), row
                    if case[0] in ('off-fail', 'foreign-active', 'reg-disable-fail', 'pm-disabled'):
                        assert not row['cleanup_complete'], row  # Remaining faults stay deployment gates.
                    else:
                        assert row['cleanup_complete'] and not row['put_after_disable'] and not row['active_wake_destroy'], row
                        if case[0] in ('queued', 'unqueued', 'completed', 'running', 'late-suspended', 'no-monitor', 'cycles'):
                            transitions = 128 if case[0] == 'cycles' else 1
                            assert row['pm_gets'] == row['pm_puts'] == transitions, row
                            assert row['clock_disables'] == row['regulator_disables'] == transitions * case[1], row
                rows.append(row)
            results[variant] = rows
    controls = {row['scenario']: row for row in results['control'] if row['count'] == 2 and not row['repeat']}
    assert controls['wq-fail']['context_leaks'] == controls['sysfs-first']['context_leaks'] == 1
    assert controls['queued']['pm_usage'] == 1 and controls['queued']['clock_enables'] == 2
    assert controls['running']['put_after_disable'] == 1 and controls['running']['regulator_enables'] == 2
    assert controls['late-suspended']['regulator_enables'] == 2
    assert all(hashlib.sha256((args.source_root / name).read_bytes()).hexdigest() == digest for name, digest in hashes.items())
    assert all(hashlib.sha256(path.read_bytes()).hexdigest() == patch_hashes[path.name] for path in patches)
    assert hashlib.sha256(harness.read_bytes()).hexdigest() == harness_hash
    print(json.dumps(dict(source_sha256=hashes, patches_sha256=patch_hashes,
        functions_sha256=bodies_hash, context_sha256=hashlib.sha256(context.encode()).hexdigest(),
        harness_sha256=harness_hash, controller_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        results=results, error_cleanup_accepted=False, kernel_abi_accepted=False, hardware_accepted=False), indent=2))


if __name__ == '__main__':
    main()
