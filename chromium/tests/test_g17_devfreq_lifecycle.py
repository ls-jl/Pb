# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Run real init/term/fatal methods with actual owner and pthread serialization."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import tempfile
from test_g17_reset_lifetime import PROJECT,compiler
from test_g17_opp_power import function
from test_g17_devfreq_client import methods as parent_methods

PATCH='0037-g17-serialize-devfreq-init-term-and-fatal-drain.patch'
CASES=('normal','normal-first','pre-failed','late-init','failed-init','early-fatal','healthy-refusal',
       'init-vs-drain','term-vs-drain','drain-vs-term','double-drain','owned','foreign-owned','late-proof','remove-error')


def coordinator_tests(root,module,here):
    source=function((module/'backend/gpu/mali_kbase_jm_hw.c').read_text(),'static void kbasep_reset_quiesce(')
    results={}
    for variant in ('candidate','skip-call','swap-order','ignore-gate','ignore-error','under-pm-lock'):
        body=source;selected=('-1','0','3','4','5','6','7','8','9','10','11');reason=None
        call='error = kbase_devfreq_drain(kbdev);'
        if variant=='skip-call':body=body.replace(call,'error = 0;',1);selected=('-1',);reason='phase=='
        elif variant=='swap-order':
            body=body.replace('error = pen_mali_pm_drain(kbdev);',call,1)
            at=body.rindex(call);body=body[:at]+body[at:].replace(call,'error = pen_mali_pm_drain(kbdev);',1)
            selected=('-1',);reason='pm_proven'
        elif variant=='ignore-gate':
            token='if (!error)\n\t\t'+call;assert body.count(token)==1
            body=body.replace(token,call,1);selected=('10',);reason='pm_proven'
        elif variant=='ignore-error':body=body.replace(call,'kbase_devfreq_drain(kbdev);',1);selected=('11',);reason='logged_error=='
        elif variant=='under-pm-lock':
            body=body.replace(call,'{ mutex_lock(&kbdev->pm.lock); '+call+' mutex_unlock(&kbdev->pm.lock); }',1)
            selected=('-1',);reason='d->pm.lock=='
        (root/'devfreq_coordinator.inc').write_text(body);binary=root/('coordinator-'+variant)
        subprocess.run(['cc','-std=gnu11','-O0','-g','-Wall','-Wextra','-Werror','-Wno-unused-function',
          '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie',
          *['-DPEN_GPU_STOCK_'+n+'=1' for n in ('COUNTER_DRAIN','COUNTER_TERMINAL','CONTEXT_CLOSE',
              'INSTRUMENTATION_STOP','CONTEXT_DRAIN','PM_DRAIN','DEVFREQ_LIFECYCLE')],
          '-I'+str(root),str(here/'g17_devfreq_coordinator_test.c'),'-o',str(binary)],check=True,timeout=30)
        for case in selected:
            done=subprocess.run([str(binary),case],capture_output=True,text=True,timeout=10,
                env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
            if reason:
                if done.returncode!=-6 or reason not in done.stderr:raise RuntimeError('Coordinator mutation not refused: '+variant+': '+done.stderr)
            elif done.returncode or done.stderr:raise RuntimeError('Coordinator '+case+': '+done.stderr)
        results[variant]=dict(cases=list(selected),actual_coordinator_sha256=hashlib.sha256(body.encode()).hexdigest())
    return results


def methods(module):
    text=(module/'backend/gpu/mali_kbase_devfreq.c').read_text()
    names=('static int kbase_devfreq_init_freq_table(','static void kbase_devfreq_term_freq_table(',
      'static void kbase_devfreq_term_core_mask_table(','static void kbase_devfreq_exit(',
      'static int kbase_devfreq_remove(','static void kbase_devfreq_suspend_resume_worker(',
      'void kbase_devfreq_enqueue_work(','static int kbase_devfreq_work_init(',
      'static void kbase_devfreq_work_term(','static int kbase_devfreq_init_locked(',
      'static int kbase_devfreq_term_locked(','void kbase_devfreq_lifecycle_init(',
      'int kbase_devfreq_init(','void kbase_devfreq_term(','int kbase_devfreq_drain(',
      'bool kbase_devfreq_is_drained(')
    return '\n'.join(function(text,n) for n in names)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source-root',type=Path,required=True)
    p.add_argument('--control-only',action='store_true');a=p.parse_args();s=a.source_root.resolve()
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    if subprocess.check_output(['git','-C',str(s),'rev-parse','HEAD'],text=True).strip()!=compiler.REVISION or subprocess.check_output(['git','-C',str(s),'status','--porcelain','--untracked-files=no'],text=True):
        raise ValueError('Requires clean pinned source')
    here=Path(__file__).parent;owner=PROJECT/'chromium/kernel-compat'
    actors=[Path(__file__),here/'g17_devfreq_lifecycle_test.c',here/'g17_devfreq_coordinator_test.c',here/'g17_devfreq_client_test.c',here/'fixtures/gpu_devfreq_boundary.h',
      here/'test_g17_opp_power.py',here/'test_g17_devfreq_client.py',PROJECT/'chromium/scripts/compile_g17_candidate.py',
      owner/'pen_gpu_devfreq.c',owner/'pen_gpu_devfreq.h',s/compiler.BIFROST/'backend/gpu/mali_kbase_devfreq.c',
      *[PROJECT/'chromium/driver-patches'/n for n in compiler.TARGET_PATCHES['g17-devfreq-refs']]]
    if not a.control_only:actors.append(PROJECT/'chromium/driver-patches'/PATCH)
    inputs={str(x):hashlib.sha256(x.read_bytes()).hexdigest() for x in actors};results={}
    with tempfile.TemporaryDirectory(prefix='pen-devfreq-lifecycle-') as tmp:
        root=Path(tmp);module=compiler.stage_module_inputs(s,root/'staged','g17-devfreq-refs')
        for patch in compiler.TARGET_PATCHES['g17-devfreq-refs']:
            subprocess.run(['git','apply','--whitespace=error-all',str(PROJECT/'chromium/driver-patches'/patch)],cwd=root/'staged',check=True,timeout=15)
        for n in ('tests','kernel-compat','linux'):(root/n).mkdir()
        for n in ('g17_devfreq_client_test.c','g17_devfreq_lifecycle_test.c'):shutil.copy2(here/n,root/'tests'/n)
        for n in ('pen_gpu_devfreq.c','pen_gpu_devfreq.h'):shutil.copy2(owner/n,root/'kernel-compat'/n)
        for n in ('module.h','slab.h','mutex.h','spinlock.h','refcount.h','rcupdate.h','workqueue.h','devfreq.h','device.h','err.h'):
            (root/'linux'/n).write_text('#include "gpu_devfreq_boundary.h"\n')
        (root/'linux/errno.h').write_text('#include_next <linux/errno.h>\n')
        variants=('control',) if a.control_only else ('control','candidate','skip-pre-error','skip-late-error',
          'ignore-closed','premature-marker','ignore-detach-error','ignore-late-proof',
          'unlocked-init','unlocked-term','unlocked-drain')
        for variant in variants:
            if variant=='candidate':subprocess.run(['git','apply','--whitespace=error-all',str(PROJECT/'chromium/driver-patches'/PATCH)],cwd=root/'staged',check=True,timeout=15)
            body=parent_methods(module,True) if variant=='control' else methods(module)
            selected=None;reason=None
            if variant in ('skip-pre-error','skip-late-error'):
                original=function(body,'int kbase_devfreq_init(')
                token='error = pen_mali_pm_job_error(kbdev);';assert original.count(token)==2
                at=original.index(token) if variant=='skip-pre-error' else original.rindex(token)
                altered=original[:at]+original[at:].replace(token,'error = 0;',1)
                body=body.replace(original,altered,1)
                selected=('pre-failed',) if variant=='skip-pre-error' else ('late-init',)
                reason='!adds' if variant=='skip-pre-error' else 'kbase_devfreq_init(d)==expected'
            elif variant=='ignore-closed':
                token='if (kbdev->pen_devfreq_lifecycle.closed)';assert body.count(token)==1
                body=body.replace(token,'if (false && kbdev->pen_devfreq_lifecycle.closed)',1)
                selected=('early-fatal',);reason='kbase_devfreq_init(d)==-ESHUTDOWN'
            elif variant=='premature-marker':
                original=function(body,'int kbase_devfreq_drain(')
                token='\tkbdev->pen_devfreq_lifecycle.closed = true;';assert original.count(token)==1
                altered=original.replace(token,token+'\n\tsmp_store_release(&kbdev->pen_devfreq_lifecycle.drained, true);',1)
                body=body.replace(original,altered,1);selected=('remove-error',);reason='!kbase_devfreq_is_drained(d)'
            elif variant=='ignore-detach-error':
                token='error = kbdev->pen_devfreq_lifecycle.detach_error;';assert body.count(token)==1
                body=body.replace(token,'error = 0;',1);selected=('remove-error',);reason='drained=='
            elif variant=='ignore-late-proof':
                token='if (!error && !pen_mali_pm_is_drained(kbdev))';assert body.count(token)==1
                body=body.replace(token,'if (false && !error && !pen_mali_pm_is_drained(kbdev))',1)
                selected=('late-proof',);reason='drained=='
            elif variant.startswith('unlocked-'):
                which=variant.removeprefix('unlocked-')
                prefix={'init':'int kbase_devfreq_init(','term':'void kbase_devfreq_term(','drain':'int kbase_devfreq_drain('}[which]
                original=function(body,prefix)
                first='\tmutex_lock(&kbdev->pen_devfreq_lifecycle.lock);'
                last='\tmutex_unlock(&kbdev->pen_devfreq_lifecycle.lock);'
                assert original.count(first)==original.count(last)==1
                body=body.replace(original,original.replace(first,'',1).replace(last,'',1),1)
                selected=({'init':'init-vs-drain','term':'term-vs-drain','drain':'drain-vs-term'}[which],);reason='probe==EBUSY'
            (root/'devfreq_client_methods.inc').write_text(body);binary=root/variant
            subprocess.run(['cc','-std=gnu11','-O0','-g','-Wall','-Wextra','-Werror',
              '-Wno-unused-function','-Wno-unused-variable','-Wno-unused-parameter',
              '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie','-pthread',
              '-DPEN_GPU_STOCK_OWNED_THERMAL=1','-DPEN_GPU_STOCK_DEVFREQ_OWNER=1','-DPEN_GPU_STOCK_DEVFREQ_REFS=1',
              '-DCONFIG_DEVFREQ_THERMAL=1',
              *(['-DLIFECYCLE_HOST_CONTROL=1'] if variant=='control' else ['-DPEN_GPU_STOCK_DEVFREQ_LIFECYCLE=1']),
              '-I'+str(root),'-I'+str(here/'fixtures'),str(root/'tests/g17_devfreq_lifecycle_test.c'),'-o',str(binary)],check=True,timeout=30)
            cases=('pre-failed','late-init') if variant=='control' else (selected or CASES)
            for case in cases:
                done=subprocess.run([str(binary),case],capture_output=True,text=True,timeout=10,
                  env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
                if variant=='control':
                    if done.returncode!=-6 or 'kbase_devfreq_init(d)==-EIO' not in done.stderr:raise RuntimeError('Old publication control did not fail: '+case+': '+done.stderr)
                elif reason:
                    if done.returncode!=-6 or reason not in done.stderr:raise RuntimeError('Lifecycle mutation not refused: '+variant+': '+done.stderr)
                elif done.returncode or done.stderr:raise RuntimeError(case+': '+done.stderr)
            results[variant]=dict(cases=list(cases),actual_methods_sha256=hashlib.sha256(body.encode()).hexdigest())
        if not a.control_only:results['reset_coordinator']=coordinator_tests(root,module,here)
    assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==v for p,v in inputs.items())
    print(json.dumps(dict(results=results,inputs_sha256=inputs,actual_init_term_drain_with_real_owner=True,
      pthread_lifecycle_lock_contention_exercised=True,kernel_pm_work_core_services_mocked=True,
      global_reset_reference_return_pending=True,hardware_accepted=False),indent=2))


if __name__=='__main__':main()
