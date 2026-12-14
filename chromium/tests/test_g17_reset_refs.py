# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Execute the real reset worker, coordinator, PM return and wait predicates."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import tempfile
from test_g17_reset_lifetime import PROJECT,compiler,reset_methods
from test_g17_opp_power import function

PATCH='0038-g17-return-reset-references-after-complete-fatal-drain.patch'
CASES=('healthy','suspended','busy','silent-busy','module-going','silent-module-going',
       'hardware-error','counter-error','power-error','late-error','foreign-refs','no-pm-foreign',
       'retain-physical','retain-counter','retain-context','retain-pm','retain-client',
       'retain-pm-proof','retain-client-proof','retain-owner-count','retain-counter-join',
       'retain-counter-abort','retain-sampling','retain-cancel','retain-rings')


def methods(module,old=False):
    text=(module/'backend/gpu/mali_kbase_jm_hw.c').read_text()
    header=(module/'backend/gpu/mali_kbase_pm_internal.h').read_text()
    body='\n'.join(function(header,n) for n in ('static inline void kbase_pm_lock(', 'static inline void kbase_pm_unlock('))
    body+='\n'+function(text,'static void kbasep_reset_quiesce(' if old else 'static noinline int kbasep_reset_quiesce(')
    if not old:body+='\n'+function((module/'mali_kbase_pm.c').read_text(),'int kbase_pm_retire_failed_reset(')
    return body+'\n'+reset_methods(module,include_failure=True)+'\n'+function(text,'int kbase_reset_gpu_wait_result(')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source-root',type=Path,required=True)
    p.add_argument('--control-only',action='store_true');a=p.parse_args();source=a.source_root.resolve()
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    if subprocess.check_output(['git','-C',str(source),'rev-parse','HEAD'],text=True).strip()!=compiler.REVISION or subprocess.check_output(['git','-C',str(source),'status','--porcelain','--untracked-files=no'],text=True):
        raise ValueError('Requires the clean pinned non-Android source')
    here=Path(__file__).parent
    actors=[Path(__file__),here/'g17_reset_refs_test.c',here/'g17_reset_lifetime_test.c',here/'test_g17_reset_lifetime.py',
      here/'test_g17_opp_power.py',PROJECT/'chromium/scripts/compile_g17_candidate.py',
      source/compiler.BIFROST/'mali_kbase_pm.c',source/compiler.BIFROST/'backend/gpu/mali_kbase_jm_hw.c',
      source/compiler.BIFROST/'backend/gpu/mali_kbase_pm_internal.h',
      *[PROJECT/'chromium/driver-patches'/n for n in compiler.TARGET_PATCHES['g17-devfreq-lifecycle']]]
    if not a.control_only:actors.append(PROJECT/'chromium/driver-patches'/PATCH)
    inputs={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in actors};results={}
    with tempfile.TemporaryDirectory(prefix='pen-reset-refs-') as tmp:
        root=Path(tmp);module=compiler.stage_module_inputs(source,root/'module','g17-devfreq-lifecycle')
        for name in compiler.TARGET_PATCHES['g17-devfreq-lifecycle']:
            subprocess.run(['git','apply','--whitespace=error-all',str(PROJECT/'chromium/driver-patches'/name)],cwd=root/'module',check=True,timeout=15)
        variants=('control',) if a.control_only else ('control','candidate','ignore-pm-proof','ignore-client-proof',
          'ignore-owner','ignore-count','forget-owner-clear','ignore-duplicate','skip-pm-return',
          'ignore-return-error','extra-module-put','failed-is-retired','clear-failed','early-publication',
          'skip-runpool-lock','skip-pm-lock','skip-pm-unlock')
        for variant in variants:
            if variant=='candidate':subprocess.run(['git','apply','--whitespace=error-all',str(PROJECT/'chromium/driver-patches'/PATCH)],cwd=root/'module',check=True,timeout=15)
            body=methods(module,old=variant=='control');selected=None;reason=None
            if variant in ('ignore-pm-proof','ignore-client-proof'):
                token='!pen_mali_pm_is_drained(kbdev)' if variant=='ignore-pm-proof' else '!kbase_devfreq_is_drained(kbdev)'
                assert body.count(token)==1;body=body.replace(token,'false',1)
                selected=('retain-pm-proof',) if variant=='ignore-pm-proof' else ('retain-client-proof',);reason='module_refs==foreign_modules+1'
            elif variant=='ignore-owner':
                token='if (kbdev->hwaccess.backend.pen_reset_has_pm_ref)';assert body.count(token)==1
                body=body.replace(token,'if (true)',1);selected=('no-pm-foreign',);reason='module_refs==foreign_modules && d.pm.active_count=='
            elif variant=='ignore-count':
                token='if (kbdev->pm.active_count <= 0)';assert body.count(token)==1
                body=body.replace(token,'if (false)',1);selected=('retain-owner-count',);reason='module_refs==foreign_modules+1'
            elif variant=='forget-owner-clear':
                original=function(body,'int kbase_pm_retire_failed_reset(')
                token='kbdev->hwaccess.backend.pen_reset_has_pm_ref = false;';assert original.count(token)==1
                body=body.replace(original,original.replace(token,'',1),1);selected=('hardware-error',);reason='!d.hwaccess.backend.pen_reset_has_pm_ref'
            elif variant=='ignore-duplicate':
                token='if (smp_load_acquire(&kbdev->pen_reset_retired))';assert body.count(token)==1
                body=body.replace(token,'if (false)',1);selected=('hardware-error',);reason='kbase_pm_retire_failed_reset(&d)==-EALREADY'
            elif variant in ('skip-pm-return','ignore-return-error'):
                token='error = kbase_pm_retire_failed_reset(kbdev);';assert body.count(token)==1
                body=body.replace(token,'error = 0;' if variant=='skip-pm-return' else 'kbase_pm_retire_failed_reset(kbdev);',1)
                selected=('hardware-error',) if variant=='skip-pm-return' else ('retain-client-proof',)
                reason='module_refs==foreign_modules && d.pm.active_count==' if variant=='skip-pm-return' else 'module_refs==foreign_modules+1'
            elif variant=='extra-module-put':
                original=function(body,'static void kbasep_reset_timeout_worker(');at=original.rindex('module_put(THIS_MODULE);')
                altered=original[:at]+original[at:].replace('module_put(THIS_MODULE);','module_put(THIS_MODULE); module_put(THIS_MODULE);',1)
                body=body.replace(original,altered,1)
                selected=('hardware-error',);reason='module_refs'
            elif variant=='failed-is-retired':
                original=function(body,'int kbase_reset_gpu_wait(')
                token='smp_load_acquire(&kbdev->pen_reset_retired)';assert original.count(token)==1
                body=body.replace(original,original.replace(token,'atomic_read(&kbdev->hwaccess.backend.reset_gpu) == KBASE_RESET_GPU_FAILED',1),1)
                selected=('retain-pm',);reason='kbase_reset_gpu_wait(&d)==-EWOULDBLOCK'
            elif variant=='clear-failed':
                original=function(body,'static void kbasep_reset_timeout_worker(');at=original.rindex('module_put(THIS_MODULE);')
                altered=original[:at]+'atomic_set(&kbdev->hwaccess.backend.reset_gpu, KBASE_RESET_GPU_NOT_PENDING);\n'+original[at:]
                body=body.replace(original,altered,1)
                selected=('hardware-error',);reason='d.hwaccess.backend.reset_gpu.value==KBASE_RESET_GPU_FAILED'
            elif variant=='early-publication':
                original=function(body,'int kbase_pm_retire_failed_reset(')
                token='\t\tif (!error)\n\t\t\tsmp_store_release(&kbdev->pen_reset_retired, true);';assert original.count(token)==1
                altered=original.replace(token,'',1).replace('\t\tif (kbdev->hwaccess.backend.pen_reset_has_pm_ref)', '\t\tsmp_store_release(&kbdev->pen_reset_retired, true);\n\t\tif (kbdev->hwaccess.backend.pen_reset_has_pm_ref)',1)
                body=body.replace(original,altered,1);selected=('hardware-error',);reason='!d->pen_reset_retired'
            elif variant in ('skip-runpool-lock','skip-pm-lock','skip-pm-unlock'):
                token={'skip-runpool-lock':'mutex_lock(&kbdev->js_data.runpool_mutex);',
                  'skip-pm-lock':'mutex_lock(&kbdev->pm.lock);','skip-pm-unlock':'mutex_unlock(&kbdev->pm.lock);'}[variant]
                assert body.count(token)>=1;body=body.replace(token,'',1);selected=('hardware-error',)
                reason={'skip-runpool-lock':'d->js_data.runpool_mutex.held',
                  'skip-pm-lock':'d->pm.lock.held','skip-pm-unlock':'!retire_client->pm.lock.held'}[variant]
            (root/'g17_reset_methods.inc').write_text(body)
            binary=root/variant
            subprocess.run(['cc','-std=gnu11','-O0','-g','-Wall','-Wextra','-Werror','-Wno-unused-function','-Wno-unused-variable',
              '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie',
              '-DMALI_USE_CSF=0',
              *['-DPEN_GPU_STOCK_'+n+'=1' for n in ('COUNTER_DRAIN','COUNTER_TERMINAL','CONTEXT_CLOSE','CONTEXT_DRAIN',
                   'PRIVILEGED_RETIRE','INSTRUMENTATION_STOP','PM_DRAIN','DEVFREQ_LIFECYCLE')],
              *(['-DRESET_REFS_OLD_CONTROL=1'] if variant=='control' else ['-DPEN_GPU_STOCK_RESET_REFS=1']),
              '-I'+str(root),str(here/'g17_reset_refs_test.c'),'-o',str(binary)],check=True,timeout=30)
            cases=('hardware-error','counter-error') if variant=='control' else (selected or CASES)
            for case in cases:
                d=subprocess.run([str(binary),case],capture_output=True,text=True,timeout=10,
                    env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
                if variant=='control':
                    if d.returncode!=-6 or 'module_refs==foreign_modules && d.pm.active_count==' not in d.stderr:raise RuntimeError('Old retained-reference control not reproduced: '+case+': '+d.stderr)
                elif reason:
                    if d.returncode!=-6 or reason not in d.stderr:raise RuntimeError('Reset reference mutation not rejected: '+variant+': '+d.stderr)
                elif d.returncode or d.stderr:raise RuntimeError(case+': '+d.stderr)
            results[variant]=dict(cases=list(cases),actual_methods_sha256=hashlib.sha256(body.encode()).hexdigest())
    assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==v for p,v in inputs.items())
    print(json.dumps(dict(results=results,inputs_sha256=inputs,actual_worker_coordinator_and_pm_return=True,
       kernel_services_and_hardware_mocked=True,hardware_accepted=False,driver_loading_allowed=False),indent=2))


if __name__=='__main__':main()
