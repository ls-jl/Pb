# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Execute real g17/OPP ownership transitions and teardown with kernel IO fixtures."""
import argparse
import hashlib
import json
import os
import resource
from pathlib import Path
import shutil
import subprocess
import tempfile

from test_g17_opp_power import INPUTS, function

PROJECT = Path(__file__).resolve().parents[2]
CORE = 'drivers/gpu/arm/bifrost/mali_kbase_core_linux.c'
DEFS = 'drivers/gpu/arm/bifrost/mali_kbase_defs.h'
DEVFREQ = 'drivers/gpu/arm/bifrost/backend/gpu/mali_kbase_devfreq.c'
PLATFORM = 'drivers/gpu/arm/bifrost/platform/rk/mali_kbase_config_rk.c'
EXTRA = {CORE: {'20f9261a771a4be6dd393215a126b9c1d9631ce814afb46dc8fc39e9728fe78d'},
         DEFS: {'08b362fa27a7d8baa31d1c499ced6749e3f852d1af6af36bee5e431c50c075a5'}}
PATCH_NAMES = ('0001-g17-balance-opp-helper-reference.patch',
               '0002-g17-unwind-platform-power-on-failures.patch',
               '0003-g17-own-opp-regulator-enables.patch')


def structure(text, name):
    start = text.index('struct ' + name + ' {')
    return text[start:text.index('\n};', start) + 3]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--work-dir', type=Path)
    args = parser.parse_args()
    # Expected control assertions must not fill the host disk with core files.
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    hashes = {}
    for name, allowed in dict(INPUTS, **EXTRA).items():
        hashes[name] = hashlib.sha256((args.source_root / name).read_bytes()).hexdigest()
        if hashes[name] not in allowed:
            raise ValueError('Not a pinned g17 source: ' + name)
    patches = [PROJECT / 'chromium/driver-patches' / name for name in PATCH_NAMES]
    patch_hashes = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in patches}
    harness = Path(__file__).with_name('g17_opp_reference_test.c')
    results = {}
    extracted_hashes = {}
    with tempfile.TemporaryDirectory(prefix='pen-g17-references-', dir=args.work_dir) as temporary:
        root = Path(temporary)
        control, patched = root / 'control', root / 'patched'
        for name in (CORE, DEFS, DEVFREQ, PLATFORM):
            path = control / name
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(args.source_root / name, path)
        for patch in patches[:2]:
            subprocess.run(['git', 'apply', '--check', '--whitespace=error-all', str(patch)], cwd=control, check=True)
            subprocess.run(['git', 'apply', '--whitespace=error-all', str(patch)], cwd=control, check=True)
        shutil.copytree(control, patched)
        subprocess.run(['git', 'apply', '--check', '--whitespace=error-all', str(patches[2])], cwd=patched, check=True)
        subprocess.run(['git', 'apply', '--whitespace=error-all', str(patches[2])], cwd=patched, check=True)
        state = structure((patched / DEFS).read_text(), 'kbase_opp_ref_state')
        core = (args.source_root / 'drivers/opp/core.c').read_text()
        kernel_bodies = [function(core, definition) for definition in (
            'static int _set_opp_voltage(', 'static inline int _generic_set_opp_clk_only(',
            'static int _generic_set_opp_regulator(', 'static int _set_opp_bw(',
            'static int _set_opp_custom(', 'static int _opp_set_rate_zero(',
            'int dev_pm_opp_set_rate(', 'void dev_pm_opp_put_regulators(')]
        for variant, source_root in (('control', control), ('patched', patched)):
            build = root / ('build-' + variant)
            build.mkdir()
            driver = (source_root / DEVFREQ).read_text()
            device = (source_root / CORE).read_text()
            platform = (source_root / PLATFORM).read_text()
            bodies = [text[:text.index('#include')] for text in (core, driver, device, platform)]
            if variant == 'patched':
                bodies.extend([structure(driver, 'kbase_opp_transition'),
                    function(driver, 'static int kbase_devfreq_set_opp_rate(')])
            else:
                # The old target directly called the same real OPP core API.
                bodies.append('static int kbase_devfreq_set_opp_rate(struct kbase_device *gpu, unsigned long rate) '
                              '{ return dev_pm_opp_set_rate(gpu->dev, rate); }')
            bodies.append(function(driver, 'int kbase_devfreq_opp_helper('))
            bodies.extend(kernel_bodies)
            bodies.append(function(device, 'void power_control_term('))
            for definition in ('static int rk_pm_enable_regulator', 'static void rk_pm_disable_regulator'):
                bodies.append(function(platform, definition + '(struct kbase_device *kbdev)\n{'))
            text = '\n'.join(bodies)
            (build / 'opp_reference.inc').write_text(text)
            (build / 'opp_ref_state.inc').write_text(state)
            extracted_hashes[variant] = hashlib.sha256((state + text).encode()).hexdigest()
            binary = build / 'references'
            subprocess.run(['cc', '-std=gnu11', '-O0', '-g', '-Wall', '-Wextra', '-Werror',
                '-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-fno-pie', '-no-pie',
                *(['-DG17_TRACKED_SOURCE=1'] if variant == 'patched' else []),
                '-pthread', '-I' + str(build), str(harness), '-o', str(binary)], check=True, timeout=60)
            cases = [('normal', str(count)) for count in (1, 2)]
            if variant == 'patched':
                cases = [(scenario, str(count)) for count in (1, 2) for scenario in (
                    'normal', 'same-initial', 'no-state', 'module-going', 'voltage', 'clock', 'bandwidth', 'required-before', 'required-after', 'enable0',
                    'retry', 'nested', 'foreign', 'unmanaged', 'threads', 'late-voltage', 'late-clock',
                    'late-bandwidth', 'concurrent-close', 'quarantine-recover', 'quarantine-persist')]
                cases.append(('enable1', '2'))
                cases.extend((scenario,'2') for scenario in ('quarantine-partial0','quarantine-partial1'))
            results[variant] = []
            for case in cases:
                done = subprocess.run([str(binary), *case], text=True, capture_output=True, timeout=15,
                    env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
                if variant == 'control':
                    if (done.returncode != -6 or 'opp_regs[i].enables' not in done.stderr or
                            'AddressSanitizer' in done.stderr or 'runtime error:' in done.stderr):
                        raise RuntimeError(f'Control must reproduce missing OPP enables: {case}: {done.stderr}')
                    results[variant].append(dict(scenario=case, rejected=True, assertion=done.stderr.strip()))
                else:
                    if done.returncode or done.stderr:
                        raise RuntimeError(f'{case}: exit={done.returncode}: {done.stderr}')
                    results[variant].append(json.loads(done.stdout))
    assert all(hashlib.sha256((args.source_root / name).read_bytes()).hexdigest() == digest
               for name, digest in hashes.items())
    assert all(hashlib.sha256(path.read_bytes()).hexdigest() == patch_hashes[path.name] for path in patches)
    print(json.dumps(dict(source_sha256=hashes, patches_sha256=patch_hashes,
        harness_sha256=hashlib.sha256(harness.read_bytes()).hexdigest(),
        controller_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        extraction_sha256=hashlib.sha256(Path(__file__).with_name('test_g17_opp_power.py').read_bytes()).hexdigest(),
        extracted_sha256=extracted_hashes, results=results,
        driver_init_executed=False, kernel_abi_accepted=False, hardware_accepted=False), indent=2))


if __name__ == '__main__':
    main()
