# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Execute real core reference APIs and real Mali queue methods together."""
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

PATCH = '0036-g17-seal-devfreq-work-and-return-owned-suspend.patch'
CASES = ('normal', 'foreign', 'suspend-error', 'suspend-retry', 'target-error', 'resume-error',
         'resume-target-error', 'pm-failed', 'closed', 'pending-close', 'close-during-success',
         'close-during-error', 'alloc-fail')


def methods(module):
    text = (module / 'backend/gpu/mali_kbase_devfreq.c').read_text()
    return '\n'.join(function(text, name) for name in ('static void kbase_devfreq_suspend_resume_worker(',
        'void kbase_devfreq_enqueue_work(', 'static int kbase_devfreq_work_init(', 'static void kbase_devfreq_work_term('))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--control-only', action='store_true')
    args = parser.parse_args(); source = args.source_root.resolve()
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    if (subprocess.check_output(['git', '-C', str(source), 'rev-parse', 'HEAD'], text=True).strip() != compiler.REVISION or
        subprocess.check_output(['git', '-C', str(source), 'status', '--porcelain', '--untracked-files=no'], text=True)):
        raise ValueError('Requires clean pinned source')
    core = source / 'drivers/devfreq/devfreq.c'
    core_methods = '\n'.join(function(core.read_text(), n) for n in ('int devfreq_suspend_device(', 'int devfreq_resume_device('))
    here = Path(__file__).parent
    actors = [Path(__file__), here/'g17_devfreq_queue_test.c', core,
              source/compiler.BIFROST/'backend/gpu/mali_kbase_devfreq.c',
              PROJECT/'chromium/scripts/compile_g17_candidate.py', here/'test_g17_opp_power.py',
              *[PROJECT/'chromium/driver-patches'/p for p in compiler.TARGET_PATCHES['g17-devfreq-owner']]]
    if not args.control_only: actors.append(PROJECT/'chromium/driver-patches'/PATCH)
    inputs = {str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in actors}; results = {}
    with tempfile.TemporaryDirectory(prefix='pen-devfreq-queue-') as tmp:
        root = Path(tmp); module = compiler.stage_module_inputs(source,root/'staged','g17-devfreq-owner')
        for p in compiler.TARGET_PATCHES['g17-devfreq-owner']:
            subprocess.run(['git','apply','--whitespace=error-all',str(PROJECT/'chromium/driver-patches'/p)],cwd=root/'staged',check=True,timeout=15)
        (root/'devfreq_core_reference_methods.inc').write_text(core_methods)
        for variant in (('control',) if args.control_only else ('control','candidate',
                'skip-suspend-owner','skip-resume-return','skip-error-latch','false-acted',
                'ignore-close','ignore-pm-error','ignore-error-gates','drop-late-count')):
            if variant == 'candidate':
                subprocess.run(['git','apply','--whitespace=error-all',str(PROJECT/'chromium/driver-patches'/PATCH)],cwd=root/'staged',check=True,timeout=15)
            body = methods(module); selected=None; reason=None
            if variant=='skip-suspend-owner':
                token='\t\theld = true;'; assert body.count(token)==1
                body=body.replace(token,'',1); selected=('normal',); reason='d.devfreq_queue.suspend_ref_held'
            elif variant=='skip-resume-return':
                token='\t\theld = false;'; assert body.count(token)==1
                body=body.replace(token,'',1); selected=('normal',); reason='!d.devfreq_queue.suspend_ref_held'
            elif variant=='skip-error-latch':
                token='\t\tinfo->transition_error = error;'; assert body.count(token)==1
                body=body.replace(token,'\t\tinfo->transition_error = 0;',1)
                selected=('suspend-error',); reason='transition_error==-EIO'
            elif variant=='false-acted':
                token='\telse\n\t\tinfo->acted_type = type;'; assert body.count(token)==1
                body=body.replace(token,'\tinfo->acted_type = type;',1)
                selected=('suspend-error',); reason='acted_type==DEVFREQ_WORK_RESUME'
            elif variant=='ignore-close':
                token='info->closed || '; assert body.count(token)==1
                body=body.replace(token,'',1); selected=('pending-close',); reason='!suspends && !resumes'
            elif variant=='ignore-pm-error':
                token='pen_mali_pm_job_error(kbdev)'; assert body.count(token)==2
                body=body.replace(token,'0'); selected=('pm-failed',); reason='!suspends && !resumes'
            elif variant=='ignore-error-gates':
                a='info->transition_error || ';b=' && !kbdev->devfreq_queue.transition_error'
                assert body.count(a)==body.count(b)==1
                body=body.replace(a,'',1).replace(b,'',1)
                selected=('suspend-retry',); reason='suspends==1 && !resumes'
            elif variant=='drop-late-count':
                token='\tinfo->suspend_ref_held = held;'; assert body.count(token)==1
                body=body.replace(token,'\tif (info->closed) {\n\t\tspin_unlock_irqrestore(&kbdev->hwaccess_lock, flags);\n\t\treturn;\n\t}\n'+token,1)
                selected=('close-during-success',); reason='d.devfreq_queue.suspend_ref_held'
            (root/'devfreq_queue_actual_methods.inc').write_text(body)
            binary = root/variant
            subprocess.run(['cc','-std=gnu11','-O0','-g','-Wall','-Wextra','-Werror','-Wno-unused-function',
                '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie',
                *([] if variant=='control' else ['-DPEN_GPU_STOCK_DEVFREQ_REFS=1']),
                '-I'+str(root),str(here/'g17_devfreq_queue_test.c'),'-o',str(binary)],check=True,timeout=30)
            cases = ('suspend-error','target-error','pm-failed','closed','pending-close') if variant=='control' else (selected or CASES)
            for case in cases:
                done = subprocess.run([str(binary),case],capture_output=True,text=True,timeout=5,
                    env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
                if variant=='control':
                    expected = 'acted_type==DEVFREQ_WORK_RESUME' if case in ('suspend-error','target-error') else '!suspends && !resumes'
                    if done.returncode != -6 or expected not in done.stderr:
                        raise RuntimeError('Old queue control did not fail as expected: '+case+': '+done.stderr)
                elif reason:
                    if done.returncode != -6 or reason not in done.stderr:
                        raise RuntimeError('Queue mutation not refused: '+variant+': '+done.stderr)
                elif done.returncode or done.stderr: raise RuntimeError(case+': '+done.stderr)
            results[variant] = dict(cases=list(cases),actual_methods_sha256=hashlib.sha256(body.encode()).hexdigest())
    assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==h for p,h in inputs.items())
    print(json.dumps(dict(results=results,inputs_sha256=inputs,actual_core_methods_sha256=hashlib.sha256(core_methods.encode()).hexdigest(),
        real_core_count_order_and_mali_queue=True,kernel_governor_target_lock_work_services_mocked=True,
        hardware_accepted=False),indent=2))


if __name__ == '__main__': main()
