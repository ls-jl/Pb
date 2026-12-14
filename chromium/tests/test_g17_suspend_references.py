# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Run real g17 suspend/PM ownership callbacks with pinned source and kernel IO fixtures."""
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
from test_g17_platform_drain import HEADER, HEADER_SHA, PATCH_NAMES as PREVIOUS_PATCHES, extract

PROJECT = Path(__file__).resolve().parents[2]
PATCH_NAMES = (*PREVIOUS_PATCHES, '0006-g17-track-runtime-pm-and-drain-suspend-work.patch')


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
    harness = Path(__file__).with_name('g17_suspend_reference_test.c')
    shared = Path(__file__).with_name('g17_platform_drain_test.c')
    actor_hashes = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in (harness, shared, Path(__file__))}
    cases = [('counter', count, profile, external, repeat) for count in (1, 2)
             for profile in ('11', '10', '01', '00') for external in (0, 3) for repeat in (0, 1)]
    cases += [(scenario, count, profile, external, repeat) for count in (1, 2)
              for profile in ('11', '10') for external in (0, 3) for repeat in (0, 1)
              for scenario in ('suspend-queued', 'suspend-unqueued', 'suspend-completed',
                               'suspend-running', 'suspend-idle', 'common-failure')
              if scenario != 'suspend-running' or profile == '11']
    cases += [(scenario, count, '11', 0, repeat) for count in (1, 2) for repeat in (0, 1)
              for scenario in ('hold-failure0', 'hold-failure1')
              if scenario != 'hold-failure1' or count == 2]
    rows, function_hashes, context_hashes = {}, {}, {}
    with tempfile.TemporaryDirectory(prefix='pen-g17-suspend-', dir=args.work_dir) as temporary:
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
            source = (source_root / PLATFORM).read_text()
            _, bodies = extract(source)
            ordered = []
            if variant == 'patched':
                locked = function(source, 'static void rk_pm_power_off_locked(')
                bodies['locked power-off'] = locked
            for definition, body in bodies.items():
                if definition.startswith('static void rk_pm_power_off_delay_work') and variant == 'patched':
                    ordered.append(locked)
                if definition != 'locked power-off':
                    ordered.append(body)
            supply = function(source, 'int kbase_platform_rk_enable_regulator(')
            ordered.append(supply)
            bodies['suspend supply'] = supply
            (build / 'platform_drain.inc').write_text(source[:source.index('#include')] + '\n' + '\n'.join(ordered))
            header = (source_root / HEADER).read_text()
            context = header[:header.index('#ifndef')] + structure(header, 'rk_context')
            (build / 'rk_context.inc').write_text(context)
            context_hashes[variant] = hashlib.sha256(context.encode()).hexdigest()
            core = (source_root / CORE).read_text()
            suspend = function(core, 'static int kbase_device_suspend(')
            resume = function(core, 'static int kbase_device_resume(')
            (build / 'suspend_callbacks.inc').write_text(core[:core.index('#include')] + suspend + '\n' + resume)
            bodies.update({'system suspend': suspend, 'system resume': resume})
            function_hashes[variant] = {name: hashlib.sha256(body.encode()).hexdigest() for name, body in bodies.items()}
            binary = build / 'suspend'
            subprocess.run(['cc', '-std=gnu11', '-O0', '-g', '-Wall', '-Wextra', '-Werror',
                '-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-fno-pie', '-no-pie', '-pthread',
                *(['-DG17_TRACKED_PM_SOURCE=1'] if variant == 'patched' else []),
                '-I' + str(build), str(harness), '-o', str(binary)], check=True, timeout=60)
            rows[variant] = []
            for case in cases:
                done = subprocess.run([str(binary), *map(str, case)], text=True, capture_output=True, timeout=15,
                    env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
                if done.returncode or done.stderr:
                    raise RuntimeError(f'{variant}/{case}: exit={done.returncode}: {done.stderr}')
                rows[variant].append(json.loads(done.stdout))
    controls = [row for row in rows['control'] if row['count'] == 2 and not row['repeat']]
    assert any(row['scenario'] == 'counter' and row['profile'] == '01' and row['underflow_attempts'] for row in controls)
    assert any(row['scenario'] == 'counter' and row['profile'] == '10' and row['pm_usage'] > row['external'] for row in controls)
    assert any(row['scenario'] == 'counter' and row['profile'] == '01' and row['external'] == 3 and row['pm_usage'] == 2 for row in controls)
    assert any(row['scenario'] == 'suspend-queued' and row['profile'] == '11' and not row['regulator_enables'] for row in controls)
    assert any(row['scenario'] == 'suspend-idle' and row['unlocked_enables'] for row in controls)
    assert all(row['failed_hold_ignored'] for row in rows['patched'] if row['scenario'].startswith('hold-failure'))
    assert all(hashlib.sha256((args.source_root / name).read_bytes()).hexdigest() == digest for name, digest in hashes.items())
    assert all(hashlib.sha256(path.read_bytes()).hexdigest() == patch_hashes[path.name] for path in patches)
    assert all(hashlib.sha256(path.read_bytes()).hexdigest() == actor_hashes[path.name] for path in (harness, shared, Path(__file__)))
    print(json.dumps(dict(source_sha256=hashes, patches_sha256=patch_hashes, actor_sha256=actor_hashes,
        functions_sha256=function_hashes, context_sha256=context_hashes, results=rows,
        suspend_error_propagation_accepted=False, regulator_failure_lifetime_accepted=False,
        kernel_abi_accepted=False, hardware_accepted=False), indent=2))


if __name__ == '__main__':
    main()
