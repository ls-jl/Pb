# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Real per-consumer platform enables, retry and later core-put observations."""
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
from test_g17_monitor_lifetime import PATCH_NAMES as PREVIOUS_PATCHES

PROJECT = Path(__file__).resolve().parents[2]
PATCH_NAMES = (*PREVIOUS_PATCHES, '0008-g17-account-platform-regulator-enables.patch')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--work-dir', type=Path)
    args = parser.parse_args()
    accepted = dict(INPUTS, **EXTRA, **{HEADER: {HEADER_SHA}})
    accepted[DEVFREQ] = {'ca4456f9abaf0b72c4611bdac0e8b4d2d0733a578eaa7466077f124bc7d6e6c5'}
    hashes = {name: hashlib.sha256((args.source_root / name).read_bytes()).hexdigest() for name in accepted}
    if any(value not in accepted[name] for name, value in hashes.items()):
        raise ValueError('Requires the matched migrated g17/thermal layout')
    patches = [PROJECT / 'chromium/driver-patches' / name for name in PATCH_NAMES]
    patch_hashes = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in patches}
    harness = Path(__file__).with_name('g17_regulator_ledger_test.c')
    actors = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in (harness, Path(__file__))}
    scenarios = ('normal', 'repeated-on', 'enable0', 'enable1', 'clock0', 'clock1',
                 'resume-fail', 'disable0', 'disable1', 'disable-both', 'transient0', 'transient1',
                 'rollback0', 'clock-disable0', 'clock-disable1', 'resume-disable0', 'resume-disable1',
                 'blocked-retry', 'held-before-clock-fail')
    cases = [(name, count, retry) for count in (1, 2) for retry in (0, 1) for name in scenarios
             if count == 2 or name not in ('enable1', 'clock1', 'disable1', 'disable-both',
                                          'transient1', 'rollback0', 'clock-disable1', 'resume-disable1')]
    cases.extend((name, 0, retry) for retry in (0, 1) for name in ('normal', 'repeated-on', 'clock0', 'resume-fail'))
    results, extracted = {}, {}
    with tempfile.TemporaryDirectory(prefix='pen-g17-ledger-', dir=args.work_dir) as temporary:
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
            definitions = []
            if variant == 'patched':
                definitions += ['static int rk_pm_disable_regulator_mask(struct kbase_device *kbdev,\n',
                                'static int rk_pm_disable_regulator(struct kbase_device *kbdev)\n{',
                                'static int rk_pm_enable_regulator(struct kbase_device *kbdev,\n']
            else:
                definitions += ['static int rk_pm_enable_regulator(struct kbase_device *kbdev)\n{',
                                'static void rk_pm_disable_regulator(struct kbase_device *kbdev)\n{']
            definitions += ['static int rk_pm_enable_clk(struct kbase_device *kbdev)\n{',
                            'static void rk_pm_disable_clk(struct kbase_device *kbdev)\n{',
                            'static void rk_pm_power_off_locked(', 'static void rk_pm_power_off_delay_work(',
                            'static void kbase_platform_rk_term(', 'static int rk_pm_callback_power_on(',
                            'static void rk_pm_callback_power_off(']
            # Definitions with multiline arguments must not select forward declarations.
            bodies = []
            for definition in definitions:
                if definition.endswith(',\n'):
                    at = platform.index('\n' + definition, platform.index('#ifdef CONFIG_REGULATOR', platform.index('struct kbase_pm_callback_conf')))
                    body = platform[at + 1:platform.index('\n}\n', at) + 3]
                else:
                    body = function(platform, definition)
                bodies.append(body)
            core = (source_root / CORE).read_text()
            bodies.append(core[:core.index('#include')] + function(core, 'void power_control_term('))
            header = (source_root / HEADER).read_text()
            context = header[:header.index('#ifndef')] + structure(header, 'rk_context') + '\n' + structure(header, 'kbase_rk_monitor_guard')
            (build / 'ledger_context.inc').write_text(context)
            state = structure((source_root / DEFS).read_text(), 'kbase_opp_ref_state')
            (build / 'ledger_opp_state.inc').write_text(state)
            (build / 'regulator_power.inc').write_text(platform[:platform.index('#include')] + '\n' + '\n'.join(bodies))
            extracted[variant] = dict(context=hashlib.sha256(context.encode()).hexdigest(),
                state=hashlib.sha256(state.encode()).hexdigest(), functions=[hashlib.sha256(body.encode()).hexdigest() for body in bodies])
            binary = build / 'ledger'
            subprocess.run(['cc', '-std=gnu11', '-O0', '-g', '-Wall', '-Wextra', '-Werror',
                '-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-fno-pie', '-no-pie', '-pthread',
                *(['-DG17_LEDGER_SOURCE=1'] if variant == 'patched' else []),
                '-I' + str(build), str(harness), '-o', str(binary)], check=True, timeout=60)
            results[variant] = []
            for case in cases:
                done = subprocess.run([str(binary), *map(str, case)], text=True, capture_output=True, timeout=15,
                    env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
                if done.returncode or done.stderr:
                    raise RuntimeError(f'{variant}/{case}: exit={done.returncode}: {done.stderr}')
                row = json.loads(done.stdout)
                negative = case[0].startswith(('enable', 'clock', 'resume', 'rollback')) or case[0] == 'held-before-clock-fail'
                assert row['result'] == (-5 if negative else 1), row
                results[variant].append(row)
    assert any(row['retry'] and max(row['peak_enables']) > 1 for row in results['control'])
    assert any(row['scenario'].startswith('transient') and not row['retry'] and row['active_puts'] for row in results['control'])
    assert all(max(row['peak_enables']) <= 1 and not row['invalid_disables'] for row in results['patched'])
    assert any(row['active_puts'] and row['mask_at_logical_free'] for row in results['patched'] if not row['retry'])
    assert all(hashlib.sha256((args.source_root / name).read_bytes()).hexdigest() == digest for name, digest in hashes.items())
    assert all(hashlib.sha256(path.read_bytes()).hexdigest() == patch_hashes[path.name] for path in patches)
    assert all(hashlib.sha256(path.read_bytes()).hexdigest() == actors[path.name] for path in (harness, Path(__file__)))
    print(json.dumps(dict(source_sha256=hashes, patches_sha256=patch_hashes, actors_sha256=actors,
        extracted_sha256=extracted, results=results, driver_init_executed=False,
        persistent_teardown_accepted=False, kernel_abi_accepted=False, hardware_accepted=False), indent=2))


if __name__ == '__main__':
    main()
