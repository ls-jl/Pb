# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Test real pinned g17 init/term clock and regulator acquisition boundaries."""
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

PROJECT = Path(__file__).resolve().parents[2]
PATCH_NAMES = ('0001-g17-balance-opp-helper-reference.patch',
               '0002-g17-unwind-platform-power-on-failures.patch',
               '0003-g17-own-opp-regulator-enables.patch',
               '0004-g17-unwind-prepared-clock-references.patch')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--work-dir', type=Path)
    args = parser.parse_args()
    hashes = {}
    for name, allowed in dict(INPUTS, **EXTRA).items():
        hashes[name] = hashlib.sha256((args.source_root / name).read_bytes()).hexdigest()
        if hashes[name] not in allowed:
            raise ValueError('Not a pinned source: ' + name)
    patches = [PROJECT / 'chromium/driver-patches' / name for name in PATCH_NAMES]
    patch_hashes = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in patches}
    harness = Path(__file__).with_name('g17_power_init_test.c')
    harness_hash = hashlib.sha256(harness.read_bytes()).hexdigest()
    results, extracted = {}, {}
    cases = [('normal', 0, 0, supplies, repeat) for supplies in range(3) for repeat in (0, 1)]
    cases += [(site, slot, error, supplies, repeat)
              for site in ('reg-get', 'clk-get', 'clk-prepare')
              for slot in (0, 1) for error in (-19, -517)
              for supplies in (0, 1, 2) for repeat in (0, 1)
              if site != 'reg-get' or slot < supplies]
    with tempfile.TemporaryDirectory(prefix='pen-g17-init-', dir=args.work_dir) as temporary:
        root = Path(temporary)
        control, patched = root / 'control', root / 'patched'
        for name in (CORE, DEFS, DEVFREQ, PLATFORM):
            path = control / name
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(args.source_root / name, path)
        for patch in patches[:3]:
            subprocess.run(['git', 'apply', '--check', '--whitespace=error-all', str(patch)], cwd=control, check=True)
            subprocess.run(['git', 'apply', '--whitespace=error-all', str(patch)], cwd=control, check=True)
        shutil.copytree(control, patched)
        subprocess.run(['git', 'apply', '--check', '--whitespace=error-all', str(patches[3])], cwd=patched, check=True)
        subprocess.run(['git', 'apply', '--whitespace=error-all', str(patches[3])], cwd=patched, check=True)
        for variant, source_root in (('control', control), ('patched', patched)):
            build = root / ('build-' + variant)
            build.mkdir()
            core = (source_root / CORE).read_text()
            state = structure((source_root / DEFS).read_text(), 'kbase_opp_ref_state')
            bodies = '\n'.join([core[:core.index('#include')],
                function(core, 'int power_control_init('), function(core, 'void power_control_term(')])
            (build / 'power_control.inc').write_text(bodies)
            (build / 'opp_ref_state.inc').write_text(state)
            extracted[variant] = hashlib.sha256((state + bodies).encode()).hexdigest()
            results[variant] = {}
            for platform in ('generic', 'rockchip'):
                binary = build / platform
                subprocess.run(['cc', '-std=gnu11', '-O0', '-g', '-Wall', '-Wextra', '-Werror',
                    '-Wno-unused-function', '-fsanitize=address,undefined', '-fno-omit-frame-pointer',
                    '-fno-pie', '-no-pie', '-pthread',
                    *(['-DCONFIG_ARCH_ROCKCHIP=1'] if platform == 'rockchip' else []),
                    '-I' + str(build), str(harness), '-o', str(binary)], check=True, timeout=60)
                rows = []
                for case in cases:
                    done = subprocess.run([str(binary), *map(str, case)], check=True,
                        text=True, capture_output=True, timeout=10,
                        env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
                    if done.stderr:
                        raise RuntimeError(done.stderr)
                    row = json.loads(done.stdout)
                    row['case'] = case
                    expected = -517 if case[0] != 'normal' and case[2] == -517 else 0
                    assert row['result'] == expected, row
                    if variant == 'patched':
                        assert not row['invalid_cleanup'] and not row['disable_calls'] and not row['stale_pointers'], row
                        assert row['other_enables'] == [7, 7], row
                        if expected:
                            assert not row['remaining_nr_regulators'] and not row['remaining_nr_clocks'], row
                        else:
                            assert row['reported_regulators'] == (case[1] if case[0] == 'reg-get' else case[3]), row
                            assert row['reported_clocks'] == (case[1] if case[0].startswith('clk-') else 2), row
                        clocks_reached = case[0] != 'reg-get' or not expected
                        expected_lookups = ((case[1] + 1 if case[0].startswith('clk-') else 2)
                                            if clocks_reached else 0)
                        expected_prepares = (expected_lookups - (case[0] == 'clk-get')
                                             if clocks_reached else 0)
                        assert row['lookup_calls'] == expected_lookups and row['prepare_calls'] == expected_prepares, row
                    rows.append(row)
                results[variant][platform] = rows
                if variant == 'control':
                    assert any(row['invalid_cleanup'] for row in rows)
                    assert any(row['disable_calls'] for row in rows)
                    assert any(row['stale_pointers'] for row in rows)
    assert all(hashlib.sha256((args.source_root / name).read_bytes()).hexdigest() == digest for name, digest in hashes.items())
    assert all(hashlib.sha256(path.read_bytes()).hexdigest() == patch_hashes[path.name] for path in patches)
    assert hashlib.sha256(harness.read_bytes()).hexdigest() == harness_hash
    print(json.dumps(dict(source_sha256=hashes, patches_sha256=patch_hashes, results=results,
        extracted_sha256=extracted, harness_sha256=harness_hash,
        controller_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        kernel_abi_accepted=False, hardware_accepted=False), indent=2))


if __name__ == '__main__':
    main()
