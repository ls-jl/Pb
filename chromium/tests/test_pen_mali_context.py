# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Real context-reference/cancel implementation with concurrent close/wake controls."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import tempfile
from test_g17_reset_lifetime import PROJECT,compiler
from test_g17_opp_power import function

PATCH='0024-g17-cancel-live-contexts-and-gate-failed-submission.patch'
HERE=Path(__file__).parent


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root',type=Path,required=True)
    parser.add_argument('--work-dir',type=Path)
    args=parser.parse_args();source=args.source_root.resolve();resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    if (subprocess.check_output(['git','-C',str(source),'rev-parse','HEAD'],text=True).strip()!=compiler.REVISION or
        subprocess.check_output(['git','-C',str(source),'status','--porcelain','--untracked-files=no'],text=True)):
        raise ValueError('Requires clean pinned source')
    actors=[Path(__file__),HERE/'mali_context_test.c',HERE/'fixtures/mali_context_boundary.h',
        HERE/'test_g17_opp_power.py',PROJECT/'chromium/scripts/compile_g17_candidate.py',
        PROJECT/'chromium/driver-overlays/pen_mali_context.c',PROJECT/'chromium/driver-overlays/pen_mali_context.h',
        source/compiler.BIFROST/'mali_kbase_jd.c',
        source/compiler.BIFROST/'mali_kbase_core_linux.c',
        *[PROJECT/'chromium/driver-patches'/name for name in (*compiler.TARGET_PATCHES['g17-retire'],PATCH)]]
    inputs={str(p):hashlib.sha256(p.read_bytes()).hexdigest()for p in actors};results={}
    body=(PROJECT/'chromium/driver-overlays/pen_mali_context.c').read_text()
    join='\tmutex_lock(&kbdev->kctx_list_lock);\n\tmutex_unlock(&kbdev->kctx_list_lock);'
    if body.count(join)!=1:raise ValueError('Cannot uniquely identify the actual final-signaller join')
    with tempfile.TemporaryDirectory(prefix='pen-context-cancel-',dir=args.work_dir)as temporary:
        root=Path(temporary);module=compiler.stage_module_inputs(source,root/'staged','g17-retire')
        for name in compiler.TARGET_PATCHES['g17-retire']:
            subprocess.run(['git','apply','--whitespace=error-all',str(PROJECT/'chromium/driver-patches'/name)],cwd=root/'staged',check=True,timeout=10)
        old_core=(module/'mali_kbase_core_linux.c').read_text()
        subprocess.run(['git','apply','--whitespace=error-all',str(PROJECT/'chromium/driver-patches'/PATCH)],cwd=root/'staged',check=True,timeout=10)
        new_core=(module/'mali_kbase_core_linux.c').read_text()
        jd=(module/'mali_kbase_jd.c').read_text()
        methods=jd[:jd.index('#include')]+'\n'.join(function(jd,name)for name in
            ('void kbase_jd_cancel_context(', 'void kbase_jd_zap_context('))
        (root/'jd_cancel_methods.inc').write_text(methods)
        (root/'mali_kbase.h').write_text('#include "mali_context_boundary.h"\n')
        for variant in ('no-signaller-join','old-file-close','candidate'):
            text=body.replace(join,'',1)if variant=='no-signaller-join'else body
            (root/'pen_context_methods.inc').write_text(text);binary=root/variant
            core=old_core if variant=='old-file-close'else new_core
            (root/'file_delete_methods.inc').write_text(core[:core.index('#include')]+function(core,'static void kbase_file_delete('))
            subprocess.run(['cc','-std=gnu11','-O0','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie','-pthread',
                '-DPEN_GPU_STOCK_CONTEXT_CANCEL=1',
                '-I'+str(root),'-I'+str(HERE/'fixtures'),'-I'+str(PROJECT/'chromium/driver-overlays'),
                str(HERE/'mali_context_test.c'),'-o',str(binary)],check=True,timeout=30)
            cases=('race',)if variant=='no-signaller-join'else('file-close',)if variant=='old-file-close'else('normal','powered','unproven','healthy','race','file-close')
            for case in cases:
                done=subprocess.run([str(binary),case],capture_output=True,text=True,timeout=15,
                    env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
                if variant!='candidate':
                    expected='!atomic_load(&close_returned)'if variant=='no-signaller-join'else'c->pen_fatal_closing'
                    if done.returncode!=-6 or expected not in done.stderr:
                        raise RuntimeError('Missing-join control did not reproduce premature teardown: '+done.stderr)
                elif done.returncode or done.stderr:raise RuntimeError(case+': '+done.stderr)
            results[variant]=dict(cases=list(cases),actual_context_source_sha256=hashlib.sha256(text.encode()).hexdigest())
    if any(hashlib.sha256(Path(p).read_bytes()).hexdigest()!=digest for p,digest in inputs.items()):raise RuntimeError('Context inputs changed')
    print(json.dumps(dict(results=results,inputs_sha256=inputs,actual_context_and_jd_cancel=True,
        kernel_wait_layout_pm_and_job_scheduler_mocked=True,native_lifecycle_accepted=False,hardware_accepted=False),indent=2))


if __name__=='__main__':main()
