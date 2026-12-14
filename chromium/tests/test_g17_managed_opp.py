# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Run the real managed G17 broker/init/term together with the patched OPP core."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import tempfile

from test_opp_safe_release import INPUTS, CORE, PRIVATE
from test_opp_managed_release import enum
from test_g17_opp_power import function
from test_g17_opp_references import structure, CORE as DRIVER, DEFS, DEVFREQ

PROJECT = Path(__file__).resolve().parents[2]
ENTRY = PROJECT / 'chromium/scripts/compile_g17_candidate.py'
SPEC = importlib.util.spec_from_file_location('managed_g17_build_policy', ENTRY)
POLICY = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(POLICY)
SOC_HEADER = 'include/soc/rockchip/rockchip_opp_select.h'
FREQ_HEADER = 'drivers/gpu/arm/bifrost/backend/gpu/mali_kbase_devfreq.h'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--work-dir', type=Path)
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    source = args.source_root.resolve()

    def git(*command):
        return subprocess.check_output(['git', '-C', str(source), *command], text=True).strip()

    if git('rev-parse', 'HEAD') != POLICY.REVISION or git('status', '--porcelain', '--untracked-files=all'):
        raise ValueError('Requires the exact clean non-Android reference tree')
    hashes = {name: sha(source / name) for name in INPUTS}
    if hashes != INPUTS:
        raise ValueError('Requires the pinned real OPP source/headers')
    for name in (DRIVER, DEFS, DEVFREQ, FREQ_HEADER, SOC_HEADER, 'drivers/opp/of.c'):
        hashes[name] = sha(source / name)
    patches = [PROJECT / 'chromium/kernel-patches' / name for name in POLICY.ROCKCHIP_OPP_PATCHES]
    patches += [PROJECT / 'chromium/driver-patches' / name for name in POLICY.MANAGED_DRIVER_PATCHES]
    patch_sha = {path.name: sha(path) for path in patches}
    harness = Path(__file__).with_name('g17_managed_opp_test.c')
    boundary = Path(__file__).with_name('opp_managed_fixture.h')
    actors = [harness, boundary, ENTRY, Path(__file__), *[Path(__file__).with_name(name) for name in (
        'test_opp_safe_release.py', 'test_opp_managed_release.py', 'test_g17_opp_power.py', 'test_g17_opp_references.py')]]
    actor_sha = {str(path.relative_to(PROJECT)): sha(path) for path in actors}
    cases = [(name, supplies, clocks, 0, 0) for supplies in (0, 1, 2) for clocks in (0, 1, 2, 4)
        for name in ('normal', 'repeat', 'same-initial', 'borrowed-tail', 'module-going', 'concurrent-close')]
    cases += [(name, supplies, 2, 0, 0) for supplies in (1, 2)
        for name in ('voltage-fail', 'rate-fail', 'bandwidth-fail', 'nested', 'foreign', 'map-oom', 'preexisting')]
    cases += [('committed-fail', supplies, 2, 0, mask) for supplies in (1, 2) for mask in range(1, 1 << supplies)]
    cases += [('rollback-fail', supplies, 2, 0, mask) for supplies in (1, 2) for mask in range(1 << supplies)]
    cases += [('enable-fail', supplies, 2, index, 0) for supplies in (1, 2) for index in range(supplies)]
    cases += [('enable-fail', 2, 2, 1, 1)]
    cases += [(name, supplies, 2, index, 0) for supplies in (1, 2) for index in range(supplies)
        for name in ('reg-defer', 'reg-io', 'core-reg-defer')]
    cases += [(name, supplies, 4, index, 0) for supplies in (0, 1, 2) for index in range(4)
        for name in ('clock-defer', 'clock-io', 'prepare-fail')]
    cases += [(name, supplies, 2, 0, 0) for supplies in (0, 1, 2) for name in ('core-clock', 'opp-add-fail')]
    cases += [('opp-residual-fail', supplies, 2, 0, 0) for supplies in (1, 2)]
    results = {}
    with tempfile.TemporaryDirectory(prefix='pen-g17-managed-', dir=args.work_dir) as temporary:
        root = Path(temporary)
        module = root / POLICY.BIFROST
        module.parent.mkdir(parents=True)
        shutil.copytree(source / POLICY.BIFROST, module, symlinks=True)
        for name in hashes:
            destination = root / name
            if not destination.exists():
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source / name, destination)
        soc = Path('drivers/soc/rockchip/rockchip_opp_select.c')
        (root / soc).parent.mkdir(parents=True)
        shutil.copy2(source / soc, root / soc)
        for patch in patches:
            subprocess.run(['git', 'apply', '--check', '--whitespace=error-all', str(patch)], cwd=root, check=True)
            subprocess.run(['git', 'apply', '--whitespace=error-all', str(patch)], cwd=root, check=True)
        core, private = (root / CORE).read_text(), (root / PRIVATE).read_text()
        public, api = (root / 'include/linux/pm_opp.h').read_text(), (root / 'include/linux/pm_opp_safe.h').read_text()
        driver, frequency = (root / DRIVER).read_text(), (root / DEVFREQ).read_text()
        defs, soc_header = (root / DEFS).read_text(), (root / SOC_HEADER).read_text()
        assert '#define BASE_MAX_NR_CLOCKS_REGULATORS (4)' in defs
        of = (root / 'drivers/opp/of.c').read_text()
        types = private[:private.index('#ifndef')]
        types += '\n' + next(line for line in api.splitlines() if line.startswith('#define DEV_PM_OPP_RELEASE_PATH_MAX '))
        types += '\n' + enum(public, 'dev_pm_opp_event')
        types += '\n' + '\n'.join(structure(public, name) for name in ('dev_pm_opp_icc_bw', 'dev_pm_opp_supply', 'dev_pm_opp_info', 'dev_pm_set_opp_data'))
        types += '\n' + enum(private, 'opp_table_access')
        types += '\n' + '\n'.join(structure(private, name) for name in ('opp_device', 'dev_pm_opp', 'opp_table'))
        definitions = (
            'static struct opp_device *_find_opp_dev(', 'static struct opp_table *_find_opp_table_unlocked(',
            'struct opp_table *_find_opp_table(', 'static void _remove_opp_dev(',
            'static struct opp_device *_add_opp_dev_unlocked(', 'struct opp_device *_add_opp_dev(',
            'static struct opp_table *_allocate_opp_table(', 'void _get_opp_table_kref(',
            'static struct opp_table *_opp_get_opp_table(', 'struct opp_table *dev_pm_opp_get_opp_table(',
            'struct opp_table *dev_pm_opp_get_opp_table_indexed(',
            'static void _opp_table_kref_release(', 'void dev_pm_opp_put_opp_table(',
            'static int _allocate_set_opp_data(', 'static void _free_set_opp_data(', 'static int _opp_setup_regulators(',
            'struct opp_table *dev_pm_opp_set_regulators(', 'void dev_pm_opp_put_regulators(',
            'struct opp_table *dev_pm_opp_register_set_opp_helper(', 'void dev_pm_opp_unregister_set_opp_helper(',
            'int dev_pm_opp_check_regulator_release(', 'static int _opp_publish_regulator_release(',
            'static int _opp_return_regulator_handles(', 'int dev_pm_opp_put_regulators_safe(',
            'static int _opp_claim_regulators_locked(', 'struct opp_table *dev_pm_opp_manage_regulators(',
            'int dev_pm_opp_finish_managed_regulators(', 'static void _opp_kref_release(',
            'static void _opp_kref_release_unlocked(', 'static void _opp_kref_release_locked(',
            'void dev_pm_opp_get(', 'void dev_pm_opp_put(', 'static void dev_pm_opp_put_unlocked(',
            'bool _opp_remove_all_static(', 'void dev_pm_opp_remove_table(', 'struct dev_pm_opp *_opp_allocate(',
            'int _get_opp_count(', 'int dev_pm_opp_get_opp_count(',
            'static int _set_opp_custom(', 'int dev_pm_opp_set_rate(')
        start = core.index('LIST_HEAD(opp_tables);')
        bodies = [core[:core.index('#include')], core[start:core.index('static struct opp_device *_find_opp_dev(', start)]]
        kernel = {name: function(core, name) for name in definitions}
        for name, body in kernel.items():
            if name == 'static void _opp_table_kref_release(':
                body = '#pragma GCC diagnostic push\n#pragma GCC diagnostic ignored "-Wsign-compare"\n' + body + '\n#pragma GCC diagnostic pop\n'
            bodies.append(body)
        for name in ('int dev_pm_opp_of_add_table(', 'void dev_pm_opp_of_remove_table('):
            kernel[name] = function(of, name)
            bodies.append(kernel[name])
        g17_types = '\n'.join(structure(soc_header, name) for name in ('rockchip_opp_data', 'rockchip_opp_info'))
        g17_types += '\n' + structure(defs, 'kbase_opp_ref_state')
        g17 = {name: function(text, name) for text, name in (
            (frequency, 'static int kbase_devfreq_set_opp_rate('), (frequency, 'int kbase_devfreq_opp_helper('),
            (driver, 'int power_control_init('), (driver, 'void power_control_term('))}
        g17_unit = '\n'.join(text[:text.index('#include')] for text in (driver, frequency))
        g17_unit += '\n' + structure(frequency, 'kbase_opp_transition') + '\n' + '\n'.join(g17.values())
        build = root / 'host'
        build.mkdir()
        (build / 'opp_managed_types.inc').write_text(types)
        (build / 'opp_managed_functions.inc').write_text('\n'.join(bodies))
        (build / 'g17_managed_types.inc').write_text(g17_types)
        (build / 'g17_managed_functions.inc').write_text(g17_unit)
        for platform in ('generic', 'rockchip'):
            binary = build / platform
            subprocess.run(['cc', '-std=gnu11', '-O0', '-g', '-Wall', '-Wextra', '-Werror',
                '-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-fno-pie', '-no-pie', '-pthread',
                *(['-DCONFIG_ARCH_ROCKCHIP=1'] if platform == 'rockchip' else []),
                '-I' + str(build), str(harness), '-o', str(binary)], check=True, timeout=60)
            results[platform] = []
            for case in cases:
                done = subprocess.run([str(binary), *map(str, case)], text=True, capture_output=True, timeout=15,
                    env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1:print_stacktrace=1'))
                if done.returncode or done.stderr:
                    raise RuntimeError(f'{platform}/{case}: exit={done.returncode}: {done.stderr}')
                results[platform].append(json.loads(done.stdout))
        # This checks the actual compile-time gate, not a whole alternate kernel.
        start = defs.index('#if defined(CONFIG_MALI_BIFROST_DEVFREQ) && defined(CONFIG_PM_OPP)')
        gate = defs[start:defs.index('\n/**', start)]
        guard_root = root / 'guard'
        (guard_root / 'linux').mkdir(parents=True)
        gate_file = guard_root / 'gate.c'
        guard_results = []
        required = ('CONFIG_MALI_BIFROST_DEVFREQ', 'CONFIG_PM_OPP', 'CONFIG_REGULATOR', 'CONFIG_OF')
        for revision, missing in ((2, None), (1, None), (None, None), *[(2, name) for name in required]):
            header = '#define DEV_PM_OPP_MANAGED_REGULATOR_RELEASE ' + str(revision) if revision else '/* no managed API */'
            (guard_root / 'linux/pm_opp_safe.h').write_text(header + '\n')
            preamble = '#define KERNEL_VERSION(a,b,c) (((a)<<16)|((b)<<8)|(c))\n#define LINUX_VERSION_CODE KERNEL_VERSION(5,10,160)\n'
            preamble += '\n'.join('#define ' + name + ' 1' for name in required if name != missing) + '\n'
            gate_file.write_text(preamble + gate)
            done = subprocess.run(['cc', '-E', '-I' + str(guard_root), str(gate_file)], text=True,
                                  capture_output=True, timeout=15)
            accepted = revision == 2 and not missing
            if (done.returncode == 0) != accepted or (not accepted and '#error' not in done.stderr):
                raise RuntimeError('Actual managed API/config gate disagrees: ' + done.stderr)
            guard_results.append(dict(revision=revision, missing_config=missing, accepted=accepted))
    assert all(not row['active_puts'] and not row['module_refs'] for rows in results.values() for row in rows)
    assert any(row['retained'] and row['close'] for row in results['rockchip'])
    assert all(sha(source / name) == digest for name, digest in hashes.items())
    assert git('rev-parse', 'HEAD') == POLICY.REVISION and not git('status', '--porcelain', '--untracked-files=all')
    assert all(sha(path) == patch_sha[path.name] for path in patches)
    assert all(sha(path) == actor_sha[str(path.relative_to(PROJECT))] for path in actors)
    print(json.dumps(dict(source_revision=POLICY.REVISION, source_sha256=hashes, patches_sha256=patch_sha,
        actors_sha256=actor_sha, functions_sha256={name: hashlib.sha256(body.encode()).hexdigest()
            for name, body in dict(kernel, **g17).items()}, results=results,
        actual_gate_sha256=hashlib.sha256(gate.encode()).hexdigest(), api_guard_cases=guard_results,
        real_static_removal_and_table_release=True, supplier_and_dt_instrumented=True,
        physical_gpu_tested=False, kernel_abi_accepted=False, hardware_accepted=False), indent=2))


if __name__ == '__main__':
    main()
