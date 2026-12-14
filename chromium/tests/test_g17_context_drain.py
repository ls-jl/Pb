# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Actual JM constructor/close and independent lifetime tracker, kernel boundaries mocked."""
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

PATCH='0030-g17-track-contexts-through-job-and-close-retirement.patch'
HERE=Path(__file__).parent
CASES=('live','late-constructor','init-failure','reject-failed','closing','live-close','last-close-wake',
       'jobs-timeout','scheduled-timeout','work-busy','powered','rings-live')
CASES+=('clock-last-tick','clock-expired','clock-wrap')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root',type=Path,required=True)
    parser.add_argument('--work-dir',type=Path)
    parser.add_argument('--control-only',action='store_true')
    args=parser.parse_args();source=args.source_root.resolve()
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    if (subprocess.check_output(['git','-C',str(source),'rev-parse','HEAD'],text=True).strip()!=compiler.REVISION or
            subprocess.check_output(['git','-C',str(source),'status','--porcelain','--untracked-files=no'],text=True)):
        raise ValueError('Requires clean pinned source')
    actors=[Path(__file__),HERE/'g17_context_drain_test.c',HERE/'fixtures/mali_context_boundary.h',
        PROJECT/'chromium/scripts/compile_g17_candidate.py',
        *[PROJECT/'chromium/driver-overlays'/name for name in
            ('pen_mali_context.c','pen_mali_context.h','pen_mali_context_drain.c','pen_mali_context_drain.h')],
        *[PROJECT/'chromium/driver-patches'/name for name in compiler.TARGET_PATCHES['g17-fence-owner']]]
    if not args.control_only:actors.append(PROJECT/'chromium/driver-patches'/PATCH)
    digests={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in actors};results={}
    with tempfile.TemporaryDirectory(prefix='pen-context-drain-',dir=args.work_dir) as tmp:
        root=Path(tmp);module=compiler.stage_module_inputs(source,root/'staged','g17-fence-owner')
        for name in compiler.TARGET_PATCHES['g17-fence-owner']:
            subprocess.run(['git','apply','--whitespace=error-all',str(PROJECT/'chromium/driver-patches'/name)],cwd=root/'staged',check=True,timeout=15)
        (root/'mali_kbase.h').write_text('#include "mali_context_boundary.h"\n')
        (root/'linux').mkdir();(root/'linux/jiffies.h').write_text('/* Host monotonic clock boundary. */\n')
        variants=('control',) if args.control_only else ('control','candidate','no-final-close-lease','no-publish-gate','no-workqueue-join','no-ring-gate','no-final-signaller-join','double-clock-read')
        for variant in variants:
            if variant=='candidate':
                subprocess.run(['git','apply','--whitespace=error-all',str(PROJECT/'chromium/driver-patches'/PATCH)],cwd=root/'staged',check=True,timeout=15)
            ctx=(module/'context/backend/mali_kbase_context_jm.c').read_text()
            start=ctx.index('static const struct kbase_context_init context_init[]')
            table=ctx[start:ctx.index('\n};',start)+3]
            body='\n'.join([function(ctx,'static void kbase_context_flush_jobs('),
                function(ctx,'static void kbase_context_free('),table,
                *[function(ctx,name) for name in ('static void kbase_context_term_partial(',
                    'struct kbase_context *kbase_create_context(','void kbase_destroy_context(')]])
            lifetime=(PROJECT/'chromium/driver-overlays/pen_mali_context_drain.c').read_text()
            cases,reason=CASES,None
            if variant=='control':cases,reason=('late-constructor',),'pen_context_pending)==1'
            if variant=='no-final-close-lease':
                old='\tif (drain_close)\n\t\tpen_mali_context_close_end(kbdev);'
                at='\tkbase_context_term_partial(kctx, ARRAY_SIZE(context_init));'
                assert body.count(old)==body.count(at)==1
                body=body.replace(old,'',1).replace(at,old+'\n'+at,1)
                cases,reason=('closing',),'pen_context_closing)==1'
            elif variant=='no-publish-gate':
                old='if (pen_mali_context_publish_checked(kctx))'
                assert body.count(old)==1;body=body.replace(old,'if (false && pen_mali_context_publish_checked(kctx))',1)
                cases,reason=('late-constructor',),'!created'
            elif variant=='no-workqueue-join':
                old='\tflush_workqueue(kctx->jctx.job_done_wq);'
                assert lifetime.count(old)==1;lifetime=lifetime.replace(old,'\t/* injected missing join */',1)
                cases,reason=('live',),'flushes==1'
            elif variant=='no-ring-gate':
                old='\t\tkbdev->hwaccess.backend.pen_reset_ring_retired && '
                assert lifetime.count(old)==1;lifetime=lifetime.replace(old,'\t\t',1)
                cases,reason=('rings-live',),'==expected'
            elif variant=='no-final-signaller-join':
                old='\tmutex_lock(&kbdev->kctx_list_lock);\n\tmutex_unlock(&kbdev->kctx_list_lock);'
                assert lifetime.count(old)==1;lifetime=lifetime.replace(old,'',1)
                cases,reason=('last-close-wake',),'join_attempted&&!atomic_load(&drain_done)'
            elif variant=='double-clock-read':
                old=function(lifetime,'static unsigned long pen_mali_context_remaining(')
                new=old.replace('\tunsigned long now = jiffies;','').replace(
                    'time_before(now, deadline) ? deadline - now : 0',
                    'time_before(jiffies, deadline) ? deadline - jiffies : 0')
                lifetime=lifetime.replace(old,new,1)
                cases,reason=('clock-last-tick',),'==expected && tick_reads==1'
            common=(module/'context/mali_kbase_context.c').read_text()
            jd=(module/'mali_kbase_jd.c').read_text()
            methods={
                'context_constructor':body,'context_lifetime':lifetime,
                'context_cancel':(PROJECT/'chromium/driver-overlays/pen_mali_context.c').read_text(),
                'context_list':'\n'.join(function(common,n) for n in
                    ('int kbase_context_add_to_dev_list(','void kbase_context_remove_from_dev_list(')),
                'context_jd':'\n'.join(function(jd,n) for n in
                    ('void kbase_jd_cancel_context(','void kbase_jd_zap_context(')),
            }
            for name,text in methods.items():(root/(name+'.inc')).write_text(text)
            binary=root/variant
            subprocess.run(['cc','-std=gnu11','-O0','-g','-Wall','-Wextra','-Werror','-Wno-unused-function',
                '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie','-pthread',
                '-DPEN_GPU_STOCK_CONTEXT_CANCEL=1','-DPEN_GPU_STOCK_CONTEXT_CLOSE=1','-DPEN_GPU_STOCK_CONTEXT_DRAIN=1',
                '-I'+str(root),'-I'+str(HERE/'fixtures'),'-I'+str(PROJECT/'chromium/driver-overlays'),
                str(HERE/'g17_context_drain_test.c'),'-o',str(binary)],check=True,timeout=30)
            for case in cases:
                done=subprocess.run([str(binary),case],capture_output=True,text=True,timeout=15,
                    env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
                if reason:
                    if done.returncode!=-6 or reason not in done.stderr:
                        raise RuntimeError(variant+'/'+case+' did not reproduce intended failure: '+done.stderr)
                elif done.returncode or done.stderr:raise RuntimeError(case+': '+done.stderr)
            results[variant]=dict(cases=list(cases),actual_methods_sha256={n:hashlib.sha256(t.encode()).hexdigest() for n,t in methods.items()})
    if any(hashlib.sha256(Path(p).read_bytes()).hexdigest()!=digest for p,digest in digests.items()):
        raise RuntimeError('Context drain inputs changed')
    print(json.dumps(dict(results=results,inputs_sha256=digests,actual_constructor_table_unwind_close_and_tracker=True,
        kernel_pm_scheduler_workqueue_wait_services_mocked=True,hardware_accepted=False,
        global_pm_and_reset_pin_return_complete=False),indent=2))


if __name__=='__main__':main()
