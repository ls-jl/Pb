# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Real OPP construction/ref teardown and kernel-managed ownership under faults."""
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

PROJECT = Path(__file__).resolve().parents[2]
PATCHES = ('0001-opp-quarantine-failed-exclusive-regulator-release.patch',
           '0002-opp-manage-registration-ownership-before-io.patch')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def enum(source, name):
    start = source.index('enum ' + name + ' {')
    return source[start:source.index('\n};', start) + 3]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--work-dir', type=Path)
    args = parser.parse_args()
    hashes = {name: sha(args.source_root / name) for name in INPUTS}
    if hashes != INPUTS:
        raise ValueError('Requires the exact matched 5.10.160 OPP source and headers')
    patches = [PROJECT / 'chromium/kernel-patches' / name for name in PATCHES]
    patch_sha = {path.name: sha(path) for path in patches}
    harness = Path(__file__).with_name('opp_managed_release_test.c')
    boundary = Path(__file__).with_name('opp_managed_fixture.h')
    actors = [harness, boundary, Path(__file__), Path(__file__).with_name('test_opp_safe_release.py'),
              Path(__file__).with_name('test_g17_opp_power.py'), Path(__file__).with_name('test_g17_opp_references.py')]
    actor_sha = {path.name: sha(path) for path in actors}
    cases = [(name, count, mask) for count in (1, 2, 3) for mask in range(1 << count)
             for name in ('normal', 'inactive', 'rollback', 'non-of', 'borrowed-tail', 'two-close')]
    cases += [(name, count, 0) for count in (1, 2, 3) for name in (
        'remaining-opps', 'drain-helper', 'bad-null', 'bad-count', 'bad-active',
        'bad-foreign', 'bad-committed', 'claim-race')]
    cases += [('bad-duplicate', count, 0) for count in (2, 3)]
    cases += [(name, count, mask) for count in (1, 2, 3) for mask in range(1 << count)
              for name in ('raw-normal', 'raw-inactive', 'raw-borrowed')]
    cases += [(name, count, 0) for count in (1, 2, 3) for name in (
        'front-oom', 'front-overflow', 'front-shared', 'front-long-path', 'front-reg0',
        'front-data-oom', 'front-helper', 'front-null-cookie', 'front-zero', 'front-huge',
        'front-existing', 'front-existing-empty', 'front-existing-opps', 'front-existing-enabled')]
    cases += [('front-reg1', count, 0) for count in (2, 3)]
    cases += [(name, count, mask) for count in (1, 2, 3) for mask in range(1 << count)
              for name in ('front-normal', 'front-reentrant')]
    extracted = {}
    results = []
    with tempfile.TemporaryDirectory(prefix='pen-opp-managed-', dir=args.work_dir) as temporary:
        root = Path(temporary)
        for name in INPUTS:
            destination = root / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(args.source_root / name, destination)
        for patch in patches:
            subprocess.run(['git', 'apply', '--check', '--whitespace=error-all', str(patch)], cwd=root, check=True)
            subprocess.run(['git', 'apply', '--whitespace=error-all', str(patch)], cwd=root, check=True)
        build = root / 'host'
        build.mkdir()
        core, private = (root / CORE).read_text(), (root / PRIVATE).read_text()
        public = (root / 'include/linux/pm_opp.h').read_text()
        api = (root / 'include/linux/pm_opp_safe.h').read_text()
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
            'static int _allocate_set_opp_data(', 'static void _free_set_opp_data(', 'static int _opp_setup_regulators(',
            'struct opp_table *dev_pm_opp_set_regulators(', 'struct opp_table *dev_pm_opp_register_set_opp_helper(',
            'void dev_pm_opp_unregister_set_opp_helper(', 'void dev_pm_opp_put_regulators(',
            'int dev_pm_opp_check_regulator_release(', 'static int _opp_publish_regulator_release(',
            'static int _opp_return_regulator_handles(', 'int dev_pm_opp_put_regulators_safe(',
            'static int _opp_claim_regulators_locked(', 'struct opp_table *dev_pm_opp_manage_regulators(',
            'int dev_pm_opp_finish_managed_regulators(',
            'static int _set_opp_custom(', 'int dev_pm_opp_set_rate(', 'int dev_pm_opp_set_bw(',
            'int dev_pm_opp_add(', 'static int _opp_set_availability(', 'int dev_pm_opp_adjust_voltage(')
        start = core.index('LIST_HEAD(opp_tables);')
        bodies = [core[:core.index('#include')], core[start:core.index('static struct opp_device *_find_opp_dev(', start)]]
        extracted = {name: function(core, name) for name in definitions}
        for name, body in extracted.items():
            if name == 'static void _opp_table_kref_release(':
                # Existing stock int/unsigned loops, not a waiver for new API code.
                body = '#pragma GCC diagnostic push\n#pragma GCC diagnostic ignored "-Wsign-compare"\n' + body + '\n#pragma GCC diagnostic pop\n'
            bodies.append(body)
        unit = '\n'.join(bodies)
        (build / 'opp_managed_types.inc').write_text(types)
        (build / 'opp_managed_functions.inc').write_text(unit)
        binary = build / 'managed-release'
        subprocess.run(['cc', '-std=gnu11', '-O0', '-g', '-Wall', '-Wextra', '-Werror',
            '-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-fno-pie', '-no-pie', '-pthread',
            '-I' + str(build), str(harness), '-o', str(binary)], check=True, timeout=60)
        for case in cases:
            done = subprocess.run([str(binary), *map(str, case)], text=True, capture_output=True, timeout=15,
                env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
            if done.returncode or done.stderr:
                raise RuntimeError(f'{case}: exit={done.returncode}: {done.stderr}')
            results.append(json.loads(done.stdout))
        include = root / 'header/linux'
        include.mkdir(parents=True)
        shutil.copy2(root / 'include/linux/pm_opp_safe.h', include / 'pm_opp_safe.h')
        (include / 'pm_opp.h').write_text('#include <stdbool.h>\n#include <stdint.h>\n#include <errno.h>\n'
            'typedef uint64_t u64;\nstruct device;\nstruct opp_table;\nstruct regulator;\nstruct dev_pm_set_opp_data;\n'
            '#define ERR_PTR(value) ((void *)(intptr_t)(value))\n')
        disabled = root / 'header-test.c'
        disabled.write_text('#include <linux/pm_opp_safe.h>\n#include <assert.h>\nint main(void) { u64 cookie=5;\n'
            'assert((intptr_t)dev_pm_opp_manage_regulators(0,0,0,0,&cookie)==-EOPNOTSUPP && !cookie);\n'
            'assert(dev_pm_opp_finish_managed_regulators(0,0,0)==-EOPNOTSUPP); return 0; }\n')
        subprocess.run(['cc', '-std=gnu11', '-Wall', '-Wextra', '-Werror', '-I' + str(include.parent),
                        str(disabled), '-o', str(root / 'header-test')], check=True, timeout=30)
        subprocess.run([str(root / 'header-test')], check=True, timeout=15)
        types_sha, unit_sha = hashlib.sha256(types.encode()).hexdigest(), hashlib.sha256(unit.encode()).hexdigest()
    assert all(sha(args.source_root / name) == digest for name, digest in hashes.items())
    assert all(sha(path) == patch_sha[path.name] for path in patches)
    assert all(sha(path) == actor_sha[path.name] for path in actors)
    print(json.dumps(dict(source_sha256=hashes, patches_sha256=patch_sha, actors_sha256=actor_sha,
        functions_sha256={name: hashlib.sha256(body.encode()).hexdigest() for name, body in extracted.items()},
        types_sha256=types_sha, compiled_unit_sha256=unit_sha, results=results,
        real_table_construction_and_destruction=True, kernel_io_executed=False,
        g17_integrated=False, kernel_abi_accepted=False, hardware_accepted=False), indent=2))


if __name__ == '__main__':
    main()
