# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Execute real sampling-adaptor methods and fatal reset orchestration."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import tempfile
from test_g17_reset_lifetime import PROJECT, compiler
from test_g17_opp_power import function

PATCH='0032-g17-stop-sampling-adaptors-after-fatal-counter-drain.patch'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root',type=Path,required=True)
    parser.add_argument('--control-only',action='store_true')
    args=parser.parse_args();source=args.source_root.resolve()
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    if (subprocess.check_output(['git','-C',str(source),'rev-parse','HEAD'],text=True).strip()!=compiler.REVISION or
            subprocess.check_output(['git','-C',str(source),'status','--porcelain','--untracked-files=no'],text=True)):
        raise ValueError('Requires clean pinned non-Android source')
    paths=[Path(__file__),Path(__file__).with_name('g17_instrumentation_test.c'),
        PROJECT/'chromium/scripts/compile_g17_candidate.py',
        *[PROJECT/'chromium/driver-patches'/p for p in compiler.TARGET_PATCHES['g17-client-error']]]
    paths += [source/compiler.BIFROST/name for name in ('mali_kbase_vinstr.c','mali_kbase_vinstr.h',
        'mali_kbase_kinstr_prfcnt.c','mali_kbase_kinstr_prfcnt.h',
        'backend/gpu/mali_kbase_jm_hw.c','hwcnt/backend/mali_kbase_hwcnt_backend_jm_watchdog.c')]
    if not args.control_only:
        paths += [PROJECT/'chromium/driver-patches'/PATCH,
            *[PROJECT/'chromium/driver-overlays'/('pen_mali_instrumentation.'+s) for s in ('c','h')]]
    inputs={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths};results={}
    with tempfile.TemporaryDirectory(prefix='pen-instrumentation-') as tmp:
        root=Path(tmp);module=compiler.stage_module_inputs(source,root/'staged','g17-client-error')
        for p in compiler.TARGET_PATCHES['g17-client-error']:
            subprocess.run(['git','apply','--whitespace=error-all',str(PROJECT/'chromium/driver-patches'/p)],
                cwd=root/'staged',check=True,timeout=15)
        for name in ('mali_kbase.h','mali_kbase_vinstr.h','mali_kbase_kinstr_prfcnt.h'):
            (root/name).write_text('/* Explicit kernel boundaries in test. */\n')
        variants=('control',) if args.control_only else ('control','candidate','vinstr-resume','kinstr-resume',
            'vinstr-interval','vinstr-order','kinstr-order','steal-suspend','kinstr-rearm','skip-physical','skip-kinstr','watchdog-order')
        for variant in variants:
            if variant=='candidate':
                subprocess.run(['git','apply','--whitespace=error-all',str(PROJECT/'chromium/driver-patches'/PATCH)],
                    cwd=root/'staged',check=True,timeout=15)
                for base in ('vinstr','kinstr_prfcnt'):
                    if (module/('mali_kbase_'+base+'.h')).read_text().count('int kbase_'+base+'_fail(')!=1:
                        raise RuntimeError('Missing actual adaptor API declaration: '+base)
            v=(module/'mali_kbase_vinstr.c').read_text();k=(module/'mali_kbase_kinstr_prfcnt.c').read_text()
            methods='\n'.join(function(v,n) for n in ('static void kbasep_vinstr_reschedule_worker(',
                'void kbase_vinstr_suspend(','void kbase_vinstr_resume(',
                'static long kbasep_vinstr_hwcnt_reader_ioctl_set_interval('))
            methods+='\n'+'\n'.join(function(k,n) for n in ('static void kbasep_kinstr_prfcnt_reschedule_worker(',
                'void kbase_kinstr_prfcnt_suspend(','void kbase_kinstr_prfcnt_resume('))
            watchdog=function((module/'hwcnt/backend/mali_kbase_hwcnt_backend_jm_watchdog.c').read_text(),
                'static void kbasep_hwcnt_backend_jm_watchdog_dump_disable(')
            owner='';reason=None;selected=None
            if variant!='control':
                methods+='\n'+function(v,'int kbase_vinstr_fail(')+'\n'+function(k,'int kbase_kinstr_prfcnt_fail(')
                owner=(PROJECT/'chromium/driver-overlays/pen_mali_instrumentation.c').read_text()
            if variant in ('vinstr-resume','kinstr-resume'):
                obj='vctx' if variant=='vinstr-resume' else 'kinstr_ctx'
                old=f'if ({obj}->suspend_count == 0 && !{obj}->pen_failed)';assert methods.count(old)==1
                methods=methods.replace(old,f'if ({obj}->suspend_count == 0)',1)
                selected=(('vinstr' if obj=='vctx' else 'kinstr','failed'),);reason='w->queued==queued'
            elif variant=='vinstr-interval':
                old=' && !cli->vctx->pen_failed';assert methods.count(old)==1
                methods=methods.replace(old,'',1);selected=(('vinstr','failed'),);reason='w->queued==queued&&!w->pending'
            elif variant in ('vinstr-order','kinstr-order'):
                obj='vctx' if variant=='vinstr-order' else 'kinstr_ctx'
                at=methods.index('int kbase_'+('vinstr' if obj=='vctx' else 'kinstr_prfcnt')+'_fail(')
                before,tail=methods[:at],methods[at:]
                old=f'\thrtimer_cancel(&{obj}->dump_timer);\n\tcancel_work_sync(&{obj}->dump_work);';assert tail.count(old)==1
                methods=before+tail.replace(old,f'\tcancel_work_sync(&{obj}->dump_work);\n\thrtimer_cancel(&{obj}->dump_timer);',1)
                selected=(('vinstr' if obj=='vctx' else 'kinstr','timer-race'),);reason='!t->pending&&!w->pending&&timer_serial<work_serial'
            elif variant=='steal-suspend':
                old='\tvctx->pen_failed = true;';assert methods.count(old)==1
                methods=methods.replace(old,old+'\n\tvctx->suspend_count = 0;',1)
                selected=(('vinstr','failed'),);reason='*count==owned'
            elif variant=='kinstr-rearm':
                old='(kinstr_ctx->suspend_count == 0) && !kinstr_ctx->pen_failed';assert methods.count(old)==1
                methods=methods.replace(old,'(kinstr_ctx->suspend_count == 0)',1)
                selected=(('kinstr','failed'),);reason='!t->pending'
            elif variant=='skip-physical':
                old='if (!stopped || !kbdev->vinstr_ctx || !kbdev->kinstr_prfcnt_ctx)';assert owner.count(old)==1
                owner=owner.replace(old,'(void)stopped;\n\tif (false)',1);selected=(('vinstr','unproven'),);reason='==-EINVAL'
            elif variant=='skip-kinstr':
                old='error = kbase_kinstr_prfcnt_fail(kbdev->kinstr_prfcnt_ctx);';assert owner.count(old)==1
                owner=owner.replace(old,'error = 0;',1);selected=(('vinstr','quiesce'),);reason='!d->kinstr_prfcnt_ctx->dump_timer.pending'
            elif variant=='watchdog-order':
                a='wd_backend->info->dump_watchdog_iface->disable(\n\t\twd_backend->info->dump_watchdog_iface->timer);'
                b='wd_backend->info->jm_backend_iface->dump_disable(wd_backend->jm_backend);'
                assert watchdog.count(a)==1 and watchdog.count(b)==1
                watchdog=watchdog.replace(a,'PEN_SWAP',1).replace(b,a,1).replace('PEN_SWAP',b,1)
                selected=(('vinstr','watchdog'),);reason='watchdog_timer_joined==1'
            methods+='\n'+watchdog
            if variant!='control':(root/'instrumentation_owner.inc').write_text(owner)
            reset=function((module/'backend/gpu/mali_kbase_jm_hw.c').read_text(),'static void kbasep_reset_quiesce(')
            (root/'instrumentation_methods.inc').write_text(methods)
            (root/'instrumentation_quiesce.inc').write_text(reset)
            binary=root/variant
            subprocess.run(['cc','-std=gnu11','-O0','-g','-Wall','-Wextra','-Werror','-Wno-unused-function',
                '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie','-pthread',
                '-DPEN_GPU_STOCK_COUNTER_DRAIN=1','-DPEN_GPU_STOCK_COUNTER_TERMINAL=1',
                '-DPEN_GPU_STOCK_CONTEXT_CLOSE=1','-DPEN_GPU_STOCK_CONTEXT_DRAIN=1',
                *(['-DOLD_INSTRUMENTATION_CONTROL=1'] if variant=='control' else ['-DPEN_GPU_STOCK_INSTRUMENTATION_STOP=1']),
                '-I'+str(root),'-I'+str(PROJECT/'chromium/driver-overlays'),
                str(Path(__file__).with_name('g17_instrumentation_test.c')),'-o',str(binary)],check=True,timeout=30)
            cases=('quiesce',) if variant=='control' else (
                'quiesce','physical-error','counter-error','healthy','invalid','unproven',
                'failed','maximum','timer-race','worker-race','watchdog','concurrent-resume')
            pairs=selected or tuple((backend,case) for backend in ('vinstr','kinstr') for case in cases)
            for backend,case in pairs:
                done=subprocess.run([str(binary),backend,case],capture_output=True,text=True,timeout=10,
                    env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
                if variant=='control':
                    if done.returncode!=-6 or 'pen_instrumentation_stopped' not in done.stderr:
                        raise RuntimeError('Old reset did not reproduce live producers: '+done.stderr)
                elif reason:
                    if done.returncode!=-6 or reason not in done.stderr:
                        raise RuntimeError(variant+' did not fail as intended: '+done.stderr)
                elif done.returncode or done.stderr:raise RuntimeError(backend+'/'+case+': '+done.stderr)
            results[variant]=dict(cases=sorted({case for _,case in pairs}),backends=sorted({backend for backend,_ in pairs}),
                actual_methods_sha256=hashlib.sha256(methods.encode()).hexdigest(),
                actual_reset_sha256=hashlib.sha256(reset.encode()).hexdigest(),
                actual_owner_sha256=hashlib.sha256(owner.encode()).hexdigest(),executed_pairs=list(pairs))
    if any(hashlib.sha256(Path(p).read_bytes()).hexdigest()!=h for p,h in inputs.items()):
        raise RuntimeError('Instrumentation test inputs changed')
    print(json.dumps(dict(results=results,inputs_sha256=inputs,actual_sampling_and_reset_methods=True,
        kernel_timer_work_rpm_irq_and_counter_boundaries_mocked=True,
        hardware_accepted=False,global_reset_leases_returned=False),indent=2))


if __name__=='__main__':main()
