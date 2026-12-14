# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Actual terminal counter API and owner; physical stop remains a boundary."""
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

PATCH='0028-g17-return-failed-counter-disable-without-restarting.patch'
CASES=('fatal','foreign','duplicate','pending','powered','unquiesced','healthy','unowned',
    'bad-count','already-terminal','null','atomic','acquire','dump','init-race','normal',
    'empty','acquire-normal','init-error','already-inited')


def declaration(text, name):
    start=text.index(name)
    return text[start:text.index('};',start)+2]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root',type=Path,required=True)
    parser.add_argument('--work-dir',type=Path)
    parser.add_argument('--control-only',action='store_true')
    args=parser.parse_args();source=args.source_root.resolve()
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    if (subprocess.check_output(['git','-C',str(source),'rev-parse','HEAD'],text=True).strip()!=compiler.REVISION
            or subprocess.check_output(['git','-C',str(source),'status','--porcelain','--untracked-files=no'],text=True)):
        raise ValueError('Requires clean pinned source')
    paths=[Path(__file__),Path(__file__).with_name('g17_counter_terminal_test.c'),
        PROJECT/'chromium/scripts/compile_g17_candidate.py',
        PROJECT/'chromium/driver-overlays/pen_mali_counter.c',
        PROJECT/'chromium/driver-overlays/pen_mali_counter.h',
        *[PROJECT/'chromium/driver-patches'/p for p in compiler.TARGET_PATCHES['g17-counter-ack']]]
    if not args.control_only:paths.append(PROJECT/'chromium/driver-patches'/PATCH)
    inputs={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths};results={}
    with tempfile.TemporaryDirectory(prefix='pen-counter-terminal-',dir=args.work_dir) as temp:
        root=Path(temp);module=compiler.stage_module_inputs(source,root/'staged','g17-counter-ack')
        for name in compiler.TARGET_PATCHES['g17-counter-ack']:
            subprocess.run(['git','apply','--whitespace=error-all',str(PROJECT/'chromium/driver-patches'/name)],cwd=root/'staged',check=True,timeout=15)
        for variant in (('control',) if args.control_only else ('control','candidate','unsafe-enable','missing-publish-gate','early-owner-clear','missing-dump-gate')):
            if variant=='candidate':
                subprocess.run(['git','apply','--check','--whitespace=error-all',str(PROJECT/'chromium/driver-patches'/PATCH)],cwd=root/'staged',check=True,timeout=15)
                subprocess.run(['git','apply','--whitespace=error-all',str(PROJECT/'chromium/driver-patches'/PATCH)],cwd=root/'staged',check=True,timeout=15)
            text=(module/'hwcnt/mali_kbase_hwcnt.c').read_text()
            decl='\n'.join(declaration(text,name) for name in ('enum kbase_hwcnt_accum_state {',
                'struct kbase_hwcnt_accumulator {','struct kbase_hwcnt_context {'))
            names=('static void kbasep_hwcnt_accumulator_enable(', 'bool kbase_hwcnt_context_disable_atomic(',
                'void kbase_hwcnt_context_enable(', 'int kbase_hwcnt_accumulator_acquire(',
                'static int kbasep_hwcnt_accumulator_dump(')
            methods='\n'.join(function(text,name) for name in names)
            owner=(PROJECT/'chromium/driver-overlays/pen_mali_counter.c').read_text()
            methods+='\n'+function(owner,'void pen_mali_counter_enable(')
            if variant!='control':
                methods+='\n'+function(text,'int kbase_hwcnt_context_release_failed_disable(')
                methods+='\n'+function(owner,'int pen_mali_counter_release_failed(')
            old,new,cases,reason={
                'control':('', '', ('fatal',), 'fatal_disable_remains_owned'),
                'candidate':('', '', CASES, ''),
                'unsafe-enable':('hctx->disable_count == 1 && !hctx->failed','hctx->disable_count == 1',('foreign',),'!h.disable_count && !hardware_calls'),
                'missing-publish-gate':('if (hctx->failed) {','if (false) {',('init-race',),'acquire_result==-EIO'),
                'early-owner-clear':('error = kbase_hwcnt_context_release_failed_disable(kbdev->hwcnt_gpu_ctx);',
                    'kbdev->hwaccess.backend.pen_counter_disabled = false;\n\terror = kbase_hwcnt_context_release_failed_disable(kbdev->hwcnt_gpu_ctx);',('bad-count',),'d.hwaccess.backend.pen_counter_disabled'),
                'missing-dump-gate':('\tif (hctx->failed)\n\t\treturn -EIO;','\t(void)hctx;',('dump',),'kbasep_hwcnt_accumulator_dump')
            }[variant]
            if old:
                if methods.count(old)!=1:raise ValueError('Ambiguous terminal control: '+variant)
                methods=methods.replace(old,new,1)
            (root/'terminal_declarations.inc').write_text(decl)
            (root/'terminal_methods.inc').write_text(methods)
            binary=root/variant
            subprocess.run(['cc','-std=gnu11','-O0','-g','-Wall','-Wextra','-Werror','-Wno-unused-function',
                '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie','-pthread',
                *(['-DOLD_TERMINAL_CONTROL=1'] if variant=='control' else []),'-I'+str(root),
                str(Path(__file__).with_name('g17_counter_terminal_test.c')),'-o',str(binary)],check=True,timeout=30)
            for case in cases:
                result=subprocess.run([str(binary),case],text=True,capture_output=True,timeout=10,
                    env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
                if variant!='candidate':
                    if result.returncode!=-6 or reason not in result.stderr:
                        raise RuntimeError(variant+'/'+case+' did not reproduce the intended failure: '+result.stderr)
                elif result.returncode or result.stderr:raise RuntimeError(case+': '+result.stderr)
            results[variant]=dict(cases=list(cases),actual_methods_sha256=hashlib.sha256(methods.encode()).hexdigest(),
                actual_declarations_sha256=hashlib.sha256(decl.encode()).hexdigest())
    if any(hashlib.sha256(Path(p).read_bytes()).hexdigest()!=digest for p,digest in inputs.items()):
        raise RuntimeError('Counter terminal inputs changed')
    print(json.dumps(dict(results=results,inputs_sha256=inputs,actual_counter_api_and_owner=True,
        physical_stop_and_allocator_boundaries_mocked=True,hardware_accepted=False,
        global_pm_module_reset_leases_complete=False),indent=2))


if __name__=='__main__':main()
