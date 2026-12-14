# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Actual JM privileged retain/request/release methods, explicit kernel boundaries."""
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

PATCH='0031-g17-own-privileged-context-retirement.patch'
CASES=('normal','already-scheduled','increment-fails','failed-wait','late-error','unproven',
       'late-activation','release-race','wait-physical','healthy-release','duplicate-request','wake-scope',
       'gate-counter-pending','gate-counter-owned','gate-powered','gate-rings')
CASES+=('backend-normal','backend-oom','backend-buffer-oom','backend-late-error')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root',type=Path,required=True)
    parser.add_argument('--control-only',action='store_true')
    args=parser.parse_args();source=args.source_root.resolve();resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    if (subprocess.check_output(['git','-C',str(source),'rev-parse','HEAD'],text=True).strip()!=compiler.REVISION or
            subprocess.check_output(['git','-C',str(source),'status','--porcelain','--untracked-files=no'],text=True)):
        raise ValueError('Requires clean pinned source')
    paths=[Path(__file__),Path(__file__).with_name('g17_privileged_test.c'),
        Path(__file__).with_name('g17_privileged_pm_test.c'),Path(__file__).with_name('g17_close_pm_test.c'),
        PROJECT/'chromium/scripts/compile_g17_candidate.py',
        *[PROJECT/'chromium/driver-patches'/name for name in compiler.TARGET_PATCHES['g17-context-drain']]]
    if not args.control_only:
        paths += [PROJECT/'chromium/driver-patches'/PATCH,
            PROJECT/'chromium/driver-overlays/pen_mali_privileged.c',PROJECT/'chromium/driver-overlays/pen_mali_privileged.h']
    inputs={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths};results={}
    with tempfile.TemporaryDirectory(prefix='pen-privileged-') as tmp:
        root=Path(tmp);module=compiler.stage_module_inputs(source,root/'staged','g17-context-drain')
        for name in compiler.TARGET_PATCHES['g17-context-drain']:
            subprocess.run(['git','apply','--whitespace=error-all',str(PROJECT/'chromium/driver-patches'/name)],cwd=root/'staged',check=True,timeout=15)
        (root/'mali_kbase.h').write_text('/* Explicit host types in fixture. */\n')
        variants=('control',) if args.control_only else ('control','candidate','unowned-put','missing-retire-gate',
            'missing-final-error','missing-retain-owner','late-activation-allowed','missing-pm-lease','unpublished-wake','ignored-client-error')
        for variant in variants:
            if variant=='candidate':subprocess.run(['git','apply','--whitespace=error-all',str(PROJECT/'chromium/driver-patches'/PATCH)],cwd=root/'staged',check=True,timeout=15)
            js=(module/'mali_kbase_js.c').read_text();backend=(module/'backend/gpu/mali_kbase_jm_as.c').read_text()
            methods='\n'.join(function(js,n) for n in (
                ('void ' if variant=='control' else 'int ')+'kbasep_js_schedule_privileged_ctx(',
                'void kbasep_js_release_privileged_ctx('))
            raw=function(backend,'bool kbase_backend_use_ctx(')
            client_text=(module/'hwcnt/backend/mali_kbase_hwcnt_backend_jm.c').read_text()
            client_methods='\n'.join(function(client_text,n) for n in
                ('static void kbasep_hwcnt_backend_jm_destroy(','static int kbasep_hwcnt_backend_jm_create('))
            owner='' if variant=='control' else (PROJECT/'chromium/driver-overlays/pen_mali_privileged.c').read_text()
            cases=CASES;reason=None
            if variant=='unowned-put':
                old='\tif (owned)\n\t\tkbasep_js_runpool_release_ctx(kbdev, kctx);'
                assert methods.count(old)==1;methods=methods.replace(old,'\tkbasep_js_runpool_release_ctx(kbdev, kctx);',1)
                cases,reason=('release-race',),'r>1'
            elif variant=='missing-retire-gate':
                old='\tif (!stopped)\n\t\treturn -EINVAL;'
                assert owner.count(old)==1;owner=owner.replace(old,'\t(void)stopped;',1)
                cases,reason=('gate-counter-pending',),'==-EINVAL && !puts'
            elif variant=='missing-final-error':
                old='\terror = pen_mali_pm_job_error(kbdev);'
                at=methods.index('\t/* Scheduled can be observed')
                assert methods[at:].count(old)==1
                methods=methods[:at]+methods[at:].replace(old,'\terror = 0;',1)
                cases,reason=('late-error',),'result==-EIO'
            elif variant=='missing-retain-owner':
                old='\t\tkctx->pen_privileged_ref_held = true;'
                assert raw.count(old)==1;raw=raw.replace(old,'',1)
                cases,reason=('normal',),'!result && atomic_load(&ctx.refs)==2'
            elif variant=='late-activation-allowed':
                old='\tif (pen_mali_pm_job_error(kbdev) || kctx->pen_privileged_revoked ||\n\t    (kbase_ctx_flag(kctx, KCTX_PRIVILEGED) && kctx->pen_privileged_ref_held))'
                assert raw.count(old)==1;raw=raw.replace(old,'\tif (false)',1)
                cases,reason=('late-activation',),'!atomic_load(&d->error)'
            elif variant=='missing-pm-lease':
                old='\tlogical = kbase_pm_context_active_for_teardown(kbdev);'
                assert methods.count(old)==1;methods=methods.replace(old,'\tlogical = true;',1)
                cases,reason=('normal',),'pm_active>0'
            elif variant=='unpublished-wake':
                old='if (kctx->pen_fatal_ready && !kctx->pen_fatal_closing)'
                assert owner.count(old)==1;owner=owner.replace(old,'if (true)',1)
                cases,reason=('wake-scope',),'q->initialized'
            elif variant=='ignored-client-error':
                old='\terrcode = kbasep_js_schedule_privileged_ctx(kbdev, backend->kctx);\n\tif (errcode)\n\t\tgoto error;'
                assert client_methods.count(old)==1
                client_methods=client_methods.replace(old,'\terrcode = kbasep_js_schedule_privileged_ctx(kbdev, backend->kctx);',1)
                cases,reason=('backend-late-error',),'!pen_mali_pm_job_error(c->kbdev)'
            (root/'privileged_methods.inc').write_text(methods);(root/'privileged_backend.inc').write_text(raw)
            (root/'privileged_client.inc').write_text(client_methods)
            if variant!='control':(root/'privileged_owner.inc').write_text(owner)
            binary=root/variant
            subprocess.run(['cc','-std=gnu11','-O0','-g','-Wall','-Wextra','-Werror','-Wno-unused-function',
                '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie','-pthread',
                *(['-DOLD_PRIVILEGED_CONTROL=1'] if variant=='control' else ['-DPEN_GPU_STOCK_PRIVILEGED_RETIRE=1']),
                '-I'+str(root),'-I'+str(PROJECT/'chromium/driver-overlays'),
                str(Path(__file__).with_name('g17_privileged_test.c')),'-o',str(binary)],check=True,timeout=30)
            cases=('normal','failed-wait','late-error') if variant=='control' else cases
            for case in cases:
                done=subprocess.run([str(binary),case],capture_output=True,text=True,timeout=10,
                    env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
                if variant=='control':
                    reason={'normal':'r>1','failed-wait':'wait_predicate_ignores_failure','late-error':'result==-EIO'}[case]
                    if done.returncode!=-6 or reason not in done.stderr:raise RuntimeError('Old method did not reproduce '+case+': '+done.stderr)
                elif reason:
                    if done.returncode!=-6 or reason not in done.stderr:raise RuntimeError(variant+' did not fail as intended: '+done.stderr)
                elif done.returncode or done.stderr:raise RuntimeError(case+': '+done.stderr)
            results[variant]=dict(cases=list(cases),actual_request_release_sha256=hashlib.sha256(methods.encode()).hexdigest(),
                actual_backend_retain_sha256=hashlib.sha256(raw.encode()).hexdigest(),
                actual_counter_client_sha256=hashlib.sha256(client_methods.encode()).hexdigest(),
                actual_owner_sha256=hashlib.sha256(owner.encode()).hexdigest())
            if variant not in ('control','candidate'):continue
            pm=(module/'mali_kbase_pm.c').read_text();ctx=(module/'context/backend/mali_kbase_context_jm.c').read_text()
            bodies='\n'.join(function(pm,n) for n in ('static bool kbase_pm_teardown_quiesced(struct kbase_device *kbdev)\n{',
                'static int kbase_pm_context_active_acquire(','int kbase_pm_context_active_handle_suspend(',
                'int kbase_pm_context_active_handle_suspend_checked(','void kbase_pm_context_idle(',
                'bool kbase_pm_context_active_for_teardown(','void kbase_pm_context_idle_for_teardown('))
            bodies+='\n'+function(ctx,'void kbase_destroy_context(')
            (root/'g17_close_pm_methods.inc').write_text(bodies)
            pm_binary=root/(variant+'-pm')
            subprocess.run(['cc','-std=gnu11','-O0','-g','-Wall','-Wextra','-Werror','-Wno-unused-function',
                '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie',
                '-DPEN_GPU_STOCK_CONTEXT_CANCEL=1','-DPEN_GPU_STOCK_CONTEXT_CLOSE=1',
                *([] if variant=='control' else ['-DPEN_GPU_STOCK_PRIVILEGED_RETIRE=1']),
                '-I'+str(root),str(Path(__file__).with_name('g17_privileged_pm_test.c')),'-o',str(pm_binary)],check=True,timeout=30)
            pm_cases=('fatal','mixed') if variant=='control' else ('normal','fatal','mixed','nested','unproven','powered')
            for case in pm_cases:
                done=subprocess.run([str(pm_binary),case],capture_output=True,text=True,timeout=10,
                    env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
                if variant=='control':
                    if done.returncode!=-6 or ('!idles' if case=='mixed' else 'proven?0u:1u') not in done.stderr:
                        raise RuntimeError('Old PM idle did not reproduce '+case+': '+done.stderr)
                elif done.returncode or done.stderr:raise RuntimeError('PM '+case+': '+done.stderr)
            results[variant].update(pm_cases=list(pm_cases),actual_pm_idle_sha256=hashlib.sha256(bodies.encode()).hexdigest())
    if any(hashlib.sha256(Path(p).read_bytes()).hexdigest()!=digest for p,digest in inputs.items()):raise RuntimeError('Privileged inputs changed')
    print(json.dumps(dict(results=results,inputs_sha256=inputs,actual_privileged_entry_release_and_retain=True,
        pm_mmu_scheduler_and_wait_boundaries_mocked=True,hardware_accepted=False,global_reset_leases_returned=False),indent=2))


if __name__=='__main__':main()
