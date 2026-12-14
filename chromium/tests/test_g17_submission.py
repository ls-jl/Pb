# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Execute whole actual JD submission before/after fatal admission checks."""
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
CASES=('normal','entry-failed','copy-failed','second-failed','wait-failed','bad-user')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root',type=Path,required=True)
    parser.add_argument('--work-dir',type=Path)
    args=parser.parse_args();source=args.source_root.resolve();resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    if (subprocess.check_output(['git','-C',str(source),'rev-parse','HEAD'],text=True).strip()!=compiler.REVISION or
        subprocess.check_output(['git','-C',str(source),'status','--porcelain','--untracked-files=no'],text=True)):
        raise ValueError('Requires clean pinned source')
    actors=[Path(__file__),Path(__file__).with_name('g17_submission_test.c'),
        Path(__file__).with_name('test_g17_opp_power.py'),PROJECT/'chromium/scripts/compile_g17_candidate.py',
        source/compiler.BIFROST/'mali_kbase_jd.c',
        *[PROJECT/'chromium/driver-patches'/p for p in (*compiler.TARGET_PATCHES['g17-retire'],PATCH)]]
    inputs={str(p):hashlib.sha256(p.read_bytes()).hexdigest()for p in actors};results={}
    with tempfile.TemporaryDirectory(prefix='pen-submit-',dir=args.work_dir)as temporary:
        root=Path(temporary);module=compiler.stage_module_inputs(source,root/'staged','g17-retire')
        for name in compiler.TARGET_PATCHES['g17-retire']:
            subprocess.run(['git','apply','--whitespace=error-all',str(PROJECT/'chromium/driver-patches'/name)],cwd=root/'staged',check=True,timeout=10)
        for variant in ('control','candidate'):
            if variant=='candidate':subprocess.run(['git','apply','--whitespace=error-all',str(PROJECT/'chromium/driver-patches'/PATCH)],cwd=root/'staged',check=True,timeout=10)
            text=(module/'mali_kbase_jd.c').read_text();body=text[:text.index('#include')]+function(text,'int kbase_jd_submit(')
            (root/'g17_submission_methods.inc').write_text(body);binary=root/variant
            subprocess.run(['cc','-std=gnu11','-O0','-g','-Wall','-Wextra','-Werror',
                '-Wno-unused-function','-Wno-unused-parameter','-Wno-sign-compare','-fsanitize=address,undefined',
                '-fno-omit-frame-pointer','-fno-pie','-no-pie','-I'+str(root),
                '-DOLD_SUBMIT_CONTROL=1'if variant=='control'else'-DPEN_GPU_STOCK_CONTEXT_CANCEL=1',
                str(Path(__file__).with_name('g17_submission_test.c')),'-o',str(binary)],check=True,timeout=30)
            cases=('entry-failed','copy-failed')if variant=='control'else CASES
            for case in cases:
                done=subprocess.run([str(binary),case],capture_output=True,text=True,timeout=8,
                    env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
                if variant=='control':
                    if done.returncode!=-6 or 'result==-EIO'not in done.stderr:
                        raise RuntimeError('Old JD did not reproduce admission after failure: '+done.stderr)
                elif done.returncode or done.stderr:raise RuntimeError(case+': '+done.stderr)
            results[variant]=dict(cases=list(cases),actual_submit_body_sha256=hashlib.sha256(body.encode()).hexdigest())
    if any(hashlib.sha256(Path(p).read_bytes()).hexdigest()!=digest for p,digest in inputs.items()):raise RuntimeError('Submission inputs changed')
    print(json.dumps(dict(results=results,inputs_sha256=inputs,whole_actual_jd_submit=True,
        uapi_layout_copy_pm_and_atom_acceptance_mocked=True,hardware_accepted=False),indent=2))


if __name__=='__main__':main()
