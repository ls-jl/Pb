# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Execute real kernel OPP safe release with real structs and instrumented IO."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from test_g17_opp_power import function
from test_g17_opp_references import structure

PROJECT = Path(__file__).resolve().parents[2]
CORE = 'drivers/opp/core.c'
PRIVATE = 'drivers/opp/opp.h'
INPUTS = {
    CORE: '73acf11ba828a5310eee33b3a19def7406be56471a438d7958a88e1707895554',
    PRIVATE: '4ae1b061acba4d1c1fa7a48582628607104b5254aebaf50e34d0d205755c2b60',
    'drivers/opp/Kconfig': '051589f00d8b320062f793689625edbf167389464a4f9bcee0b6f13d997da5b9',
    'include/linux/pm_opp.h': '3b9871c3c009bfe3b5451370b14df11b307bc5063ed2023fc87e253f1ca48965',
}
PATCH = PROJECT / 'chromium/kernel-patches/0001-opp-quarantine-failed-exclusive-regulator-release.patch'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--work-dir', type=Path)
    args = parser.parse_args()
    hashes = {name: sha(args.source_root / name) for name in INPUTS}
    if hashes != INPUTS:
        raise ValueError('Requires the exact matched 5.10.160 OPP source/header/Kconfig')
    harness = Path(__file__).with_name('opp_safe_release_test.c')
    actors = [harness, Path(__file__), Path(__file__).with_name('test_g17_opp_power.py'),
              Path(__file__).with_name('test_g17_opp_references.py')]
    actors_sha = {path.name: sha(path) for path in actors}
    patch_sha = sha(PATCH)
    normal = [('normal', count, mask, enabled) for count in range(4)
              for mask in range(1 << count) for enabled in (0, 1)]
    normal += [('non-of', count, mask, 1) for count in (1, 2, 3) for mask in range(1 << count)]
    extra = [(name, count, mask, 1) for count in (1, 2, 3) for mask in sorted({0, 1, (1 << count)-1})
             for name in ('active-opps', 'helper', 'shared', 'declared-shared', 'wrong-device', 'null-output', 'long-path', 'boundary-path')]
    extra += [('during-disable', count, mask, 1) for count in (1, 2, 3) for mask in (0, (1 << count)-1)]
    extra += [('detached-of', count, (1 << count)-1, 1) for count in (1, 2, 3)]
    results, extracted = {}, {}
    with tempfile.TemporaryDirectory(prefix='pen-opp-safe-', dir=args.work_dir) as temporary:
        root = Path(temporary)
        control, patched = root / 'control', root / 'patched'
        for name in INPUTS:
            path = control / name
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(args.source_root / name, path)
        shutil.copytree(control, patched)
        subprocess.run(['git', 'apply', '--check', '--whitespace=error-all', str(PATCH)], cwd=patched, check=True)
        subprocess.run(['git', 'apply', '--whitespace=error-all', str(PATCH)], cwd=patched, check=True)
        for variant, source in (('control', control), ('patched', patched)):
            build = root / ('build-' + variant)
            build.mkdir()
            core, header = (source / CORE).read_text(), (source / PRIVATE).read_text()
            start = header.index('enum opp_table_access {')
            types = header[:header.index('#ifndef')] + header[start:header.index('\n};', start) + 3]
            if variant == 'patched':
                api_header = (source / 'include/linux/pm_opp_safe.h').read_text()
                types += '\n' + next(line for line in api_header.splitlines() if line.startswith('#define DEV_PM_OPP_RELEASE_PATH_MAX '))
            types += '\n' + '\n'.join(structure(header, name) for name in ('opp_device', 'dev_pm_opp', 'opp_table'))
            definitions = ['static struct opp_device *_find_opp_dev(',
                           'static void _free_set_opp_data(', 'void dev_pm_opp_put_regulators(']
            bodies = [core[:core.index('#include')]]
            if variant == 'patched':
                start = core.index('/* PM_OPP is built-in;')
                bodies.append(core[start:core.index('static struct opp_device *_find_opp_dev(', start)])
                definitions += ['int dev_pm_opp_check_regulator_release(', 'int dev_pm_opp_put_regulators_safe(',
                                'static int _allocate_set_opp_data(', 'int dev_pm_opp_set_rate(',
                                'int dev_pm_opp_set_bw(', 'int _opp_add(',
                                'struct opp_table *dev_pm_opp_set_regulators(',
                                'struct opp_table *dev_pm_opp_register_set_opp_helper(']
            source_functions = {name: function(core, name) for name in definitions}
            for name, body in source_functions.items():
                if name == 'struct opp_table *dev_pm_opp_set_regulators(':
                    # The pinned stock setter has int i < unsigned count. Keep its
                    # body unchanged; suppress only this existing kernel warning.
                    body = '#pragma GCC diagnostic push\n#pragma GCC diagnostic ignored "-Wsign-compare"\n' + body + '\n#pragma GCC diagnostic pop\n'
                bodies.append(body)
            text = '\n'.join(bodies)
            (build / 'opp_safe_types.inc').write_text(types)
            (build / 'opp_safe_functions.inc').write_text(text)
            extracted[variant] = dict(types=hashlib.sha256(types.encode()).hexdigest(),
                functions={name: hashlib.sha256(body.encode()).hexdigest() for name, body in source_functions.items()},
                compiled_unit=hashlib.sha256(text.encode()).hexdigest())
            binary = build / 'safe-release'
            subprocess.run(['cc', '-std=gnu11', '-O0', '-g', '-Wall', '-Wextra', '-Werror',
                '-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-fno-pie', '-no-pie', '-pthread',
                *(['-DOPP_SAFE_SOURCE=1'] if variant == 'patched' else []),
                '-I' + str(build), str(harness), '-o', str(binary)], check=True, timeout=60)
            results[variant] = []
            for case in normal + (extra if variant == 'patched' else []):
                done = subprocess.run([str(binary), *map(str, case)], text=True, capture_output=True, timeout=15,
                    env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
                if done.returncode or done.stderr:
                    raise RuntimeError(f'{variant}/{case}: exit={done.returncode}: {done.stderr}')
                results[variant].append(json.loads(done.stdout))
        include = root / 'header/linux'
        include.mkdir(parents=True)
        shutil.copy2(patched / 'include/linux/pm_opp_safe.h', include / 'pm_opp_safe.h')
        (include / 'pm_opp.h').write_text('#include <stdbool.h>\n#include <errno.h>\nstruct device;\nstruct opp_table;\n')
        header_test = root / 'header-test.c'
        header_test.write_text('#include <linux/pm_opp_safe.h>\n#include <assert.h>\n'
            'int main(void) { bool owned=true;\n'
            'assert(dev_pm_opp_check_regulator_release(0)==-EOPNOTSUPP);\n'
            'assert(dev_pm_opp_put_regulators_safe(0,0,&owned)==-EOPNOTSUPP && !owned);\n'
            'assert(dev_pm_opp_put_regulators_safe(0,0,0)==-EOPNOTSUPP); return 0; }\n')
        subprocess.run(['cc', '-std=gnu11', '-Wall', '-Wextra', '-Werror', '-I' + str(include.parent),
                        str(header_test), '-o', str(root / 'header-test')], check=True, timeout=30)
        subprocess.run([str(root / 'header-test')], check=True, timeout=15)
        disabled_header_sha = sha(include / 'pm_opp_safe.h')
    assert any(row['active_puts'] for row in results['control'])
    assert all(not row['active_puts'] for row in results['patched'])
    assert any(row['live_enables'] and not row['table_frees'] and not row['device_frees'] for row in results['patched'])
    assert all(sha(args.source_root / name) == digest for name, digest in hashes.items())
    assert sha(PATCH) == patch_sha and all(sha(path) == actors_sha[path.name] for path in actors)
    print(json.dumps(dict(source_sha256=hashes, patch_sha256=patch_sha, actors_sha256=actors_sha,
        extracted_sha256=extracted, results=results, disabled_header_sha256=disabled_header_sha,
        full_linux_execution=False, g17_uses_safe_api=False, kernel_abi_accepted=False,
        hardware_accepted=False), indent=2))


if __name__ == '__main__':
    main()
