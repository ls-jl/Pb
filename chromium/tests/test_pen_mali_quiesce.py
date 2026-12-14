# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Real PM/domain/supply fatal-stop logic, with explicit Linux PM/PMU boundaries."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import tempfile
from test_pen_mali_pm import HERE,PROJECT,PM_HEADER_SHA,DEVFREQ_SHA
from test_g17_reset_lifetime import compiler
from test_g17_opp_power import function

CASES=('normal','repeat','before-abort','missing-context','foreign-ref','no-owned-ref',
    'put-fails','domain-on','domain-unstable','domain-read-error','external-disable','closing','domain-admission-failure')
PATCH='0022-g17-quiesce-failed-runtime-before-draining.patch'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root',type=Path,required=True)
    parser.add_argument('--work-dir',type=Path)
    args=parser.parse_args();source=args.source_root.resolve();resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    if (subprocess.check_output(['git','-C',str(source),'rev-parse','HEAD'],text=True).strip()!=compiler.REVISION or
        subprocess.check_output(['git','-C',str(source),'status','--porcelain','--untracked-files=no'],text=True)):
        raise ValueError('Requires clean pinned source')
    header=source/'include/linux/pm_runtime.h';devfreq=source/'drivers/devfreq/devfreq.c'
    if hashlib.sha256(header.read_bytes()).hexdigest()!=PM_HEADER_SHA or hashlib.sha256(devfreq.read_bytes()).hexdigest()!=DEVFREQ_SHA:
        raise ValueError('Requires the pinned stock PM inline/devfreq helpers')
    text=header.read_text()
    bodies=text[:text.index('#ifndef')]+'\n'.join(function(text,name)for name in (
        'static inline void pm_runtime_get_noresume(', 'static inline void pm_runtime_put_noidle(',
        'static inline bool pm_runtime_enabled(', 'static inline bool pm_runtime_active(',
        'static inline bool pm_runtime_status_suspended(', 'static inline int pm_runtime_get_sync(',
        'static inline int pm_runtime_put_sync_suspend(', 'static inline int pm_runtime_suspend('))
    bodies+='\n'+function(devfreq.read_text(),'struct dev_pm_opp *devfreq_recommended_opp(')
    actors=[Path(__file__),HERE/'pen_mali_quiesce_test.c',HERE/'pen_mali_pm_test.c',HERE/'gpu_opps_test.c',
        HERE/'test_pen_mali_pm.py',HERE/'test_g17_opp_power.py',PROJECT/'chromium/scripts/compile_g17_candidate.py',
        header,devfreq,source/compiler.BIFROST/'platform/rk/mali_kbase_config_rk.c',
        *[HERE/'fixtures'/name for name in ('gpu_pm_boundary.h','gpu_opps_boundary.h','gpu_domain_boundary.h','gpu_supply_test_boundary.h')],
        *[PROJECT/'chromium/kernel-compat'/name for name in ('pen_gpu_supply.c','pen_gpu_supply.h','pen_gpu_domain.c','pen_gpu_domain.h','pen_gpu_opps.c','pen_gpu_opps.h')],
        *[PROJECT/'chromium/driver-overlays'/name for name in ('pen_mali_pm.c','pen_mali_pm.h')],
        *[PROJECT/'chromium/driver-patches'/name for name in (*compiler.TARGET_PATCHES['g17-result'],PATCH)]]
    inputs={str(p):hashlib.sha256(p.read_bytes()).hexdigest()for p in actors};results={}
    with tempfile.TemporaryDirectory(prefix='pen-fatal-pm-',dir=args.work_dir)as tmp:
        root=Path(tmp);module=compiler.stage_module_inputs(source,root/'staged','g17-result')
        for name in compiler.TARGET_PATCHES['g17-result']:
            subprocess.run(['git','apply','--whitespace=error-all',str(PROJECT/'chromium/driver-patches'/name)],cwd=root/'staged',check=True,timeout=10)
        for name in ('clk.h','of_clk.h','device.h','err.h','errno.h','kernel.h','list.h','module.h',
            'mutex.h','of.h','slab.h','string.h','regulator/consumer.h','nvmem-consumer.h',
            'pm_opp.h','thermal.h','types.h','devfreq.h'):
            path=root/'linux'/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text('#include "gpu_opps_boundary.h"\n')
        for name in ('linux/pm_runtime.h','mali_kbase.h','platform/rk/mali_kbase_rk.h'):
            path=root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text('#include "gpu_pm_boundary.h"\n')
        (root/'stock_pm_inline.inc').write_text(bodies)
        for variant in ('control','candidate'):
            if variant=='candidate':
                subprocess.run(['git','apply','--whitespace=error-all',str(PROJECT/'chromium/driver-patches'/PATCH)],cwd=root/'staged',check=True,timeout=10)
            text=(module/'platform/rk/mali_kbase_config_rk.c').read_text()
            runtime=text[:text.index('#include')]+function(text,'static int rk_pm_callback_runtime_on(')
            (root/'real_mali_runtime.inc').write_text(runtime);binary=root/variant
            subprocess.run(['cc','-std=gnu11','-O0','-g','-Wall','-Wextra','-Werror','-Wno-unused-parameter',
                '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie','-pthread',
                '-DPEN_STOCK_INLINE_PM=1','-DPEN_GPU_STOCK_OWNED_PM=1',
                '-DOLD_RUNTIME_CONTROL=1'if variant=='control'else'-DPEN_GPU_STOCK_FATAL_QUIESCE=1',
                *([]if variant=='control'else['-DPEN_GPU_STOCK_CONTEXT_CANCEL=1']),
                '-I'+str(root),'-I'+str(HERE/'fixtures'),'-I'+str(PROJECT/'chromium/driver-overlays'),
                '-I'+str(PROJECT/'chromium/kernel-compat'),str(HERE/'pen_mali_quiesce_test.c'),'-o',str(binary)],check=True,timeout=30)
            cases=('normal',)if variant=='control'else CASES
            for case in cases:
                done=subprocess.run([str(binary),case],text=True,capture_output=True,timeout=10,
                    env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
                if variant=='control':
                    if done.returncode!=-6 or 'rk_pm_callback_runtime_on(&kbdev)<0'not in done.stderr:
                        raise RuntimeError('Old callback did not reproduce accepting failed resume: '+done.stderr)
                elif done.returncode or done.stderr:raise RuntimeError(case+': '+done.stderr)
            results[variant]=dict(cases=list(cases),runtime_callback_sha256=hashlib.sha256(runtime.encode()).hexdigest())
    if any(hashlib.sha256(Path(p).read_bytes()).hexdigest()!=digest for p,digest in inputs.items()):
        raise RuntimeError('PM quiesce test inputs changed')
    print(json.dumps(dict(results=results,inputs_sha256=inputs,actual_pm_domain_supply=True,
        actual_stock_inline_helpers=True,linux_pm_core_and_physical_pmu_mocked=True,
        irq_and_context_retirement_covered=False,hardware_accepted=False),indent=2))


if __name__=='__main__':main()
