# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Actual release/ring methods and context waits; hardware/JD boundaries are spies."""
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

PATCH='0023-g17-retire-quiesced-rings-and-wait-for-context-drain.patch'
RING_CASES=('submitted','wrapped','software','ready','protected-prev','core-wait','return-to-js',
    'protected-hwcnt','protected-idle','no-proof','powered',
    'wrong-phase','already-retired','counter-desired','bad-count','bad-state','unexpected-renderpass','null-atom')
WAIT_CASES=('normal','fatal','hardware-pending','schedule-pending','already-drained','only-scheduled')
WORKER_CASES=tuple(f'{where}-{stop}-{ring}'for where in ('reset','power')
    for stop in ('ok','on')for ring in ('ok','corrupt'))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root',type=Path,required=True)
    parser.add_argument('--work-dir',type=Path)
    args=parser.parse_args();source=args.source_root.resolve();resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    if (subprocess.check_output(['git','-C',str(source),'rev-parse','HEAD'],text=True).strip()!=compiler.REVISION or
        subprocess.check_output(['git','-C',str(source),'status','--porcelain','--untracked-files=no'],text=True)):
        raise ValueError('Requires clean pinned source')
    actors=[Path(__file__),Path(__file__).with_name('g17_ring_retire_test.c'),
        Path(__file__).with_name('g17_context_wait_test.c'),Path(__file__).with_name('test_g17_opp_power.py'),
        Path(__file__).with_name('g17_retire_worker_test.c'),Path(__file__).with_name('g17_reset_lifetime_test.c'),
        Path(__file__).with_name('test_g17_reset_lifetime.py'),
        PROJECT/'chromium/scripts/compile_g17_candidate.py',
        *[source/compiler.BIFROST/p for p in ('backend/gpu/mali_kbase_jm_hw.c','backend/gpu/mali_kbase_jm_rb.c','mali_kbase_jm.c','jm/mali_kbase_jm_defs.h')],
        *[PROJECT/'chromium/driver-patches'/p for p in (*compiler.TARGET_PATCHES['g17-quiesce'],PATCH)]]
    inputs={str(p):hashlib.sha256(p.read_bytes()).hexdigest()for p in actors};results={}
    with tempfile.TemporaryDirectory(prefix='pen-ring-retire-',dir=args.work_dir)as tmp:
        root=Path(tmp);module=compiler.stage_module_inputs(source,root/'staged','g17-quiesce')
        for name in compiler.TARGET_PATCHES['g17-quiesce']:
            subprocess.run(['git','apply','--whitespace=error-all',str(PROJECT/'chromium/driver-patches'/name)],cwd=root/'staged',check=True,timeout=10)
        enums=(module/'jm/mali_kbase_jm_defs.h').read_text();enum_body=enums[:enums.index('#ifndef')]
        for name in ('kbase_atom_gpu_rb_state','kbase_atom_enter_protected_state','kbase_atom_exit_protected_state'):
            start=enums.index('\nenum '+name+' {')+1;end=enums.index('\n};',start)+3
            enum_body+=enums[start:end]+'\n'
        (root/'g17_ring_enums.inc').write_text(enum_body)
        jm=(module/'mali_kbase_jm.c').read_text()
        for variant in ('control','candidate'):
            if variant=='candidate':
                subprocess.run(['git','apply','--check','--whitespace=error-all',str(PROJECT/'chromium/driver-patches'/PATCH)],cwd=root/'staged',check=True,timeout=10)
                subprocess.run(['git','apply','--whitespace=error-all',str(PROJECT/'chromium/driver-patches'/PATCH)],cwd=root/'staged',check=True,timeout=10)
            hw=(module/'backend/gpu/mali_kbase_jm_hw.c').read_text();rb=(module/'backend/gpu/mali_kbase_jm_rb.c').read_text()
            release=rb[rb.rindex('\nstatic void kbase_gpu_release_atom('):]
            ring_body=rb[:rb.index('#include')]+function(jm,'struct kbase_jd_atom *kbase_jm_complete(')+function(release,'static void kbase_gpu_release_atom(')
            ring_body+='\n'.join(function(rb,name)for name in ('static struct kbase_jd_atom *kbase_gpu_dequeue_atom(', 'struct kbase_jd_atom *kbase_gpu_inspect('))
            if variant=='control':ring_body+=function(rb,'void kbase_backend_reset(')
            else:
                start=rb.index('\n#ifdef PEN_GPU_STOCK_RING_RETIRE\n#if MALI_INCREMENTAL_RENDERING_JM')
                end=rb.index('\n#endif\n\n/**\n * should_stop_next_atom',start)+len('\n#endif\n')
                ring_body+=rb[start:end]
            wait_body=hw[:hw.index('#include')]+function(hw,'int kbase_reset_gpu_wait(')+function(hw,'void kbase_jm_wait_for_zero_jobs(')
            worker_body=function(hw,'static void kbasep_reset_quiesce(')+'\n'+reset_methods(module,include_failure=True)
            (root/'g17_ring_methods.inc').write_text(ring_body);(root/'g17_context_wait_methods.inc').write_text(wait_body)
            (root/'g17_reset_methods.inc').write_text(worker_body)
            for kind,cases in (('ring',('submitted','software')if variant=='control'else RING_CASES),
                               ('context',('normal',)if variant=='control'else WAIT_CASES),
                               ('worker',('reset-ok-ok',)if variant=='control'else WORKER_CASES)):
                binary=root/(variant+'-'+kind)
                command=['cc','-std=gnu11','-O0','-g','-Wall','-Wextra','-Werror','-Wno-unused-function',
                    '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie','-I'+str(root)]
                if kind=='ring':command+=['-DOLD_RING_CONTROL=1']if variant=='control'else['-DPEN_GPU_STOCK_RING_RETIRE=1','-DMALI_INCREMENTAL_RENDERING_JM=0']
                filename={'ring':'g17_ring_retire_test.c','context':'g17_context_wait_test.c',
                    'worker':'g17_retire_worker_test.c'}[kind]
                command += [str(Path(__file__).with_name(filename)),'-o',str(binary)]
                subprocess.run(command,check=True,timeout=30)
                for case in cases:
                    done=subprocess.run([str(binary),case],text=True,capture_output=True,timeout=8,
                        env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
                    if variant=='control':
                        if done.returncode!=-6 or 'Assertion'not in done.stderr:raise RuntimeError('Control did not reproduce: '+done.stderr)
                    elif done.returncode or done.stderr:raise RuntimeError(kind+'/'+case+': '+done.stderr)
                if kind=='ring'and variant=='candidate':
                    invalid=[s.replace('MALI_INCREMENTAL_RENDERING_JM=0','MALI_INCREMENTAL_RENDERING_JM=1')for s in command]
                    rejected=subprocess.run(invalid,capture_output=True,text=True,timeout=30)
                    if not rejected.returncode or 'Fatal ring retirement needs coordinated incremental-renderpass recovery'not in rejected.stderr:
                        raise RuntimeError('Actual incremental-renderpass compile guard did not reject')
                body={'ring':ring_body,'context':wait_body,'worker':worker_body}[kind]
                results[variant+'-'+kind]=dict(cases=list(cases),actual_body_sha256=hashlib.sha256(body.encode()).hexdigest())
    if any(hashlib.sha256(Path(p).read_bytes()).hexdigest()!=digest for p,digest in inputs.items()):raise RuntimeError('Retirement inputs changed')
    print(json.dumps(dict(results=results,inputs_sha256=inputs,actual_ring_release_dequeue_and_wait=True,
        kernel_layout_hardware_pm_and_jd_callbacks_mocked=True,all_contexts_and_fences_accepted=False,
        hardware_accepted=False),indent=2))


if __name__=='__main__':main()
