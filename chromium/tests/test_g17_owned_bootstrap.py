# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Run actual Mali entry points jointly with the real calibrated power stack."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import tempfile

from test_g17_opp_power import function
from test_g17_opp_references import CORE, EXTRA

PROJECT = Path(__file__).resolve().parents[2]
PATCHES = ('0012-g17-guard-stock-platform-handoff.patch',
           '0013-g17-prepare-owned-power-before-platform-register.patch')


def entry(text):
    start = text.index('#ifdef PEN_GPU_STOCK_PLATFORM_HANDOFF\n#include "pen_gpu_platform.h"')
    end = text.index('#include <linux/miscdevice.h>', start)
    target = text[start:end]
    start = text.index('#ifdef PEN_GPU_STOCK_PLATFORM_HANDOFF\nstatic char pen_platform_trial')
    end = text.index('\n#if (KERNEL_VERSION(5, 3, 0)', start)
    helpers = text[start:end]
    bodies = '\n'.join(function(text, name) for name in (
        'static int __init kbase_driver_init(', 'static void __exit kbase_driver_exit('))
    return text[:text.index('#include')] + target + helpers + bodies


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--work-dir', type=Path)
    parser.add_argument('--guarded', action='store_true')
    parser.add_argument('--thermal', action='store_true')
    args = parser.parse_args()
    if args.thermal:
        args.guarded = True
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    source = args.source_root / CORE
    original = source.read_bytes()
    if hashlib.sha256(original).hexdigest() not in EXTRA[CORE]:
        raise ValueError('Requires the pinned actual Mali core')
    names = (*PATCHES, '0014-g17-hold-nonce-binding-through-owned-teardown.patch') if args.guarded else PATCHES
    patches = [PROJECT/'chromium/driver-patches'/name for name in names]
    hashes = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in patches}
    cases = ('normal', 'disabled-normal', 'bad-token', 'stale-token', 'missing-node',
             'missing-factory', 'symbol-1', 'symbol-2', 'symbol-3', 'foreign-driver',
             'existing-table', 'calibration-fails', 'clock-get-fails', 'prepare-clock-fails',
             'prepare-voltage-fails', 'unknown-rate', 'register-fails', 'probe-fails',
             'restore-foreign', 'metadata-borrowed', 'failed-drain', 'off-vote-fails')
    here = Path(__file__).parent
    actors=[Path(__file__),here/'g17_owned_bootstrap_test.c',here/'gpu_opps_test.c',
        *[here/'fixtures'/name for name in ('gpu_opps_boundary.h','gpu_domain_boundary.h','gpu_supply_test_boundary.h')],
        *[PROJECT/'chromium/kernel-compat'/name for name in ('pen_gpu_supply.c','pen_gpu_supply.h',
            'pen_gpu_domain.c','pen_gpu_domain.h','pen_gpu_opps.c','pen_gpu_opps.h','pen_gpu_platform.h')]]
    if args.thermal:
        actors +=[here/'fixtures/gpu_thermal_boundary.h',PROJECT/'chromium/scripts/compile_g17_candidate.py',
            *[PROJECT/'chromium/kernel-compat'/name for name in ('pen_gpu_thermal.c','pen_gpu_thermal.h')],
            *[PROJECT/'chromium/driver-overlays'/name for name in ('pen_mali_pm.h','pen_mali_resources.h')]]
    actor_hashes={str(path):hashlib.sha256(path.read_bytes()).hexdigest()for path in actors}
    with tempfile.TemporaryDirectory(prefix='pen-g17-owned-bootstrap-', dir=args.work_dir) as temporary:
        root = Path(temporary)
        path = root/CORE
        path.parent.mkdir(parents=True)
        shutil.copy2(source, path)
        subprocess.run(['git','apply','--check','--whitespace=error-all',str(patches[0])],cwd=root,check=True)
        subprocess.run(['git','apply','--whitespace=error-all',str(patches[0])],cwd=root,check=True)
        control = entry(path.read_text())
        subprocess.run(['git','apply','--check','--whitespace=error-all',str(patches[1])],cwd=root,check=True)
        subprocess.run(['git','apply','--whitespace=error-all',str(patches[1])],cwd=root,check=True)
        candidate = entry(path.read_text())
        if args.guarded:
            control = candidate
            subprocess.run(['git','apply','--check','--whitespace=error-all',str(patches[2])],cwd=root,check=True)
            subprocess.run(['git','apply','--whitespace=error-all',str(patches[2])],cwd=root,check=True)
            candidate = entry(path.read_text())
            cases += ('foreign-on-register','enabled-missing-factory','symbol-4','symbol-5','release-lock-held')
        if args.thermal:
            # Complete the intervening production chain before the actual root
            # thermal entry wiring; no alternate copied implementation.
            import sys
            sys.path.insert(0,str(PROJECT/'chromium/scripts'))
            import compile_g17_candidate as compiler
            module=compiler.stage_module_inputs(args.source_root,root/'full','g17-thermal')
            for name in compiler.TARGET_PATCHES['g17-thermal']:
                patch=PROJECT/'chromium/driver-patches'/name
                subprocess.run(['git','apply','--whitespace=error-all',str(patch)],cwd=root/'full',check=True)
                hashes[name]=hashlib.sha256(patch.read_bytes()).hexdigest()
            text=(module/'mali_kbase_core_linux.c').read_text()
            resume=function(text,'static int kbase_device_resume(')
            assert resume.index('kbase_pen_thermal_refresh(kbdev)')<resume.index('kbase_pm_resume(kbdev)')
            candidate=entry(text)+'\n'+function(text,'int kbase_backend_devfreq_init(')
            cases += ('initial-temperature-fails','initial-qos-fails','thermal-live','thermal-worker-fails')
        for name in ('clk.h','of_clk.h','device.h','err.h','errno.h','kernel.h','list.h',
                     'module.h','mutex.h','of.h','slab.h','string.h','regulator/consumer.h',
                     'nvmem-consumer.h','pm_opp.h','thermal.h','notifier.h','pm_qos.h','workqueue.h'):
            header=root/'linux'/name
            header.parent.mkdir(parents=True,exist_ok=True)
            header.write_text('#include "gpu_opps_boundary.h"\n')
        header=root/'soc/rockchip/rockchip_system_monitor.h';header.parent.mkdir(parents=True)
        header.write_text('#include "gpu_thermal_boundary.h"\n')
        for variant, extracted in ((('candidate',candidate),)if args.thermal else (('control', control), ('candidate', candidate))):
            (root/'g17_owned_bootstrap.inc').write_text(extracted)
            binary = root/variant
            subprocess.run(['cc','-std=gnu11','-O0','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie','-pthread',
                *(['-DGUARDED_TEST=1'] if args.guarded else []),
                *(['-DTHERMAL_TEST=1'] if args.thermal else []),
                *(['-DCONTROL_BINDING=1'] if args.guarded and variant=='control' else
                  ['-DCONTROL=1'] if variant=='control' else []),
                '-I'+str(root),'-I'+str(here/'fixtures'),'-I'+str(PROJECT/'chromium/kernel-compat'),
                '-I'+str(PROJECT/'chromium/driver-overlays'),
                str(here/'g17_owned_bootstrap_test.c'),'-o',str(binary)],check=True,timeout=30)
            for case in ((('foreign-on-register',) if args.guarded else ('normal',)) if variant=='control' else cases):
                done=subprocess.run([str(binary),case],text=True,capture_output=True,timeout=10,
                    env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
                if variant=='control':
                    assertion = 'core.added' if args.guarded else 'pen_gpu_domains_count==1'
                    if done.returncode!=-6 or assertion not in done.stderr:
                        raise RuntimeError('Old real driver no longer reproduces the guarded invariant: '+done.stderr)
                elif done.returncode or done.stderr:
                    raise RuntimeError(f'{case}: {done.returncode}: {done.stderr}')
    if source.read_bytes()!=original or any(hashlib.sha256((PROJECT/'chromium/driver-patches'/name).read_bytes()).hexdigest()!=value
            for name,value in hashes.items()):
        raise RuntimeError('Inputs changed during test')
    if any(hashlib.sha256(Path(path).read_bytes()).hexdigest()!=digest for path,digest in actor_hashes.items()):
        raise RuntimeError('Actual helper or fixture inputs changed during test')
    print(json.dumps(dict(source_sha256=hashlib.sha256(original).hexdigest(),patches=hashes,
        old_entry_failed_preparation_order=not args.guarded,
        old_entry_dropped_foreign_resources=args.guarded and not args.thermal,candidate_cases=list(cases),
        inputs_sha256=actor_hashes,actual_policy_domain_supply=True,platform_registration_and_factory_mocked=True,
        thermal_root_wiring_tested=args.thermal,real_mali_probe_or_job_drain=False,
        runtime_job_failure_pending=True,
        legacy_pm_dvfs_still_unfixed=not args.thermal,kernel_abi_accepted=False,hardware_accepted=False),indent=2))


if __name__=='__main__':
    main()
