# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Reproduce OPP consumer ownership with real pinned kernel/driver functions.

This is an explicit external-source regression, not a module build or device test.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

BIFROST = 'drivers/gpu/arm/bifrost/'
INPUTS = {
    'drivers/opp/core.c': {'73acf11ba828a5310eee33b3a19def7406be56471a438d7958a88e1707895554'},
    BIFROST + 'backend/gpu/mali_kbase_devfreq.c': {
        '63005dd161365a2372b5a99691f4e6356f738b1f195389522cdfcbd8e44deddc',
        'ca4456f9abaf0b72c4611bdac0e8b4d2d0733a578eaa7466077f124bc7d6e6c5',
    },
    BIFROST + 'platform/rk/mali_kbase_config_rk.c': {
        '9847587090e804231fd101224c05a4851d8ce0faf4cb94394e58acdb5a4116d0',
    },
}


def function(source, definition):
    start = source.index('\n' + definition) + 1
    end = source.index('\n}\n', start) + 3
    return source[start:end]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--work-dir', type=Path)
    args = parser.parse_args()
    sources = {}
    hashes = {}
    for name, expected in INPUTS.items():
        data = (args.source_root / name).read_bytes()
        hashes[name] = hashlib.sha256(data).hexdigest()
        if hashes[name] not in expected:
            raise ValueError(f'Not an accepted g17 source: {name}: {hashes[name]}')
        sources[name] = data.decode()

    core = sources['drivers/opp/core.c']
    devfreq = sources[BIFROST + 'backend/gpu/mali_kbase_devfreq.c']
    platform = sources[BIFROST + 'platform/rk/mali_kbase_config_rk.c']
    # Preserve the upstream notices in each generated translation unit.
    parts = [text[:text.index('#include')] for text in (core, devfreq, platform)]
    bodies = {'kbase_devfreq_opp_helper': function(devfreq, 'int kbase_devfreq_opp_helper(')}
    for definition in (
        'static int _set_opp_voltage(', 'static inline int _generic_set_opp_clk_only(',
        'static int _generic_set_opp_regulator(', 'static int _set_opp_bw(',
        'static int _set_opp_custom(', 'static int _opp_set_rate_zero(',
        'int dev_pm_opp_set_rate(', 'void dev_pm_opp_put_regulators(',
    ):
        bodies[definition.split('(')[0].split()[-1]] = function(core, definition)
    for definition in ('static int rk_pm_enable_regulator', 'static void rk_pm_disable_regulator'):
        bodies[definition.split()[-1]] = function(platform, definition + '(struct kbase_device *kbdev)\n{')
    parts.extend(bodies.values())
    harness = Path(__file__).with_name('g17_opp_power_test.c')
    cases = [(helper, count, zero, failure)
             for helper, count in (('custom', 1), ('custom', 2), ('generic', 1))
             for zero in ('keep', 'zero')
             for failure in ('none', 'voltage', 'clock', 'bandwidth')]
    rows = []
    with tempfile.TemporaryDirectory(prefix='pen-g17-power-', dir=args.work_dir) as temporary:
        work = Path(temporary)
        (work / 'opp_power.inc').write_text('\n'.join(parts))
        binary = work / 'opp-power'
        subprocess.run([
            'cc', '-std=gnu11', '-O0', '-g', '-Wall', '-Wextra', '-Werror',
            '-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-fno-pie', '-no-pie',
            '-I' + str(work), str(harness), '-o', str(binary),
        ], check=True, timeout=60)
        for case in cases:
            result = subprocess.run([str(binary), *map(str, case)],
                text=True, capture_output=True, timeout=10,
                env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',
                         UBSAN_OPTIONS='halt_on_error=1'))
            if result.returncode or result.stderr:
                raise RuntimeError(f'{case}: exit={result.returncode}: {result.stderr}')
            rows.append(json.loads(result.stdout))
    for name, expected in hashes.items():
        if hashlib.sha256((args.source_root / name).read_bytes()).hexdigest() != expected:
            raise RuntimeError(f'Source changed during test: {name}')
    print(json.dumps(dict(
        source_root=str(args.source_root.resolve()), source_sha256=hashes,
        functions_sha256={name: hashlib.sha256(body.encode()).hexdigest()
                          for name, body in bodies.items()},
        harness_sha256=hashlib.sha256(harness.read_bytes()).hexdigest(),
        controller_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        results=rows, kernel_abi_accepted=False, hardware_accepted=False,
        power_lifecycle_fixed=False,
    ), indent=2))


if __name__ == '__main__':
    main()
