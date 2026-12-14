# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Explicit diagnostic fault: actual entry, consume, reset worker and init HW."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import tempfile
from test_g17_reset_refs import compiler, methods, PROJECT
from test_g17_opp_power import function

PATCH='0040-g17-add-one-shot-diagnostic-init-failure.patch'
CASES=('permission','invalid','busy','module-going','already-armed','already-consumed','already-cancelled',
       'provider-error','retired','retained','physical-retained','foreign-refs',
       'early-counter-error','suspended','independent-device')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root',type=Path,required=True)
    parser.add_argument('--control-only',action='store_true')
    args=parser.parse_args();resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    source=args.source_root.resolve()
    if (subprocess.check_output(['git','-C',str(source),'rev-parse','HEAD'],text=True).strip()!=compiler.REVISION or
            subprocess.check_output(['git','-C',str(source),'status','--porcelain','--untracked-files=no'],text=True)):
        raise ValueError('Requires clean pinned non-Android source')
    here=Path(__file__).parent
    actors=[Path(__file__),here/'g17_reset_fault_test.c',here/'g17_reset_lifetime_test.c',
            here/'g17_reset_init_test.c',here/'test_g17_reset_refs.py',here/'test_g17_reset_lifetime.py',
            here/'test_g17_opp_power.py',PROJECT/'chromium/scripts/compile_g17_candidate.py',
            *[PROJECT/'chromium/driver-patches'/p for p in compiler.TARGET_PATCHES['g17-reset-status']]]
    if not args.control_only:actors.append(PROJECT/'chromium/driver-patches'/PATCH)
    inputs={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in actors};results={}
    with tempfile.TemporaryDirectory(prefix='pen-reset-fault-') as tmp:
        root=Path(tmp);module=compiler.stage_module_inputs(source,root/'module','g17-reset-status')
        for name in compiler.TARGET_PATCHES['g17-reset-status']:
            subprocess.run(['git','apply','--whitespace=error-all',str(PROJECT/'chromium/driver-patches'/name)],
                           cwd=root/'module',check=True,timeout=15)
        hw=module/'backend/gpu/mali_kbase_jm_hw.c';core=module/'mali_kbase_core_linux.c'
        assert 'int kbase_reset_gpu_test_request(' not in hw.read_text()
        results['control']='no-diagnostic-fault-entry'
        if not args.control_only:
            subprocess.run(['git','apply','--whitespace=error-all',str(PROJECT/'chromium/driver-patches'/PATCH)],
                           cwd=root/'module',check=True,timeout=15)
            consume=function(hw.read_text(),'bool kbase_reset_gpu_test_fault(')
            request=function(hw.read_text(),'int kbase_reset_gpu_test_request(')
            debugfs='\n'.join(function(core.read_text(),n) for n in
                ('static int kbase_device_debugfs_reset_fault_read(', 'static int kbase_device_debugfs_reset_fault_write(',
                 'static int kbase_device_debugfs_reset_status_read('))
            assert 'debugfs_create_file("reset_fault", 0600,' in core.read_text()
            assert 'DEFINE_DEBUGFS_ATTRIBUTE(fops_reset_fault, &kbase_device_debugfs_reset_fault_read,' in core.read_text()
            assert '&fops_reset_fault)' in function(core.read_text(),'static struct dentry *init_debugfs(')
            (root/'g17_reset_methods.inc').write_text(consume+'\n'+methods(module))
            (root/'g17_reset_fault_request.inc').write_text(request)
            (root/'g17_reset_fault_debugfs.inc').write_text(debugfs)
            binary=root/'fault-test'
            flags=['-std=gnu11','-O0','-g','-Wall','-Wextra','-Werror','-Wno-unused-function',
                '-Wno-unused-variable','-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie',
                '-DMALI_USE_CSF=0',*['-DPEN_GPU_STOCK_'+n+'=1' for n in ('COUNTER_DRAIN','COUNTER_TERMINAL',
                'CONTEXT_CLOSE','CONTEXT_DRAIN','PRIVILEGED_RETIRE','INSTRUMENTATION_STOP','PM_DRAIN',
                'DEVFREQ_LIFECYCLE','RESET_REFS','RESET_STATUS','RESET_FAULT')],'-I'+str(root),'-I'+str(here)]
            subprocess.run(['cc',*flags,str(here/'g17_reset_fault_test.c'),'-o',str(binary)],check=True,timeout=30)
            def run(path,cases):
                for case in cases:
                    done=subprocess.run([str(path),case],capture_output=True,text=True,timeout=10,
                        env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
                    if done.returncode or done.stderr:raise RuntimeError(case+': '+done.stderr)
            run(binary,CASES);results['pipeline']=dict(cases=CASES,
                methods_sha256=hashlib.sha256((consume+request+debugfs+methods(module)).encode()).hexdigest())
            # A second boundary runs the full real init-hardware method, not the worker's hardware spy.
            driver=module/'backend/gpu/mali_kbase_pm_driver.c'
            init=function(driver.read_text(),'int kbase_pm_init_hw(')
            (root/'g17_reset_init_method.inc').write_text(init)
            (root/'g17_reset_fault_consume.inc').write_text(consume)
            init_binary=root/'init-test'
            subprocess.run(['cc',*flags,str(here/'g17_reset_init_test.c'),'-o',str(init_binary)],check=True,timeout=30)
            cases=('healthy','reset-error','power-error','override','fault-armed','fault-idle','fault-unarmed','fault-consumed','fault-cancelled')
            run(init_binary,cases);results['actual_init']=dict(cases=cases,method_sha256=hashlib.sha256(init.encode()).hexdigest())
            variants={
                'no-admin':(consume,request,debugfs.replace('if (!capable(CAP_SYS_ADMIN))','if (false)'),('permission',)),
                'wrong-request':(consume,request,debugfs.replace('if (request != 1)','if (request == 1)'),('invalid',)),
                'reusable-quota':(consume,request.replace('if (atomic_read(&kbdev->pen_reset_fault))','if (false)'),debugfs,('already-consumed',)),
                'clear-on-consume':(consume.replace('atomic_cmpxchg(&kbdev->pen_reset_fault, 1, 2)',
                    'atomic_cmpxchg(&kbdev->pen_reset_fault, 1, 0)'),request,debugfs,('retired',)),
                'dispatch-under-lock':(consume,request.replace('spin_unlock_irqrestore(&kbdev->hwaccess_lock, flags);','(void)flags;'),debugfs,('retired',)),
            }
            for name,(bad_consume,bad_request,bad_debugfs,cases) in variants.items():
                assert (bad_consume,bad_request,bad_debugfs)!=(consume,request,debugfs)
                (root/'g17_reset_methods.inc').write_text(bad_consume+'\n'+methods(module))
                (root/'g17_reset_fault_request.inc').write_text(bad_request)
                (root/'g17_reset_fault_debugfs.inc').write_text(bad_debugfs)
                mutant=root/name
                subprocess.run(['cc',*flags,str(here/'g17_reset_fault_test.c'),'-o',str(mutant)],check=True,timeout=30)
                for case in cases:
                    done=subprocess.run([str(mutant),case],capture_output=True,text=True,timeout=10,
                        env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
                    if done.returncode!=-6 or 'Assertion' not in done.stderr:
                        raise RuntimeError('Fault gate mutation not rejected: '+name+': '+done.stderr)
                results[name]=dict(rejected_cases=cases)
            bad_consume=consume.replace('atomic_read(&kbdev->hwaccess.backend.reset_gpu) != KBASE_RESET_GPU_HAPPENING','false')
            assert bad_consume!=consume
            (root/'g17_reset_fault_consume.inc').write_text(bad_consume)
            bad_init=root/'no-active-reset-gate'
            subprocess.run(['cc',*flags,str(here/'g17_reset_init_test.c'),'-o',str(bad_init)],check=True,timeout=30)
            done=subprocess.run([str(bad_init),'fault-idle'],capture_output=True,text=True,timeout=10,
                env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
            if done.returncode!=-6 or 'Assertion' not in done.stderr:
                raise RuntimeError('Fault outside reset not rejected: '+done.stderr)
            results['no-active-reset-gate']=dict(rejected_cases=['fault-idle'])
            # An unconsumed request must be sealed before publishing an idle/failed reset.
            for name,indent,case in (('skip-idle-cancel','\t\t','suspended'),
                                     ('skip-failed-cancel','\t','early-counter-error')):
                body=consume+'\n'+methods(module)
                token='\n'+indent+'atomic_cmpxchg(&kbdev->pen_reset_fault, 1, 3);'
                assert body.count(token)==1
                (root/'g17_reset_methods.inc').write_text(body.replace(token,'',1))
                (root/'g17_reset_fault_request.inc').write_text(request)
                (root/'g17_reset_fault_debugfs.inc').write_text(debugfs)
                mutant=root/name
                subprocess.run(['cc',*flags,str(here/'g17_reset_fault_test.c'),'-o',str(mutant)],check=True,timeout=30)
                done=subprocess.run([str(mutant),case],capture_output=True,text=True,timeout=10,
                    env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
                if done.returncode!=-6 or 'Assertion' not in done.stderr:
                    raise RuntimeError('Unconsumed arm was not rejected: '+name+': '+done.stderr)
                results[name]=dict(rejected_cases=[case])
    if any(hashlib.sha256(Path(p).read_bytes()).hexdigest()!=v for p,v in inputs.items()):
        raise RuntimeError('Fault test inputs changed')
    print(json.dumps(dict(results=results,inputs_sha256=inputs,actual_gate_worker_consume_and_init=True,
        kernel_services_and_hardware_mocked=True,hardware_accepted=False,driver_loading_allowed=False),indent=2))


if __name__=='__main__':main()
