# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Joint actual Mali PM client, calibration/domain/supply; RPM core is a boundary."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import subprocess
import tempfile
import unittest

HERE=Path(__file__).parent
PROJECT=HERE.parents[1]
CASES=('normal','already-active','resume-fails','activate-fails','resume-clock-drift',
       'resume-flushes-target','suspend-flushes-target','foreign-pm-ref','system-resume',
       'disabled-not-resuming','thermal-cap','target-fails','suspend-fails','cached-target',
       'repeated','closing','unprepared','missing-context','system-suspend-prepares','raced-thermal-cap',
       'external-domain-failure','suspend-domain-on','suspend-domain-unstable','suspend-domain-read-error','explicit-abort')
PM_HEADER_SHA='f93c91cc70973ebca55a4c07e3e3df8acd7f0df062c138a4007085cbe2eb4000'
DEVFREQ_SHA='b16492ccd82da5c62a595961d9d44e4606296f33fcade9e5c44fbf131f261caa'


def run(source_root=None):
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    actors=[Path(__file__), HERE/'pen_mali_pm_test.c', HERE/'gpu_opps_test.c',
        *[HERE/'fixtures'/name for name in ('gpu_pm_boundary.h','gpu_opps_boundary.h',
            'gpu_domain_boundary.h','gpu_supply_test_boundary.h')],
        *[PROJECT/'chromium/kernel-compat'/name for name in ('pen_gpu_supply.c','pen_gpu_supply.h',
            'pen_gpu_domain.c','pen_gpu_domain.h','pen_gpu_opps.c','pen_gpu_opps.h')],
        *[PROJECT/'chromium/driver-overlays'/name for name in ('pen_mali_pm.c','pen_mali_pm.h')]]
    inputs={str(path):hashlib.sha256(path.read_bytes()).hexdigest()for path in actors}
    bodies=None
    control=None
    if source_root:
        from test_g17_opp_power import function
        header=source_root/'include/linux/pm_runtime.h'
        raw=header.read_bytes();text=raw.decode()
        if hashlib.sha256(raw).hexdigest()!=PM_HEADER_SHA:
            raise ValueError('Requires the pinned stock PM inline header')
        bodies=text[:text.index('#ifndef')]+ '\n'.join(function(text,name)for name in (
            'static inline void pm_runtime_get_noresume(', 'static inline void pm_runtime_put_noidle(',
            'static inline bool pm_runtime_enabled(', 'static inline bool pm_runtime_active(',
            'static inline bool pm_runtime_status_suspended(', 'static inline int pm_runtime_get_sync(',
            'static inline int pm_runtime_put_sync_suspend('))
        devfreq_source=source_root/'drivers/devfreq/devfreq.c'
        devfreq_raw=devfreq_source.read_bytes()
        if hashlib.sha256(devfreq_raw).hexdigest()!=DEVFREQ_SHA:
            raise ValueError('Requires the pinned real devfreq recommendation helper')
        recommended=function(devfreq_raw.decode(),'struct dev_pm_opp *devfreq_recommended_opp(')
        bodies+='\n'+recommended
    with tempfile.TemporaryDirectory(prefix='pen-mali-pm-')as temporary:
        root=Path(temporary)
        for name in ('clk.h','of_clk.h','device.h','err.h','errno.h','kernel.h','list.h','module.h',
                     'mutex.h','of.h','slab.h','string.h','regulator/consumer.h','nvmem-consumer.h',
                     'pm_opp.h','thermal.h','types.h','devfreq.h'):
            path=root/'linux'/name;path.parent.mkdir(parents=True,exist_ok=True)
            path.write_text('#include "gpu_opps_boundary.h"\n')
        for name in ('linux/pm_runtime.h','mali_kbase.h','platform/rk/mali_kbase_rk.h'):
            path=root/name;path.parent.mkdir(parents=True,exist_ok=True)
            path.write_text('#include "gpu_pm_boundary.h"\n')
        if bodies:(root/'stock_pm_inline.inc').write_text(bodies)
        command=['cc','-std=gnu11','-Wall','-Wextra','-Werror','-O0','-g',
            '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie','-pthread',
            *(['-DPEN_STOCK_INLINE_PM=1']if bodies else []),'-I'+str(root),'-I'+str(HERE/'fixtures'),
            '-I'+str(PROJECT/'chromium/driver-overlays'),'-I'+str(PROJECT/'chromium/kernel-compat'),
            str(HERE/'pen_mali_pm_test.c')]
        if source_root:
            sys.path.insert(0,str(PROJECT/'chromium/scripts'))
            import compile_g17_candidate as compiler
            from test_g17_platform_power import SOURCE, SOURCE_SHA
            if hashlib.sha256((source_root/SOURCE).read_bytes()).hexdigest()!=SOURCE_SHA:
                raise ValueError('Requires the pinned actual Rockchip callback source')
            staging=root/'staged'
            module=compiler.stage_module_inputs(source_root,staging,'g17-binding')
            for name in compiler.TARGET_PATCHES['g17-binding']:
                patch=(PROJECT/'chromium/driver-patches'/name).resolve()
                subprocess.run(['git','apply','--whitespace=error-all',str(patch)],cwd=staging,check=True,timeout=10)
            relative='platform/rk/mali_kbase_config_rk.c'
            text=(module/relative).read_text()
            license_text=text[:text.index('#include')]
            control=license_text+function(text,'static int rk_pm_callback_power_on(')
            (root/'real_mali_callbacks.inc').write_text(control)
            binary=root/'control'
            subprocess.run([*command,'-DPEN_LEGACY_CALLBACK=1','-o',str(binary)],check=True,timeout=30)
            done=subprocess.run([str(binary),'already-active'],text=True,capture_output=True,timeout=8,
                env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
            if done.returncode!=-6 or 'status.state==PEN_GPU_DOMAIN_ACTIVE' not in done.stderr:
                raise RuntimeError('Legacy real callback did not reproduce missed activation: '+done.stderr)
            patch=PROJECT/'chromium/driver-patches/0015-g17-route-runtime-pm-through-owned-domain.patch'
            subprocess.run(['git','apply','--check','--whitespace=error-all',str(patch)],cwd=staging,check=True,timeout=10)
            subprocess.run(['git','apply','--whitespace=error-all',str(patch)],cwd=staging,check=True,timeout=10)
            text=(module/relative).read_text()
            callbacks=license_text+ '\n'.join(function(text,name)for name in (
                'static int rk_pm_callback_power_on(', 'static void rk_pm_power_off_locked('))
            (root/'real_mali_callbacks.inc').write_text(callbacks)
            command+=['-DPEN_MALI_WIRING=1','-DPEN_GPU_STOCK_OWNED_PM=1']
        binary=root/'pm'
        subprocess.run([*command,'-o',str(binary)],check=True,timeout=30)
        for case in CASES:
            done=subprocess.run([str(binary),case],text=True,capture_output=True,timeout=8,
                env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
            if done.returncode or done.stderr:raise RuntimeError(f'{case}: {done.returncode}: {done.stderr}')
    result=dict(cases=list(CASES),actual_pm_client_and_power_stack=True,
                stock_inline_pm=bool(bodies),real_mali_callbacks=bool(control),
                old_callback_missed_activation=bool(control),actual_pm_core=False,hardware_accepted=False)
    if bodies:
        if header.read_bytes()!=raw:raise RuntimeError('Kernel PM header changed during tests')
        if devfreq_source.read_bytes()!=devfreq_raw:raise RuntimeError('Devfreq source changed during tests')
        result.update(pm_header_sha256=hashlib.sha256(raw).hexdigest(),
                      devfreq_source_sha256=hashlib.sha256(devfreq_raw).hexdigest(),
                      old_callback_sha256=hashlib.sha256(control.encode()).hexdigest(),
                      new_callbacks_sha256=hashlib.sha256(callbacks.encode()).hexdigest(),
                      inline_functions_sha256=hashlib.sha256(bodies.encode()).hexdigest())
    if any(hashlib.sha256(Path(path).read_bytes()).hexdigest()!=digest for path,digest in inputs.items()):
        raise RuntimeError('PM test actor or production source changed during tests')
    result['inputs_sha256']=inputs
    return result


class PMTests(unittest.TestCase):
    def test_actual_pm_client_with_owned_power_stack(self):
        run()


if __name__=='__main__':
    if '--source-root' in __import__('sys').argv:
        parser=argparse.ArgumentParser(description=__doc__)
        parser.add_argument('--source-root',type=Path,required=True)
        print(json.dumps(run(parser.parse_args().source_root),indent=2))
    else:unittest.main()
