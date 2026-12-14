# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Fault-test real Rockchip calibration snapshots, lookup and node lifetimes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import tempfile

from test_rockchip_opp_resources import PROJECT, SOURCES, SOC, HEADER, PATCH, sha
from test_opp_safe_release import CORE, PRIVATE
from test_opp_managed_release import enum, PATCHES
from test_g17_opp_power import function
from test_g17_opp_references import structure

LATEST = '0004-rockchip-bound-calibration-snapshots-and-error-lookups.patch'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--work-dir', type=Path)
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    hashes = {name: sha(args.source_root / name) for name in SOURCES}
    if hashes != SOURCES:
        raise ValueError('Requires the pinned non-Android Rockchip/OPP source and headers')
    patches = [PROJECT / 'chromium/kernel-patches' / name for name in (*PATCHES, PATCH, LATEST)]
    patch_sha = {path.name: sha(path) for path in patches}
    harness = Path(__file__).with_name('rockchip_opp_calibration_test.c')
    boundary = Path(__file__).with_name('opp_managed_fixture.h')
    actors = [harness, boundary, Path(__file__), *[Path(__file__).with_name(name) for name in (
        'test_rockchip_opp_resources.py', 'test_opp_managed_release.py', 'test_opp_safe_release.py',
        'test_g17_opp_power.py', 'test_g17_opp_references.py')]]
    actor_sha = {path.name: sha(path) for path in actors}
    ordinary = [(op, name, rails, 0) for rails in (1, 2)
        for op in ('snapshot', 'calibrate') for name in (
            'normal', 'repeat', 'parse-fail', 'allocation-fail', 'none-available')]
    ordinary += [('snapshot', 'retry-fail', rails, 0) for rails in (1, 2)]
    ordinary += [(op, 'busy', rails, 0) for rails in (1, 2) for op in ('snapshot', 'calibrate')]
    ordinary += [('calibrate', name, rails, at) for rails in (1, 2) for at in range(3)
                 for name in ('voltage-fail', 'clock-fail')]
    ordinary += [('calibrate', name, rails, 0) for rails in (1, 2) for name in ('measurement-fail', 'reorder')]
    ordinary += [('length', name, rails, 0) for rails in (1, 2) for name in ('normal', 'missing-node')]
    ordinary += [('length', 'property-fail', rails, at) for rails in (1, 2) for at in range(3)]
    ordinary += [(op, 'normal', rails, 0) for rails in (1, 2) for op in ('irdrop', 'otp')]
    failures = [(op, 'busy', rails, 0) for rails in (1, 2) for op in ('length', 'irdrop', 'otp')]
    failures += [(op, 'late-busy', rails, 0) for rails in (1, 2) for op in ('snapshot', 'calibrate')]
    failures += [('calibrate', 'late-busy-second', rails, 0) for rails in (1, 2)]
    failures += [('snapshot', name, rails, 0) for rails in (1, 2) for name in ('no-supplies', 'stale-count')]
    failures += [('calibrate', 'new-entry', rails, 0) for rails in (1, 2)]
    failures += [('length', 'bad-clock', rails, 0) for rails in (1, 2)]
    results, extracted = {}, {}
    with tempfile.TemporaryDirectory(prefix='pen-rockchip-calibration-', dir=args.work_dir) as temporary:
        root = Path(temporary)
        control, patched = root / 'control', root / 'patched'
        for name in SOURCES:
            path = control / name
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(args.source_root / name, path)
        for patch in patches[:-1]:
            subprocess.run(['git', 'apply', '--check', '--whitespace=error-all', str(patch)], cwd=control, check=True)
            subprocess.run(['git', 'apply', '--whitespace=error-all', str(patch)], cwd=control, check=True)
        shutil.copytree(control, patched)
        subprocess.run(['git', 'apply', '--check', '--whitespace=error-all', str(patches[-1])], cwd=patched, check=True)
        subprocess.run(['git', 'apply', '--whitespace=error-all', str(patches[-1])], cwd=patched, check=True)
        for variant, source in (('control', control), ('patched', patched)):
            build = root / variant / 'host'
            build.mkdir()
            core, private = (source / CORE).read_text(), (source / PRIVATE).read_text()
            public, api = (source / 'include/linux/pm_opp.h').read_text(), (source / 'include/linux/pm_opp_safe.h').read_text()
            soc, header = (source / SOC).read_text(), (source / HEADER).read_text()
            types = private[:private.index('#ifndef')]
            types += '\n' + next(line for line in api.splitlines() if line.startswith('#define DEV_PM_OPP_RELEASE_PATH_MAX '))
            types += '\n' + enum(public, 'dev_pm_opp_event')
            types += '\n' + '\n'.join(structure(public, name) for name in ('dev_pm_opp_supply', 'dev_pm_opp_info', 'dev_pm_set_opp_data'))
            types += '\n' + enum(private, 'opp_table_access')
            types += '\n' + '\n'.join(structure(private, name) for name in ('opp_device', 'dev_pm_opp', 'opp_table'))
            definitions = (
                'static struct opp_device *_find_opp_dev(', 'static struct opp_table *_find_opp_table_unlocked(',
                'struct opp_table *_find_opp_table(', 'static void _remove_opp_dev(',
                'static struct opp_device *_add_opp_dev_unlocked(', 'struct opp_device *_add_opp_dev(',
                'static struct opp_table *_allocate_opp_table(', 'void _get_opp_table_kref(',
                'static struct opp_table *_opp_get_opp_table(', 'struct opp_table *dev_pm_opp_get_opp_table(',
                'int _get_opp_count(', 'int dev_pm_opp_get_opp_count(',
                'static void _opp_table_kref_release(', 'void dev_pm_opp_put_opp_table(',
                'static int _allocate_set_opp_data(', 'static void _free_set_opp_data(',
                'static int _opp_setup_regulators(', 'struct opp_table *dev_pm_opp_set_regulators(',
                'void dev_pm_opp_put_regulators(')
            start = core.index('LIST_HEAD(opp_tables);')
            bodies = [core[:core.index('#include')], core[start:core.index('static struct opp_device *_find_opp_dev(', start)]]
            functions = {name: function(core, name) for name in definitions}
            for name, body in functions.items():
                if name == 'static void _opp_table_kref_release(':
                    body = '#pragma GCC diagnostic push\n#pragma GCC diagnostic ignored "-Wsign-compare"\n' + body + '\n#pragma GCC diagnostic pop\n'
                bodies.append(body)
            soc_functions = {name: function(soc, name) for name in (
                'static int rockchip_init_pvtpll_info(', 'static int rockchip_pvtpll_set_volt(',
                'static int rockchip_pvtpll_set_clk(', 'void rockchip_pvtpll_calibrate_opp(',
                'void rockchip_pvtpll_add_length(', 'static int rockchip_adjust_opp_by_irdrop(',
                'static void rockchip_adjust_opp_by_otp(')}
            soc_types = '\n'.join(structure(header, name) for name in ('rockchip_opp_data', 'pvtpll_opp_table', 'rockchip_opp_info'))
            soc_types += '\n' + structure(soc, 'sel_table')
            packed_start = soc.index('struct otp_opp_info {')
            packed_end = soc.index('} __packed;', packed_start) + len('} __packed;')
            soc_types += '\n' + soc[packed_start:packed_end]
            for name in ('OPP_ADD_LENGTH', 'OPP_LENGTH_MASK', 'OPP_LENGTH_SHIFT'):
                soc_types += '\n' + next(line for line in header.splitlines() if line.startswith('#define ' + name))
            soc_types += '\n' + next(line for line in soc.splitlines() if line.startswith('#define SEL_TABLE_END'))
            soc_unit = soc[:soc.index('#include')]
            for name, body in soc_functions.items():
                if variant == 'control' and name in ('void rockchip_pvtpll_calibrate_opp(', 'static int rockchip_adjust_opp_by_irdrop('):
                    # Pinned old signed-step and int/u32 property-call warnings only.
                    body = '#pragma GCC diagnostic push\n#pragma GCC diagnostic ignored "-Wsign-compare"\n#pragma GCC diagnostic ignored "-Wpointer-sign"\n' + body + '\n#pragma GCC diagnostic pop\n'
                soc_unit += '\n' + body
            (build / 'opp_managed_types.inc').write_text(types)
            (build / 'opp_managed_functions.inc').write_text('\n'.join(bodies))
            (build / 'rockchip_calibration_types.inc').write_text(soc_types)
            (build / 'rockchip_calibration_functions.inc').write_text(soc_unit)
            extracted[variant] = {name: hashlib.sha256(body.encode()).hexdigest()
                                  for name, body in dict(functions, **soc_functions).items()}
            binary = build / 'calibration'
            subprocess.run(['cc', '-std=gnu11', '-O0', '-g', '-Wall', '-Wextra', '-Werror',
                '-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-fno-pie', '-no-pie', '-pthread',
                *(['-DRK_CALIBRATION_PATCHED=1'] if variant == 'patched' else []),
                '-I' + str(build), str(harness), '-o', str(binary)], check=True, timeout=60)
            results[variant] = []
            for case in ordinary + failures:
                done = subprocess.run([str(binary), *map(str, case)], text=True, capture_output=True, timeout=15,
                    env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',
                             UBSAN_OPTIONS='halt_on_error=1:print_stacktrace=1'))
                if variant == 'control' and case in failures:
                    if not done.returncode or ('AddressSanitizer' not in done.stderr and 'runtime error:' not in done.stderr):
                        raise RuntimeError(f'Control must expose actual bad lookup/dimensions: {case}: {done.stderr}')
                    results[variant].append(dict(operation=case[0], scenario=case[1], rails=case[2],
                        rejected=True, diagnostic=done.stderr.strip()))
                    continue
                if done.returncode or done.stderr:
                    raise RuntimeError(f'{variant}/{case}: exit={done.returncode}: {done.stderr}')
                results[variant].append(json.loads(done.stdout))
    assert any(row.get('lost_arrays', 0) for row in results['control'])
    assert any(row.get('node_refs', 0) for row in results['control'])
    assert any(row.get('misassigned_rows', 0) for row in results['control'])
    assert all(not row['lost_arrays'] and not row['node_refs'] and not row['misassigned_rows'] for row in results['patched'])
    assert all(sha(args.source_root / name) == digest for name, digest in hashes.items())
    assert all(sha(path) == patch_sha[path.name] for path in patches)
    assert all(sha(path) == actor_sha[path.name] for path in actors)
    print(json.dumps(dict(source_sha256=hashes, patches_sha256=patch_sha, actors_sha256=actor_sha,
        functions_sha256=extracted, results=results, real_table_destruction=True,
        devres_instrumented=True, kernel_io_executed=False, g17_integrated=False,
        kernel_abi_accepted=False, hardware_accepted=False), indent=2))


if __name__ == '__main__':
    main()
