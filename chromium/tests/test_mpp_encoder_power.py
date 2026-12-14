# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Run actual MPP task activation, worker and waiter code with kernel boundaries."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import tempfile

from test_g17_opp_power import function

PROJECT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(PROJECT/'chromium/scripts'))
import compile_mpp_encoder_candidate as builder
from compile_g17_candidate import REVISION


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root',type=Path,required=True)
    parser.add_argument('--work-dir',type=Path)
    args=parser.parse_args();source=args.source_root.resolve(strict=True)
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    def git(*a):return subprocess.check_output(['git','-C',str(source),*a],text=True).strip()
    if git('rev-parse','HEAD')!=REVISION or git('status','--porcelain','--untracked-files=no'):
        raise ValueError('Requires clean pinned non-Android kernel source')
    harness=Path(__file__).with_name('mpp_encoder_power_test.c')
    digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    names=('mpp_common.c','mpp_common.h','mpp_rkvenc2.c')
    inputs={str(p):digest(p) for p in (Path(__file__),harness,Path(builder.__file__),
        Path(__file__).with_name('test_g17_opp_power.py'),PROJECT/'chromium/scripts/compile_g17_candidate.py',
        *[source/builder.MODULE/n for n in names],*builder.PATCHES)}
    cases=[(n,0,0) for n in ('normal','pm-active','duplicate','foreign','owner-reuse','reuse-init')]
    cases +=[(n,0,e) for n in ('pm-get','pm-put','wait-default','wait-encoder','wait-slice','wait-poll',
        'wait-late-default','wait-late-encoder','wait-late-slice','wait-late-poll','wait-active-error',
        'run-started-error','finish-error','run-and-clock-off','timeout-reset-fail','timeout-clock-off','finish-reset-fail',
        'grf','grf-fallback','attach','frequency','activate','run','worker-pm-get') for e in (-5,-517)]
    cases +=[('no-run',0,0)]
    cases +=[('worker-normal',0,0)]
    cases +=[('timeout-normal',0,0)]
    cases +=[(n,i,e) for n,e in (('clock',-5),('clock-put',-16)) for i in range(3)]
    cases +=[('worker-clock',i,-5) for i in range(3)]
    controls=[('pm-get',0,-5),('duplicate',0,0),('foreign',0,0),('clock',1,-5),
        ('pm-put',0,-5),('wait-default',0,-5),('wait-slice',0,-5),('frequency',0,-5),('run',0,-5),
        ('finish-error',0,-5),('reuse-init',0,0),('grf-fallback',0,-5)]
    rows=[]
    with tempfile.TemporaryDirectory(prefix='pen-mpp-power-',dir=args.work_dir) as temporary:
        root=Path(temporary);stage=root/'stage';module=stage/builder.MODULE
        shutil.copytree(source/builder.MODULE,module)
        def apply(patch):
            subprocess.run(['git','apply','--check','--whitespace=error-all',str(patch)],cwd=stage,check=True)
            subprocess.run(['git','apply','--whitespace=error-all',str(patch)],cwd=stage,check=True)
        def declaration(text,start):
            i=text.index(start);return text[i:text.index('\n};',i)+3]
        def entries():
            c=(module/'mpp_common.c').read_text();e=(module/'mpp_rkvenc2.c').read_text();h=(module/'mpp_common.h').read_text()
            types=declaration(h,'enum mpp_task_state {')+'\n'
            if 'enum mpp_power_state {' in h:types+=declaration(h,'enum mpp_power_state {')+'\n'
            types+=declaration(e,'union rkvenc2_slice_len_info {')+'\n'+declaration(e,'struct rkvenc_poll_slice_cfg {')+'\n'
            parts=[c[:c.index('#include')],e[:e.index('#include')],function(h,'static inline int mpp_clk_safe_enable(')]
            if 'static inline int mpp_task_get_error(' in h:parts.append(function(h,'static inline int mpp_task_get_error('))
            parts +=[function(e,n) for n in ('static int rkvenc_clk_on(','static int rkvenc_clk_off(')]
            parts +=[function(c,n) for n in ('int mpp_power_on(','int mpp_power_off(','static int mpp_task_run(',
                'static void mpp_task_worker_default(','static int mpp_wait_result_default(','int mpp_task_finish(',
                'static void mpp_task_timeout_work(','int mpp_task_init(')]
            parts +=[function(e,n) for n in ('static int rkvenc2_task_default_process(','static int rkvenc2_wait_result(')]
            return '\n'.join(parts),types,'struct mpp_task *task)' in function(c,'int mpp_power_on(').split('{')[0]
        def run(label,scenarios,negative=False,mutation=None):
            text,types,owned=entries()
            if mutation:
                before,after=mutation
                if text.count(before)!=1:raise ValueError('Non-unique mutation: '+label)
                text=text.replace(before,after,1)
            (root/'mpp_power_types.inc').write_text(types);(root/'mpp_power_functions.inc').write_text(text)
            binary=root/label
            subprocess.run(['cc','-std=gnu11','-O0','-g','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
                '-fno-omit-frame-pointer','-fno-pie','-no-pie','-DPEN_TASK_POWER_API='+str(int(owned)),
                '-I'+str(root),str(harness),'-o',str(binary)],check=True,timeout=30)
            for case in scenarios:
                p=subprocess.run([str(binary),*map(str,case)],text=True,capture_output=True,timeout=8,
                    env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
                if negative:
                    if p.returncode!=42 or not p.stderr.startswith('CONTRACT: ') or 'Sanitizer' in p.stderr:
                        raise RuntimeError(f'Invalid negative control {case}: {p.returncode} {p.stderr}')
                elif p.returncode or p.stderr or p.stdout!='PASS task power/start/wait contract\n':
                    raise RuntimeError(f'{case}: {p.returncode} {p.stderr}')
                rows.append(dict(build=label,case=case,returncode=p.returncode,stderr=p.stderr))
            return dict(functions_sha256=hashlib.sha256(text.encode()).hexdigest(),types_sha256=hashlib.sha256(types.encode()).hexdigest())
        for patch in builder.PATCHES[:4]:apply(patch)
        old=run('old',controls,True)
        for patch in builder.PATCHES[4:]:apply(patch)
        new=run('candidate',cases)
        mutations=[
            ('owner','if (!task || READ_ONCE(mpp->power_owner) != task)',
             'if (false && (!task || READ_ONCE(mpp->power_owner) != task))',('owner-reuse',0,0)),
            ('power-status','\tif (ret)\n\t\treturn ret;\n\tmpp_debug_func(DEBUG_TASK_INFO,',
             '\tif (false && ret)\n\t\treturn ret;\n\tmpp_debug_func(DEBUG_TASK_INFO,',('worker-pm-get',0,-5)),
            ('worker-terminal','\t\t\t\tset_bit(TASK_STATE_DONE, &task->state);',
             '\t\t\t\t/* omitted */',('frequency',0,-5)),
            ('result-status','\n\t\tret = mpp_task_get_error(task);',
             '\n\t\tret = 0;',('wait-default',0,-5)),
            ('nonterminal','if (!test_bit(TASK_STATE_DONE, &task->state))',
             'if (false && !test_bit(TASK_STATE_DONE, &task->state))',('wait-active-error',0,-5)),
            ('started','\t\tif (test_bit(TASK_STATE_START, &task->state))',
             '\t\tif (false && test_bit(TASK_STATE_START, &task->state))',('run-started-error',0,-5)),
            ('quarantine','\t\t\t\tif (READ_ONCE(task_mpp->power_owner) == task)',
             '\t\t\t\tif (false && READ_ONCE(task_mpp->power_owner) == task)',('run-and-clock-off',0,-5)),
            ('slice-wakeup','\t\t\t\t\t\t mpp_task_get_error(task) ||',
             '\t\t\t\t\t\t false ||',('wait-late-slice',0,-5)),
            ('poll-wakeup','\t\t\t\t\t mpp_task_get_error(task) ||',
             '\t\t\t\t\t false ||',('wait-late-poll',0,-5)),
        ]
        for label,before,after,case in mutations:
            if label in ('slice-wakeup','poll-wakeup'):before,after='\n'+before,'\n'+after
            run('mutation-'+label,[case],True,(before,after))
        if any(digest(Path(n))!=v for n,v in inputs.items()):raise RuntimeError('Power test inputs changed')
        print(json.dumps(dict(kind='actual-mpp-task-power-start-wait',inputs=inputs,results=rows,old=old,new=new,
            staged_sources={name:digest(module/name) for name in names},kernel_providers_queue_refcounts_and_run_callback_mocked=True,
            memory_ordering_and_reset_dma_irq_teardown_tested=False,quarantine_recovery_tested=False,
            stock_abi_accepted=False,module_load_accepted=False,hardware_accepted=False),indent=2))


if __name__=='__main__':main()
