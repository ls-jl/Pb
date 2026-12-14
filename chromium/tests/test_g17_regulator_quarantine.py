# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Run real platform teardown with failed enables retained beyond kbdev lifetime."""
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
from test_g17_platform_drain import HEADER, HEADER_SHA
from test_g17_regulator_ledger import PATCH_NAMES as PREVIOUS_PATCHES

PROJECT = Path(__file__).resolve().parents[2]
PATCH_NAMES = (*PREVIOUS_PATCHES, '0009-g17-retain-failed-platform-regulator-returns.patch')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--work-dir', type=Path)
    args = parser.parse_args()
    accepted = dict(INPUTS, **EXTRA, **{HEADER: {HEADER_SHA}})
    accepted[DEVFREQ] = {'ca4456f9abaf0b72c4611bdac0e8b4d2d0733a578eaa7466077f124bc7d6e6c5'}
    hashes = {name: sha(args.source_root / name) for name in accepted}
    if any(value not in accepted[name] for name, value in hashes.items()):
        raise ValueError('Requires the matched migrated g17/thermal layout')
    patches = [PROJECT / 'chromium/driver-patches' / name for name in PATCH_NAMES]
    patch_hashes = {path.name: sha(path) for path in patches}
    harness = Path(__file__).with_name('g17_regulator_quarantine_test.c')
    actors = [harness, Path(__file__),
              Path(__file__).with_name('test_g17_opp_power.py'),
              Path(__file__).with_name('test_g17_opp_references.py')]
    actor_hashes = {path.name: sha(path) for path in actors}
    cases = []
    for count in (0, 1, 2):
        scenarios = ['normal', 'resume', 'clock0', 'going', 'foreign-pm']
        if count:
            scenarios += ['enable0', 'transient', 'blocked-retry', 'held-before-clock-fail']
        if count == 2:
            scenarios += ['enable1', 'clock1']
        for scenario in scenarios:
            for failures in range(1 << count):
                if scenario == 'held-before-clock-fail' and failures:
                    continue  # Keep an existing, valid hold, not an error-latched reference.
                for recover in (0, 1):
                    cases.append((scenario, count, failures, recover))
    results, extracted = {}, {}
    with tempfile.TemporaryDirectory(prefix='pen-g17-quarantine-', dir=args.work_dir) as temporary:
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
            definitions = (
                'static int rk_pm_disable_regulator_mask(struct kbase_device *kbdev,\n',
                'static int rk_pm_disable_regulator(struct kbase_device *kbdev)\n{',
                'static int rk_pm_enable_regulator(struct kbase_device *kbdev,\n',
                'static int rk_pm_enable_clk(struct kbase_device *kbdev)\n{',
                'static void rk_pm_disable_clk(struct kbase_device *kbdev)\n{',
                'static void rk_pm_power_off_locked(', 'static void rk_pm_power_off_delay_work(',
                'static int kbase_platform_rk_init(', 'static void kbase_platform_rk_term(',
                'static int rk_pm_callback_power_on(', 'static void rk_pm_callback_power_off(')
            bodies = []
            if variant == 'patched':
                start = platform.index('/* No retry callback may refer')
                bodies.append(platform[start:platform.index('/*---------------------------------------------------------------------------*/', start)])
            for definition in definitions:
                if definition.endswith(',\n'):
                    start = platform.index('\n' + definition, platform.index('struct kbase_pm_callback_conf'))
                    body = platform[start + 1:platform.index('\n}\n', start) + 3]
                else:
                    body = function(platform, definition)
                bodies.append(body)
            core = (source_root / CORE).read_text()
            bodies.append(core[:core.index('#include')] + function(core, 'void power_control_term('))
            header = (source_root / HEADER).read_text()
            context = header[:header.index('#ifndef')] + structure(header, 'rk_context') + '\n' + structure(header, 'kbase_rk_monitor_guard')
            state = structure((source_root / DEFS).read_text(), 'kbase_opp_ref_state')
            (build / 'quarantine_context.inc').write_text(context)
            (build / 'quarantine_opp.inc').write_text(state)
            (build / 'quarantine_power.inc').write_text(platform[:platform.index('#include')] + '\n' + '\n'.join(bodies))
            extracted[variant] = dict(context=hashlib.sha256(context.encode()).hexdigest(),
                state=hashlib.sha256(state.encode()).hexdigest(), functions=[hashlib.sha256(body.encode()).hexdigest() for body in bodies])
            binary = build / 'quarantine'
            subprocess.run(['cc', '-std=gnu11', '-O0', '-g', '-Wall', '-Wextra', '-Werror',
                '-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-fno-pie', '-no-pie', '-pthread',
                *(['-DG17_QUARANTINE_SOURCE=1'] if variant == 'patched' else []),
                '-I' + str(build), str(harness), '-o', str(binary)], check=True, timeout=60)
            results[variant] = []
            for case in cases:
                done = subprocess.run([str(binary), *map(str, case)], text=True, capture_output=True, timeout=15,
                    env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
                if done.returncode or done.stderr:
                    raise RuntimeError(f'{variant}/{case}: exit={done.returncode}: {done.stderr}')
                results[variant].append(json.loads(done.stdout))
    assert any(row['active_puts'] for row in results['control']), 'Control must reproduce the unsafe put'
    assert any(row['retained_contexts'] and row['retained_handles'] for row in results['patched'])
    assert all(not row['active_puts'] for row in results['patched'])
    assert all(not row['retained_contexts'] for row in results['patched'] if row['recover'])
    assert all(sha(args.source_root / name) == digest for name, digest in hashes.items())
    assert all(sha(path) == patch_hashes[path.name] for path in patches)
    assert all(sha(path) == actor_hashes[path.name] for path in actors)
    print(json.dumps(dict(source_sha256=hashes, patches_sha256=patch_hashes, actors_sha256=actor_hashes,
        extracted_sha256=extracted, results=results, driver_platform_init_executed=True,
        core_acquisition_and_opp_executed=False, persistent_failure_contained=True,
        persistent_failure_released=False, kernel_abi_accepted=False, hardware_accepted=False), indent=2))


if __name__ == '__main__':
    main()
