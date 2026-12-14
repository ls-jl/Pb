# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Actual G17 JM reset worker, queue admission and slot/wait predicates."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import tempfile
from test_g17_opp_power import function
PROJECT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(PROJECT/'chromium/scripts'))
import compile_g17_candidate as compiler
PATCH='0020-g17-retire-jobs-only-after-successful-reset.patch'
CASES=('healthy','silent-healthy','init-fails','power-fails','suspended','override',
       'module-going','silent-module-going','busy','silent-busy')


def reset_methods(module, *, include_failure):
    text=(module/'backend/gpu/mali_kbase_jm_hw.c').read_text()
    rb=(module/'backend/gpu/mali_kbase_jm_rb.c').read_text()
    return '\n'.join([t[:t.index('#include')]for t in (text,rb)]+
        ([function(text,'static void kbasep_reset_failed(')]if include_failure else [])+
        [function(text,n)for n in ('static void kbasep_reset_timeout_worker(',
            'bool kbase_prepare_to_reset_gpu_locked(', 'int kbase_reset_gpu_silent(',
            'int kbase_reset_gpu_wait(')]+[function(rb,'int kbase_backend_slot_free(')])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root',type=Path,required=True)
    parser.add_argument('--work-dir',type=Path)
    parser.add_argument('--control-only',action='store_true')
    args=parser.parse_args();resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    source=args.source_root.resolve()
    if (subprocess.check_output(['git','-C',str(source),'rev-parse','HEAD'],text=True).strip()!=compiler.REVISION or
            subprocess.check_output(['git','-C',str(source),'status','--porcelain','--untracked-files=no'],text=True)):
        raise ValueError('Requires clean pinned source')
    patch=PROJECT/'chromium/driver-patches'/PATCH
    relative='backend/gpu/mali_kbase_jm_hw.c'
    actors=[Path(__file__),Path(__file__).with_name('g17_reset_lifetime_test.c'),Path(__file__).with_name('g17_reset_init_test.c'),Path(__file__).with_name('test_g17_opp_power.py'),
        PROJECT/'chromium/scripts/compile_g17_candidate.py',source/compiler.BIFROST/relative,
        source/compiler.BIFROST/'backend/gpu/mali_kbase_jm_rb.c',
        source/compiler.BIFROST/'backend/gpu/mali_kbase_pm_driver.c',
        PROJECT/'chromium/driver-overlays/pen_mali_pm.c',PROJECT/'chromium/driver-overlays/pen_mali_pm.h',
        *[PROJECT/'chromium/driver-patches'/name for name in compiler.TARGET_PATCHES['g17-jobs']]]
    if not args.control_only:actors.append(patch)
    inputs={str(p):hashlib.sha256(p.read_bytes()).hexdigest()for p in actors}
    results={}
    with tempfile.TemporaryDirectory(prefix='pen-g17-reset-',dir=args.work_dir)as tmp:
        root=Path(tmp);module=compiler.stage_module_inputs(source,root/'staged','g17-jobs')
        for name in compiler.TARGET_PATCHES['g17-jobs']:
            subprocess.run(['git','apply','--whitespace=error-all',str(PROJECT/'chromium/driver-patches'/name)],cwd=root/'staged',check=True,timeout=10)
        for variant in (('control',)if args.control_only else ('control','candidate')):
            if variant=='candidate':
                subprocess.run(['git','apply','--check','--whitespace=error-all',str(patch)],cwd=root/'staged',check=True,timeout=10)
                subprocess.run(['git','apply','--whitespace=error-all',str(patch)],cwd=root/'staged',check=True,timeout=10)
            bodies=reset_methods(module,include_failure=variant=='candidate')
            (root/'g17_reset_methods.inc').write_text(bodies);binary=root/variant
            subprocess.run(['cc','-std=gnu11','-O0','-g','-Wall','-Wextra','-Werror','-Wno-unused-function',
                '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie',
                *(['-DOLD_CONTROL=1']if variant=='control'else []),'-I'+str(root),
                str(Path(__file__).with_name('g17_reset_lifetime_test.c')),'-o',str(binary)],check=True,timeout=30)
            cases=('healthy','init-fails')if variant=='control'else CASES
            for case in cases:
                done=subprocess.run([str(binary),case],text=True,capture_output=True,timeout=8,
                    env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
                if variant=='control':
                    if done.returncode!=-6 or '!dma_live'not in done.stderr:
                        raise RuntimeError('Old worker did not reproduce premature retirement: '+done.stderr)
                elif done.returncode or done.stderr:raise RuntimeError(case+': '+done.stderr)
            results[variant]=dict(cases=list(cases),actual_methods_sha256=hashlib.sha256(bodies.encode()).hexdigest())
            init=(module/'backend/gpu/mali_kbase_pm_driver.c').read_text()
            init_body=init[:init.index('#include')]+function(init,'int kbase_pm_init_hw(')
            (root/'g17_reset_init_method.inc').write_text(init_body)
            init_binary=root/(variant+'-hw-init')
            subprocess.run(['cc','-std=gnu11','-O0','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie',
                '-I'+str(root),str(Path(__file__).with_name('g17_reset_init_test.c')),'-o',str(init_binary)],check=True,timeout=30)
            init_cases=('reset-error',)if variant=='control'else ('healthy','reset-error','power-error','override')
            for case in init_cases:
                done=subprocess.run([str(init_binary),case],text=True,capture_output=True,timeout=8,
                    env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
                if variant=='control':
                    if done.returncode!=-6 or 'reenables==0'not in done.stderr:
                        raise RuntimeError('Old init did not reproduce erroneous counter restart: '+done.stderr)
                elif done.returncode or done.stderr:raise RuntimeError(case+': '+done.stderr)
            results[variant].update(init_cases=list(init_cases),actual_init_sha256=hashlib.sha256(init_body.encode()).hexdigest())
    if any(hashlib.sha256(Path(p).read_bytes()).hexdigest()!=s for p,s in inputs.items()):raise RuntimeError('Reset inputs changed')
    print(json.dumps(dict(results=results,inputs_sha256=inputs,actual_worker_and_entry_methods=True,
        kernel_services_and_hardware_mocked=True,physical_reset_tested=False,
        failed_waiters_intentionally_remain_blocked=True,driver_loading_allowed=False,hardware_accepted=False),indent=2))


if __name__=='__main__':main()
