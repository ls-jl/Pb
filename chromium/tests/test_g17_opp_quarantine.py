# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Test actual OPP rollback retention after real heap destruction of kbdev."""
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
from test_g17_regulator_quarantine import PATCH_NAMES as PREVIOUS_PATCHES

PROJECT = Path(__file__).resolve().parents[2]
FREQ_HEADER = 'drivers/gpu/arm/bifrost/backend/gpu/mali_kbase_devfreq.h'
PATCH_NAMES = (*PREVIOUS_PATCHES, '0010-g17-retain-opp-rollback-outside-kbdev.patch')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--work-dir', type=Path)
    args = parser.parse_args()
    accepted = dict(INPUTS, **EXTRA, **{HEADER: {HEADER_SHA}, FREQ_HEADER: {
        'dd8a776d498da5f1203bfed028e209be0d77838ba0374bad54def02fd03dc84f'}})
    accepted[DEVFREQ] = {'ca4456f9abaf0b72c4611bdac0e8b4d2d0733a578eaa7466077f124bc7d6e6c5'}
    hashes = {name: sha(args.source_root / name) for name in accepted}
    if any(value not in accepted[name] for name, value in hashes.items()):
        raise ValueError('Requires the matched migrated g17/thermal and OPP layout')
    patches = [PROJECT / 'chromium/driver-patches' / name for name in PATCH_NAMES]
    patch_hashes = {path.name: sha(path) for path in patches}
    harness = Path(__file__).with_name('g17_opp_quarantine_test.c')
    shared = Path(__file__).with_name('g17_opp_reference_test.c')
    actors = [harness, shared, Path(__file__), Path(__file__).with_name('test_g17_opp_power.py'),
              Path(__file__).with_name('test_g17_opp_references.py')]
    actor_hashes = {path.name: sha(path) for path in actors}
    cases = [(name, count, recover) for count in (1, 2) for recover in (0, 1) for name in (
        'normal', 'bandwidth', 'rollback-persist', 'rollback-partial0', 'rollback-partial1',
        'oom', 'oom-retry', 'going', 'no-state', 'enable0', 'nested', 'foreign', 'concurrent-close',
        'late-voltage', 'late-clock', 'late-bandwidth', 'committed-disable')
        if name != 'rollback-partial1' or count == 2]
    cases += [('enable1', 2, recover) for recover in (0, 1)]
    results, extracted = {}, {}
    with tempfile.TemporaryDirectory(prefix='pen-g17-opp-quarantine-', dir=args.work_dir) as temporary:
        root = Path(temporary)
        control, patched = root / 'control', root / 'patched'
        for name in accepted:
            path = control / name
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(args.source_root / name, path)
        for patch in patches[:-1]:
            subprocess.run(['git', 'apply', '--check', '--whitespace=error-all', str(patch)], cwd=control, check=True)
            subprocess.run(['git', 'apply', '--whitespace=error-all', str(patch)], cwd=control, check=True)
        shutil.copytree(control, patched)
        subprocess.run(['git', 'apply', '--check', '--whitespace=error-all', str(patches[-1])], cwd=patched, check=True)
        subprocess.run(['git', 'apply', '--whitespace=error-all', str(patches[-1])], cwd=patched, check=True)
        opp = (args.source_root / 'drivers/opp/core.c').read_text()
        kernel = [function(opp, name) for name in (
            'static int _set_opp_voltage(', 'static inline int _generic_set_opp_clk_only(',
            'static int _generic_set_opp_regulator(', 'static int _set_opp_bw(',
            'static int _set_opp_custom(', 'static int _opp_set_rate_zero(',
            'int dev_pm_opp_set_rate(', 'void dev_pm_opp_put_regulators(')]
        for variant, source_root in (('control', control), ('patched', patched)):
            build = root / ('build-' + variant)
            build.mkdir()
            device, driver = (source_root / CORE).read_text(), (source_root / DEVFREQ).read_text()
            defs = (source_root / DEFS).read_text()
            state = structure(defs, 'kbase_opp_ref_state')
            if variant == 'patched':
                state = structure(defs, 'kbase_opp_quarantine') + '\n' + state
            bodies = [text[:text.index('#include')] for text in (device, driver, opp)]
            if variant == 'patched':
                start = device.index('#if MALI_OPP_REFERENCE_TRACKING\nstatic LIST_HEAD')
                bodies.append(device[start:device.index('\nint power_control_init(', start)])
            bodies += [structure(driver, 'kbase_opp_transition'),
                       function(driver, 'static int kbase_devfreq_set_opp_rate('),
                       function(driver, 'int kbase_devfreq_opp_helper('), *kernel,
                       function(device, 'void power_control_term(')]
            text = '\n'.join(bodies)
            (build / 'opp_ref_state.inc').write_text(state)
            (build / 'opp_reference.inc').write_text(text)
            extracted[variant] = dict(state=hashlib.sha256(state.encode()).hexdigest(),
                functions=[hashlib.sha256(body.encode()).hexdigest() for body in bodies])
            binary = build / 'opp-retention'
            subprocess.run(['cc', '-std=gnu11', '-O0', '-g', '-Wall', '-Wextra', '-Werror',
                '-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-fno-pie', '-no-pie', '-pthread',
                *(['-DG17_OPP_QUARANTINE_SOURCE=1'] if variant == 'patched' else []),
                '-I' + str(build), str(harness), '-o', str(binary)], check=True, timeout=60)
            results[variant] = []
            for case in cases:
                done = subprocess.run([str(binary), *map(str, case)], text=True, capture_output=True, timeout=15,
                    env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
                if done.returncode or done.stderr:
                    raise RuntimeError(f'{variant}/{case}: exit={done.returncode}: {done.stderr}')
                results[variant].append(json.loads(done.stdout))
    assert any(row['embedded_state_lost'] for row in results['control'])
    assert any(row['anchors'] and row['held'] for row in results['patched'])
    assert all(not row['embedded_state_lost'] and not row['lost_table_pointer'] for row in results['patched'])
    # Explicit unaccepted failure witness, never relabeled as a successful release.
    assert all(row['active_puts'] == row['supplies'] for row in results['patched'] if row['scenario'] == 'committed-disable')
    assert all(not row['active_puts'] for row in results['patched'] if row['scenario'] != 'committed-disable')
    assert all(sha(args.source_root / name) == digest for name, digest in hashes.items())
    assert all(sha(path) == patch_hashes[path.name] for path in patches)
    assert all(sha(path) == actor_hashes[path.name] for path in actors)
    print(json.dumps(dict(source_sha256=hashes, patches_sha256=patch_hashes, actors_sha256=actor_hashes,
        extracted_sha256=extracted, results=results, initializer_executed=False,
        rollback_failure_contained=True, committed_disable_failure_repaired=False,
        resource_cleanup_accepted=False, kernel_abi_accepted=False, hardware_accepted=False), indent=2))


if __name__ == '__main__':
    main()
