# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Execute actual PM waits/state workers and the fatal PM join coordinator."""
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

PATCH='0033-g17-propagate-fatal-pm-errors-and-join-workers.patch'
CASES=('wait-failed','wait-l2-failed','wait-late','wait-l2-late','wait-healthy','wait-l2-healthy',
    'wait-timeout','wait-l2-timeout','wait-signal','wait-l2-signal','policy','off-work','off-rearm',
    'clock-work','shader','reset-init','wake','unproven','counter-pending','counter-owned','powered',
    'drain','protected-owned','protected-running','poweroff-running','clock-enabled',
    'pm-running','off-healthy','clock-healthy','shader-healthy','healthy-halt','late-powered')


def methods(module):
    driver=(module/'backend/gpu/mali_kbase_pm_driver.c').read_text()
    backend=(module/'backend/gpu/mali_kbase_pm_backend.c').read_text()
    core=(module/'mali_kbase_core_linux.c').read_text()
    reset=(module/'backend/gpu/mali_kbase_jm_hw.c').read_text()
    return '\n'.join([function(driver,n) for n in ('void kbase_pm_update_state(',
        'int kbase_pm_wait_for_l2_powered(','int kbase_pm_wait_for_desired_state(')]+
        [function(backend,n) for n in ('static void pm_handle_power_off(',
            'static void kbase_pm_gpu_poweroff_wait_wq(struct work_struct *data)\n{',
            'static void kbase_pm_gpu_clock_control_worker(struct work_struct *data)\n{',
            'static void kbase_pm_hwcnt_disable_worker(struct work_struct *data)\n{')]+
        [function(driver,'static enum hrtimer_restart\nshader_tick_timer_callback('),
         function(backend,'void kbase_hwaccess_pm_halt('),function(backend,'void kbase_hwaccess_pm_term('),
         function(core,'static void kbasep_protected_mode_hwcnt_disable_worker('),
         function(reset,'int kbase_reset_gpu_init(')])


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source-root',type=Path,required=True)
    p.add_argument('--control-only',action='store_true');args=p.parse_args();source=args.source_root.resolve()
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    if (subprocess.check_output(['git','-C',str(source),'rev-parse','HEAD'],text=True).strip()!=compiler.REVISION or
            subprocess.check_output(['git','-C',str(source),'status','--porcelain','--untracked-files=no'],text=True)):
        raise ValueError('Requires clean pinned source')
    actors=[Path(__file__),*[Path(__file__).with_name(n) for n in ('g17_pm_drain_test.c',
        'g17_pm_hw_reset_test.c','g17_reset_pm_tail_test.c','g17_reset_lifetime_test.c','test_g17_reset_lifetime.py')],
        PROJECT/'chromium/scripts/compile_g17_candidate.py',
        *[PROJECT/'chromium/driver-patches'/name for name in compiler.TARGET_PATCHES['g17-instrumentation']]]
    actors += [source/compiler.BIFROST/name for name in ('backend/gpu/mali_kbase_pm_driver.c',
        'backend/gpu/mali_kbase_pm_backend.c','backend/gpu/mali_kbase_jm_hw.c','mali_kbase_core_linux.c',
        'device/backend/mali_kbase_device_jm.c')]
    if not args.control_only:actors += [PROJECT/'chromium/driver-patches'/PATCH,
        *[PROJECT/'chromium/driver-overlays'/('pen_mali_pm_drain.'+suffix) for suffix in ('c','h')]]
    inputs={str(path):hashlib.sha256(path.read_bytes()).hexdigest() for path in actors};results={}
    with tempfile.TemporaryDirectory(prefix='pen-pm-drain-') as tmp:
        root=Path(tmp);module=compiler.stage_module_inputs(source,root/'staged','g17-instrumentation')
        for name in compiler.TARGET_PATCHES['g17-instrumentation']:
            subprocess.run(['git','apply','--whitespace=error-all',str(PROJECT/'chromium/driver-patches'/name)],
                cwd=root/'staged',check=True,timeout=15)
        (root/'mali_kbase.h').write_text('/* Kernel services are explicit boundaries. */\n')
        (root/'hwcnt').mkdir()
        (root/'hwcnt/mali_kbase_hwcnt_context.h').write_text('/* Real hwcnt failed-latch tests are separate. */\n')
        variants=('control',) if args.control_only else ('control','candidate','drop-wait-predicate','ignore-late-error',
            'skip-work-join','steal-pm-disable','skip-protected-put','premature-publish','unconditional-clock',
            'fake-reset-completion','skip-off-gate','halt-without-proof','skip-entry-proof','skip-final-proof',
            'skip-soft-timer-join','skip-hard-timer-join','ignore-tail-error','early-disjoint')
        for variant in variants:
            if variant=='candidate':subprocess.run(['git','apply','--whitespace=error-all',str(PROJECT/'chromium/driver-patches'/PATCH)],
                cwd=root/'staged',check=True,timeout=15)
            bodies=methods(module);owner='' if variant=='control' else (PROJECT/'chromium/driver-overlays/pen_mali_pm_drain.c').read_text()
            selected=None if variant in ('control','candidate') else dict(main=(),hw=(),tail=())
            reason=None
            if variant=='drop-wait-predicate':
                body=function(bodies,'int kbase_pm_wait_for_desired_state(')
                assert body.count(' || pen_mali_pm_job_error(kbdev)')==2
                bodies=bodies.replace(body,body.replace(' || pen_mali_pm_job_error(kbdev)',''),1)
                selected['main']=('wait-late',);reason='failure_wait_still_blocked'
            elif variant=='ignore-late-error':
                body=function(bodies,'int kbase_pm_wait_for_desired_state(')
                token='\terr = pen_mali_pm_job_error(kbdev);\n\tif (err)\n\t\treturn err;'
                assert body.count(token)==2;at=body.rindex(token)
                altered=body[:at]+body[at:].replace(token,'\terr = 0;',1)
                bodies=bodies.replace(body,altered,1);selected['main']=('wait-late',);reason='result==-EIO'
            elif variant=='skip-work-join':
                token='\tcancel_work_sync(&kbdev->pm.backend.gpu_poweroff_wait_work);';assert owner.count(token)==1
                owner=owner.replace(token,'',1);selected['main']=('drain',);reason='joins=='
            elif variant=='steal-pm-disable':
                token='\t\tkbdev->hwaccess.backend.pen_pm_workers_drained = true;';assert owner.count(token)==1
                owner=owner.replace(token,'\t\tkbase_hwcnt_context_enable(kbdev->hwcnt_gpu_ctx);\n'+token,1)
                selected['main']=('drain',);reason='hwcnt_refs==3'
            elif variant=='skip-protected-put':
                token='\t\t\tkbase_hwcnt_context_enable(kbdev->hwcnt_gpu_ctx);';assert owner.count(token)==1
                owner=owner.replace(token,'',1);selected['main']=('protected-owned',);reason='hwcnt_refs==3'
            elif variant=='premature-publish':
                token='\t/* Error gates prevent new policy work;';assert owner.count(token)==1
                owner=owner.replace(token,'\tkbdev->hwaccess.backend.pen_pm_workers_drained = true;\n'+token,1)
                selected['main']=('drain',);reason='!device.hwaccess.backend.pen_pm_workers_drained'
            elif variant=='unconditional-clock':
                token='\tif (kbdev->pm.backend.gpu_clock_slow_down_wa)\n';assert owner.count(token)==1
                owner=owner.replace(token,'',1);selected['main']=('drain',);reason='w->initialized'
            elif variant=='fake-reset-completion':
                token='\twake_up_all(&kbdev->pm.backend.reset_done_wait);';assert owner.count(token)==1
                owner=owner.replace(token,'\tkbdev->pm.backend.reset_done = true;\n'+token,1)
                selected['main']=('wake',);reason='!d->pm.backend.reset_done'
            elif variant=='skip-off-gate':
                body=function(bodies,'static void pm_handle_power_off(')
                token='\tif (pen_mali_pm_job_error(kbdev))\n\t\treturn;';assert body.count(token)==1
                bodies=bodies.replace(body,body.replace(token,'',1),1)
                selected['main']=('off-work',);reason='clock_off_calls==0'
            elif variant=='halt-without-proof':
                token='pen_mali_pm_drain_ready_locked(kbdev) && ';assert owner.count(token)==1
                owner=owner.replace(token,'',1);selected['main']=('healthy-halt',);reason='clock_off_calls==1'
            elif variant=='skip-entry-proof':
                token='\tif (!allowed)';assert owner.count(token)==1
                owner=owner.replace(token,'\t(void)allowed;\n\tif (false)',1)
                selected['main']=('unproven',);reason='pen_mali_pm_drain(d)==-EINVAL'
            elif variant=='skip-final-proof':
                token='if (!pen_mali_pm_drain_ready_locked(kbdev))';assert owner.count(token)==1
                owner=owner.replace(token,'if (false)',1);selected['main']=('late-powered',);reason='result==-EIO'
            elif variant in ('skip-soft-timer-join','skip-hard-timer-join'):
                selected['hw']=('soft-error' if variant=='skip-soft-timer-join' else 'hard-error',);reason='!t->running'
            elif variant in ('ignore-tail-error','early-disjoint'):
                selected['tail']=('late-error',);reason='reset_gpu.value==KBASE_RESET_GPU_FAILED' if variant=='ignore-tail-error' else 'disjoint'
            (root/'pm_drain_methods.inc').write_text(bodies)
            if variant!='control':(root/'pm_drain_owner.inc').write_text(owner)
            binary=root/variant
            subprocess.run(['cc','-std=gnu11','-O0','-g','-Wall','-Wextra','-Werror','-Wno-unused-function',
                '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie',
                '-DPEN_GPU_STOCK_COUNTER_DRAIN=1',
                *(['-DOLD_PM_DRAIN_CONTROL=1'] if variant=='control' else ['-DPEN_GPU_STOCK_PM_DRAIN=1']),
                '-I'+str(root),'-I'+str(PROJECT/'chromium/driver-overlays'),
                str(Path(__file__).with_name('g17_pm_drain_test.c')),'-o',str(binary)],check=True,timeout=30)
            cases=('wait-failed','wait-l2-failed','policy','off-work','off-rearm','clock-work','shader','reset-init') if variant=='control' else CASES
            if selected is not None:cases=selected['main']
            reasons={'wait-failed':'result==-EIO','wait-l2-failed':'result==-EIO','policy':'!policy_calls',
                'off-work':'clock_off_calls==','off-rearm':'clock_off_calls==','clock-work':'slow_calls==',
                'shader':'HRTIMER_NORESTART&&!forwarded','reset-init':'reset_wait.initialized==1'}
            for case in cases:
                done=subprocess.run([str(binary),case],text=True,capture_output=True,timeout=10,
                    env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
                if variant=='control':
                    if done.returncode!=-6 or reasons[case] not in done.stderr:
                        raise RuntimeError('Old PM path did not reproduce '+case+': '+done.stderr)
                elif reason:
                    if done.returncode!=-6 or reason not in done.stderr:raise RuntimeError(variant+' was not rejected: '+done.stderr)
                elif done.returncode or done.stderr:raise RuntimeError(case+': '+done.stderr)
            results[variant]=dict(cases=list(cases),actual_methods_sha256=hashlib.sha256(bodies.encode()).hexdigest(),
                actual_owner_sha256=hashlib.sha256(owner.encode()).hexdigest())
            driver=(module/'backend/gpu/mali_kbase_pm_driver.c').read_text()
            hw='\n'.join(function(driver,n) for n in ('static void kbase_pm_wait_for_reset(',
                'static int kbase_pm_do_reset('))
            if variant in ('skip-soft-timer-join','skip-hard-timer-join'):
                at=hw.index('kbase_pm_wait_for_reset(kbdev);')
                if variant=='skip-hard-timer-join':at=hw.index('kbase_pm_wait_for_reset(kbdev);',at+1)
                before,after=hw[:at],hw[at:];token='hrtimer_cancel(&rtdata.timer);'
                assert token in after;hw=before+after.replace(token,'',1)
            (root/'pm_hw_reset_methods.inc').write_text(hw);hw_binary=root/(variant+'-hw')
            subprocess.run(['cc','-std=gnu11','-O0','-g','-Wall','-Wextra','-Werror','-Wno-unused-function',
                '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie',
                '-I'+str(root),str(Path(__file__).with_name('g17_pm_hw_reset_test.c')),'-o',str(hw_binary)],check=True,timeout=30)
            hw_cases=('soft-error','callback-error') if variant=='control' else ('soft-success','soft-error',
                'hard-success','hard-error','timeout','callback-success','callback-error','initial-error')
            if selected is not None:hw_cases=selected['hw']
            for case in hw_cases:
                done=subprocess.run([str(hw_binary),case],text=True,capture_output=True,timeout=10,
                    env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
                if variant=='control':
                    if done.returncode!=-6 or ('unhandled_failure_wait' if case=='soft-error' else 'result==-EIO') not in done.stderr:
                        raise RuntimeError('Old HW wait did not reproduce '+case+': '+done.stderr)
                elif reason:
                    if done.returncode!=-6 or reason not in done.stderr:raise RuntimeError(variant+' HW was not rejected: '+done.stderr)
                elif done.returncode or done.stderr:raise RuntimeError('HW '+case+': '+done.stderr)
            worker=function((module/'backend/gpu/mali_kbase_jm_hw.c').read_text(),'static void kbasep_reset_quiesce(')+'\n'+reset_methods(module,include_failure=True)
            if variant in ('ignore-tail-error','early-disjoint'):
                token='\terror = kbase_pm_wait_for_desired_state(kbdev);';assert worker.count(token)==1
                if variant=='ignore-tail-error':replacement='\tkbase_pm_wait_for_desired_state(kbdev);\n\terror = 0;'
                else:replacement='\tkbase_disjoint_state_down(kbdev);\n'+token
                worker=worker.replace(token,replacement,1)
            (root/'g17_reset_methods.inc').write_text(worker);tail_binary=root/(variant+'-tail')
            subprocess.run(['cc','-std=gnu11','-O0','-g','-Wall','-Wextra','-Werror','-Wno-unused-function',
                '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie',
                *['-DPEN_GPU_STOCK_'+name+'=1' for name in ('COUNTER_DRAIN','COUNTER_TERMINAL',
                    'CONTEXT_CLOSE','CONTEXT_DRAIN','PRIVILEGED_RETIRE','INSTRUMENTATION_STOP')],
                *([] if variant=='control' else ['-DPEN_GPU_STOCK_PM_DRAIN=1']),
                '-I'+str(root),str(Path(__file__).with_name('g17_reset_pm_tail_test.c')),'-o',str(tail_binary)],check=True,timeout=30)
            tail_cases=('late-error',) if variant=='control' else ('healthy','late-error','hardware-error','counter-error','context-error')
            if selected is not None:tail_cases=selected['tail']
            for case in tail_cases:
                done=subprocess.run([str(tail_binary),case],text=True,capture_output=True,timeout=10,
                    env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
                if variant=='control':
                    if done.returncode!=-6 or 'reset_gpu.value==KBASE_RESET_GPU_FAILED' not in done.stderr:
                        raise RuntimeError('Old tail did not reproduce false success: '+done.stderr)
                elif reason:
                    if done.returncode!=-6 or reason not in done.stderr:raise RuntimeError(variant+' tail was not rejected: '+done.stderr)
                elif done.returncode or done.stderr:raise RuntimeError('Tail '+case+': '+done.stderr)
            results[variant].update(hw_cases=list(hw_cases),tail_cases=list(tail_cases),
                actual_hw_methods_sha256=hashlib.sha256(hw.encode()).hexdigest(),
                actual_tail_methods_sha256=hashlib.sha256(worker.encode()).hexdigest())
    if any(hashlib.sha256(Path(path).read_bytes()).hexdigest()!=h for path,h in inputs.items()):raise RuntimeError('PM actors changed')
    print(json.dumps(dict(results=results,inputs_sha256=inputs,actual_pm_methods=True,
        kernel_wait_timer_work_and_hwcnt_boundaries_mocked=True,hardware_accepted=False,
        global_reset_leases_returned=False),indent=2))


if __name__=='__main__':main()
