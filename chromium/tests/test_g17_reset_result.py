# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Actual diagnostic reset result, retaining the old storage wait barrier."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import tempfile
from test_g17_reset_lifetime import PROJECT,compiler,reset_methods
from test_g17_opp_power import function

PATCH='0021-g17-separate-reset-result-from-retirement-wait.patch'
CASES=('healthy','reset-error','power-error','async-error','retained-error','retained-specific',
       'retained-no-reason','retained-positive-reason','pending','happening')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root',type=Path,required=True)
    parser.add_argument('--work-dir',type=Path)
    parser.add_argument('--control-only',action='store_true')
    args=parser.parse_args();resource.setrlimit(resource.RLIMIT_CORE,(0,0));source=args.source_root.resolve()
    if (subprocess.check_output(['git','-C',str(source),'rev-parse','HEAD'],text=True).strip()!=compiler.REVISION or
            subprocess.check_output(['git','-C',str(source),'status','--porcelain','--untracked-files=no'],text=True)):
        raise ValueError('Requires clean pinned source')
    patch=PROJECT/'chromium/driver-patches'/PATCH
    actors=[Path(__file__),Path(__file__).with_name('g17_reset_result_test.c'),Path(__file__).with_name('g17_reset_lifetime_test.c'),
        Path(__file__).with_name('test_g17_reset_lifetime.py'),Path(__file__).with_name('test_g17_opp_power.py'),
        PROJECT/'chromium/scripts/compile_g17_candidate.py',
        *[source/compiler.BIFROST/p for p in ('backend/gpu/mali_kbase_jm_hw.c','backend/gpu/mali_kbase_jm_rb.c','mali_kbase_core_linux.c','mali_kbase_reset_gpu.h')],
        *[PROJECT/'chromium/driver-patches'/p for p in compiler.TARGET_PATCHES['g17-reset']]]
    if not args.control_only:actors.append(patch)
    inputs={str(p):hashlib.sha256(p.read_bytes()).hexdigest()for p in actors};results={}
    with tempfile.TemporaryDirectory(prefix='pen-g17-result-',dir=args.work_dir)as tmp:
        root=Path(tmp);module=compiler.stage_module_inputs(source,root/'staged','g17-reset')
        for name in compiler.TARGET_PATCHES['g17-reset']:
            subprocess.run(['git','apply','--whitespace=error-all',str(PROJECT/'chromium/driver-patches'/name)],cwd=root/'staged',check=True,timeout=10)
        for variant in (('control',)if args.control_only else ('control','candidate')):
            if variant=='candidate':
                subprocess.run(['git','apply','--check','--whitespace=error-all',str(patch)],cwd=root/'staged',check=True,timeout=10)
                subprocess.run(['git','apply','--whitespace=error-all',str(patch)],cwd=root/'staged',check=True,timeout=10)
            body=reset_methods(module,include_failure=True);(root/'g17_reset_methods.inc').write_text(body)
            hw=(module/'backend/gpu/mali_kbase_jm_hw.c').read_text();core=(module/'mali_kbase_core_linux.c').read_text()
            result_body='\n'.join([core[:core.index('#include')],function(hw,'bool kbase_prepare_to_reset_gpu(')]+
                ([function(hw,'int kbase_reset_gpu_wait_result(')]if variant=='candidate'else [])+
                [function(core,'static void trigger_reset('),function(core,'static int kbase_device_debugfs_reset_write(')])
            (root/'g17_reset_result_methods.inc').write_text(result_body);binary=root/variant
            subprocess.run(['cc','-std=gnu11','-O0','-g','-Wall','-Wextra','-Werror','-Wno-unused-function',
                '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie',
                *(['-DOLD_RESULT_CONTROL=1']if variant=='control'else []),'-I'+str(root),
                str(Path(__file__).with_name('g17_reset_result_test.c')),'-o',str(binary)],check=True,timeout=30)
            cases=('reset-error','retained-error')if variant=='control'else CASES
            for case in cases:
                done=subprocess.run([str(binary),case],text=True,capture_output=True,timeout=8,
                    env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
                if variant=='control':
                    if done.returncode!=-6 or 'result=='not in done.stderr:
                        raise RuntimeError('Old diagnostic did not reproduce blocked failure result: '+done.stderr)
                elif done.returncode or done.stderr:raise RuntimeError(case+': '+done.stderr)
            results[variant]=dict(cases=list(cases),actual_methods_sha256=hashlib.sha256((body+result_body).encode()).hexdigest())
    if any(hashlib.sha256(Path(p).read_bytes()).hexdigest()!=s for p,s in inputs.items()):raise RuntimeError('Result inputs changed')
    print(json.dumps(dict(results=results,inputs_sha256=inputs,actual_debugfs_trigger_worker_and_wait=True,
        kernel_services_layouts_and_hardware_mocked=True,retirement_barrier_preserved=True,
        failed_context_recovery_complete=False,hardware_accepted=False),indent=2))


if __name__=='__main__':main()
