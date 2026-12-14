# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Test actual JM admission/PM/soft-job bodies, before and after patch0019."""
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
CASES=('pre-error','power-error','normal','nested','nested-pre-error','nested-post-error','suspend','legacy-error',
       'soft-fatal','soft-power-error','soft-normal','soft-suspend','kick-fatal','kick-normal')
FILES=('mali_kbase_pm.c','mali_kbase_pm.h','mali_kbase_softjobs.c','mali_kbase_js.c','mali_kbase_jm.c')
PATCH='0019-g17-check-job-pm-reference-acquisition.patch'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root',type=Path,required=True)
    parser.add_argument('--work-dir',type=Path)
    parser.add_argument('--control-only',action='store_true')
    args=parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    source=args.source_root.resolve()
    if (subprocess.check_output(['git','-C',str(source),'rev-parse','HEAD'],text=True).strip()!=compiler.REVISION
            or subprocess.check_output(['git','-C',str(source),'status','--porcelain','--untracked-files=no'],text=True)):
        raise ValueError('Requires clean pinned source')
    patch=PROJECT/'chromium/driver-patches'/PATCH
    actors=[Path(__file__),Path(__file__).with_name('g17_job_admission_test.c'),
        Path(__file__).with_name('test_g17_opp_power.py'),PROJECT/'chromium/scripts/compile_g17_candidate.py',
        *[source/compiler.BIFROST/name for name in FILES],
        *[PROJECT/'chromium/driver-patches'/name for name in compiler.TARGET_PATCHES['g17-mmio']]]
    if not args.control_only:actors.append(patch)
    inputs={str(path):hashlib.sha256(path.read_bytes()).hexdigest()for path in actors}
    results={}
    with tempfile.TemporaryDirectory(prefix='pen-g17-jobs-',dir=args.work_dir)as temporary:
        root=Path(temporary); module=compiler.stage_module_inputs(source,root/'staged','g17-mmio')
        for name in compiler.TARGET_PATCHES['g17-mmio']:
            subprocess.run(['git','apply','--whitespace=error-all',str(PROJECT/'chromium/driver-patches'/name)],
                cwd=root/'staged',check=True,timeout=10)
        for variant in (('control',)if args.control_only else ('control','candidate')):
            if variant=='candidate':
                subprocess.run(['git','apply','--check','--whitespace=error-all',str(patch)],cwd=root/'staged',check=True,timeout=10)
                subprocess.run(['git','apply','--whitespace=error-all',str(patch)],cwd=root/'staged',check=True,timeout=10)
            pm=(module/'mali_kbase_pm.c').read_text()
            soft=(module/'mali_kbase_softjobs.c').read_text()
            jm=(module/'mali_kbase_jm.c').read_text()
            names=(['static int kbase_pm_context_active_acquire(']if variant=='candidate'else [])+[
                'int kbase_pm_context_active_handle_suspend(']
            if variant=='candidate':names+=['int kbase_pm_context_active_handle_suspend_checked(']
            names+=['void kbase_pm_context_idle(']
            bodies='\n'.join([text[:text.index('#include')]for text in (pm,soft,jm)]+
                [function(pm,name)for name in names]+
                ([]if variant=='candidate'else ['#define kbase_pm_context_active_handle_suspend_checked kbase_pm_context_active_handle_suspend'])+
                [function(soft,'static int kbase_dump_cpu_gpu_time('),function(jm,'static bool kbase_jm_next_job(')])
            (root/'g17_job_methods.inc').write_text(bodies)
            binary=root/variant
            subprocess.run(['cc','-std=gnu11','-O0','-g','-Wall','-Wextra','-Werror',
                '-Wno-unused-function','-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie',
                '-I'+str(root),str(Path(__file__).with_name('g17_job_admission_test.c')),'-o',str(binary)],check=True,timeout=30)
            cases=('pre-error','power-error','soft-fatal','kick-fatal')if variant=='control'else CASES
            for case in cases:
                done=subprocess.run([str(binary),case],capture_output=True,text=True,timeout=8,
                    env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
                if variant=='control':
                    if done.returncode!=-6 or 'Assertion' not in done.stderr:
                        raise RuntimeError('Old job admission did not reproduce '+case+': '+done.stderr)
                elif done.returncode or done.stderr:raise RuntimeError(case+': '+done.stderr)
            results[variant]=dict(cases=list(cases),actual_methods_sha256=hashlib.sha256(bodies.encode()).hexdigest())
    if any(hashlib.sha256(Path(path).read_bytes()).hexdigest()!=digest for path,digest in inputs.items()):
        raise RuntimeError('Job admission inputs changed during test')
    print(json.dumps(dict(results=results,inputs_sha256=inputs,actual_pm_softjob_jm_methods=True,
        power_and_scheduler_boundaries_mocked=True,submitted_dma_cancellation_tested=False,hardware_accepted=False),indent=2))


if __name__=='__main__':main()
