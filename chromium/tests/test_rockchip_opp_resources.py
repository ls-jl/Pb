# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Execute actual Rockchip OPP setup and final OPP kref cleanup under faults."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from test_opp_safe_release import INPUTS, CORE, PRIVATE
from test_g17_opp_power import function
from test_g17_opp_references import structure
from test_opp_managed_release import enum, PATCHES

PROJECT = Path(__file__).resolve().parents[2]
SOC = 'drivers/soc/rockchip/rockchip_opp_select.c'
HEADER = 'include/soc/rockchip/rockchip_opp_select.h'
SOURCES = dict(INPUTS, **{
    SOC: '6ba7e45eac732e8ee6d818b1d2259bf4437a8d8781b7f401f12c8a2cdac95721',
    HEADER: 'c5a5698cc949c04fc8df0fad54b1d870400dce35c088abd851ffa2bc730c3abe'})
PATCH = '0003-rockchip-release-opp-initialization-references.patch'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--work-dir', type=Path)
    args = parser.parse_args()
    hashes = {name: sha(args.source_root / name) for name in SOURCES}
    if hashes != SOURCES:
        raise ValueError('Requires the pinned non-Android Rockchip/OPP source and headers')
    patches = [PROJECT / 'chromium/kernel-patches' / name for name in (*PATCHES, PATCH)]
    patch_sha = {path.name: sha(path) for path in patches}
    harness = Path(__file__).with_name('rockchip_opp_resources_test.c')
    boundary = Path(__file__).with_name('opp_managed_fixture.h')
    actors = [harness, boundary, Path(__file__), Path(__file__).with_name('test_opp_managed_release.py'),
        Path(__file__).with_name('test_opp_safe_release.py'), Path(__file__).with_name('test_g17_opp_power.py'),
        Path(__file__).with_name('test_g17_opp_references.py')]
    actor_sha = {path.name: sha(path) for path in actors}
    cases = [(name, count, 0, suffix) for count in range(4) for suffix in (0, 1)
             for name in ('normal', 'no-info', 'missing-node', 'opp-fail', 'mbist')]
    cases += [(name, count, at, 1) for count in (1, 2, 3) for at in range(count)
              for name in ('clock-get', 'action-oom', 'bulk-fail')]
    cases += [('array-oom', count, 0, 1) for count in (1, 2, 3)]
    cases += [(name, count, 0, 1) for count in range(4)
              for name in ('property-oom', 'external-name', 'borrowed-tail', 'explicit-put')]
    results, extracted = {}, {}
    with tempfile.TemporaryDirectory(prefix='pen-rockchip-opp-', dir=args.work_dir) as temporary:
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
                'static void _opp_table_kref_release(', 'void dev_pm_opp_put_opp_table(',
                'struct opp_table *dev_pm_opp_set_prop_name(', 'void dev_pm_opp_put_prop_name(')
            start = core.index('LIST_HEAD(opp_tables);')
            bodies = [core[:core.index('#include')], core[start:core.index('static struct opp_device *_find_opp_dev(', start)]]
            functions = {name: function(core, name) for name in definitions}
            for name, body in functions.items():
                if name == 'static void _opp_table_kref_release(':
                    body = '#pragma GCC diagnostic push\n#pragma GCC diagnostic ignored "-Wsign-compare"\n' + body + '\n#pragma GCC diagnostic pop\n'
                bodies.append(body)
            soc_functions = {name: function(soc, name) for name in (
                'struct opp_table *rockchip_set_opp_prop_name(', 'int rockchip_init_opp_table(',
                'static void rockchip_adjust_opp_by_mbist_vmin(')}
            if variant == 'patched':
                soc_functions['static void rockchip_opp_put_clk('] = function(soc, 'static void rockchip_opp_put_clk(')
            soc_unit = soc[:soc.index('#include')]
            if variant == 'patched':
                soc_unit += '\n' + soc_functions['static void rockchip_opp_put_clk(']
            # This unchanged stock six-byte formatter already warns for arbitrary ints.
            soc_unit += '\n#pragma GCC diagnostic push\n#pragma GCC diagnostic ignored "-Wformat-truncation"\n'
            soc_unit += soc_functions['struct opp_table *rockchip_set_opp_prop_name(']
            soc_unit += '\n#pragma GCC diagnostic pop\n'
            soc_unit += '\n' + soc_functions['static void rockchip_adjust_opp_by_mbist_vmin(']
            soc_unit += '\n' + soc_functions['int rockchip_init_opp_table(']
            (build / 'opp_managed_types.inc').write_text(types)
            (build / 'opp_managed_functions.inc').write_text('\n'.join(bodies))
            (build / 'rockchip_opp_types.inc').write_text(structure(header, 'rockchip_opp_data') + '\n' + structure(header, 'rockchip_opp_info'))
            (build / 'rockchip_opp_functions.inc').write_text(soc_unit)
            extracted[variant] = {name: hashlib.sha256(body.encode()).hexdigest()
                                  for name, body in dict(functions, **soc_functions).items()}
            binary = build / 'resources'
            subprocess.run(['cc', '-std=gnu11', '-O0', '-g', '-Wall', '-Wextra', '-Werror',
                '-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-fno-pie', '-no-pie', '-pthread',
                *(['-DRK_OPP_RESOURCES_PATCHED=1'] if variant == 'patched' else []),
                '-I' + str(build), str(harness), '-o', str(binary)], check=True, timeout=60)
            results[variant] = []
            variant_cases = cases + ([('mbist-busy', count, 0, 1) for count in range(4)] if variant == 'patched' else [])
            for case in variant_cases:
                done = subprocess.run([str(binary), *map(str, case)], text=True, capture_output=True, timeout=15,
                    env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
                if done.returncode or done.stderr:
                    raise RuntimeError(f'{variant}/{case}: exit={done.returncode}: {done.stderr}')
                results[variant].append(json.loads(done.stdout))
    assert any(row['leaked_tables'] for row in results['control'])
    assert any(row['leaked_clocks'] for row in results['control'])
    assert all(not row['leaked_tables'] and not row['leaked_clocks'] for row in results['patched'])
    assert all(sha(args.source_root / name) == digest for name, digest in hashes.items())
    assert all(sha(path) == patch_sha[path.name] for path in patches)
    assert all(sha(path) == actor_sha[path.name] for path in actors)
    print(json.dumps(dict(source_sha256=hashes, patches_sha256=patch_sha, actors_sha256=actor_sha,
        functions_sha256=extracted, results=results, real_table_destruction=True,
        devres_instrumented=True, kernel_io_executed=False, g17_integrated=False,
        kernel_abi_accepted=False, hardware_accepted=False), indent=2))


if __name__ == '__main__':
    main()
