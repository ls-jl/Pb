# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Actual original/patched g17 platform power-on functions with kernel IO stubs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from test_g17_opp_power import function

SOURCE = 'drivers/gpu/arm/bifrost/platform/rk/mali_kbase_config_rk.c'
SOURCE_SHA = '9847587090e804231fd101224c05a4851d8ce0faf4cb94394e58acdb5a4116d0'
ROOT = Path(__file__).resolve().parents[2]
PATCH = ROOT / 'chromium/driver-patches/0002-g17-unwind-platform-power-on-failures.patch'
HARNESS = Path(__file__).with_name('g17_platform_power_test.c')


def extract(source):
    names = ('rk_pm_enable_regulator', 'rk_pm_disable_regulator',
             'rk_pm_enable_clk', 'rk_pm_disable_clk', 'rk_pm_callback_power_on')
    bodies = {}
    for name in names:
        result_type = 'void' if 'disable' in name else 'int'
        bodies[name] = function(source, f'static {result_type} {name}(struct kbase_device *kbdev)\n{{')
    return source[:source.index('#include')] + '\n' + '\n'.join(bodies.values()), {
        name: hashlib.sha256(body.encode()).hexdigest() for name, body in bodies.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--work-dir', type=Path)
    args = parser.parse_args()
    source = (args.source_root / SOURCE).read_bytes()
    if hashlib.sha256(source).hexdigest() != SOURCE_SHA:
        raise ValueError('Not the pinned Rockchip g17 platform source')
    patch_sha = hashlib.sha256(PATCH.read_bytes()).hexdigest()
    cases = [(name, held, str(count)) for count in (1, 2) for held in ('new', 'held')
             for name in ('normal', 'already-active', 'pm-disabled', 'resume-failure',
                          'reg0', 'reg1', 'clk0', 'clk1')
             if not (held == 'held' and name in ('reg0', 'reg1'))
             and not (count == 1 and name in ('reg1', 'clk1'))]
    cases.extend(('already-powered', 'held', str(count)) for count in (1, 2))
    rows = {}
    function_hashes = {}
    with tempfile.TemporaryDirectory(prefix='pen-g17-platform-', dir=args.work_dir) as temporary:
        work = Path(temporary)
        target = work / SOURCE
        target.parent.mkdir(parents=True)
        shutil.copy2(args.source_root / SOURCE, target)
        subprocess.run(['git', 'apply', '--check', '--whitespace=error-all', str(PATCH)], cwd=work, check=True, timeout=10)
        subprocess.run(['git', 'apply', '--whitespace=error-all', str(PATCH)], cwd=work, check=True, timeout=10)
        for variant, text in (('original', source.decode()), ('patched', target.read_text())):
            generated, function_hashes[variant] = extract(text)
            build = work / variant
            build.mkdir()
            (build / 'platform_power.inc').write_text(generated)
            binary = build / 'power-test'
            subprocess.run(['cc', '-std=gnu11', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                '-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-fno-pie', '-no-pie',
                *(['-DPATCHED=1'] if variant == 'patched' else []),
                '-I' + str(build), str(HARNESS), '-o', str(binary)], check=True, timeout=60)
            rows[variant] = []
            for case in cases:
                done = subprocess.run([str(binary), *case], text=True, capture_output=True, timeout=10,
                    env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
                if done.returncode or done.stderr:
                    raise RuntimeError(f'{variant}/{case}: exit={done.returncode}: {done.stderr}')
                rows[variant].append(json.loads(done.stdout))
    original = {row['scenario']: row for row in rows['original']
                if not row['held_regulators'] and row['resource_count'] == 2}
    assert original['resume-failure']['monitor_lock_depth'] == 1 and original['resume-failure']['pm_usage'] == 1
    assert original['reg1']['regulator_enables'] == [1, 0]
    assert original['clk1']['clock_enables'] == [1, 0] and original['clk1']['regulator_enables'] == [1, 1]
    assert original['clk0']['result'] == 1 and original['clk0']['powered'] and original['clk0']['clock_enables'] == [0, 1]
    assert hashlib.sha256((args.source_root / SOURCE).read_bytes()).hexdigest() == SOURCE_SHA
    assert hashlib.sha256(PATCH.read_bytes()).hexdigest() == patch_sha
    print(json.dumps(dict(source_root=str(args.source_root.resolve()), source_sha256=SOURCE_SHA,
        patch_sha256=patch_sha, harness_sha256=hashlib.sha256(HARNESS.read_bytes()).hexdigest(),
        controller_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        extraction_sha256=hashlib.sha256(Path(__file__).with_name('test_g17_opp_power.py').read_bytes()).hexdigest(),
        functions_sha256=function_hashes, results=rows, kernel_abi_accepted=False,
        opp_consumer_ownership_fixed=False, hardware_accepted=False), indent=2))


if __name__ == '__main__':
    main()
