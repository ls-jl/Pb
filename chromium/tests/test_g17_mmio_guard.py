# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Actual G17 register/removal and canonical IRQ error access, with bus spies."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import tempfile

from test_g17_opp_power import function

PROJECT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(PROJECT/'chromium/scripts'))
import compile_g17_candidate as compiler
CASES=('healthy','healthy-removed','physical','unknown-zero','local','closing','unbound',
    'missing-context','missing-domain','off')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root',type=Path,required=True)
    parser.add_argument('--work-dir',type=Path)
    parser.add_argument('--control-only',action='store_true')
    args=parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    source=args.source_root.resolve()
    if (subprocess.check_output(['git','-C',str(source),'rev-parse','HEAD'],text=True).strip()!=compiler.REVISION
            or subprocess.check_output(['git','-C',str(source),'status','--porcelain','--untracked-files=no'],text=True)):
        raise ValueError('Requires clean pinned source')
    actors=[Path(__file__),Path(__file__).with_name('g17_mmio_guard_test.c'),
        PROJECT/'chromium/scripts/compile_g17_candidate.py',
        PROJECT/'chromium/driver-overlays/pen_mali_pm.c',PROJECT/'chromium/kernel-compat/pen_gpu_domain.c']
    actors +=[source/compiler.BIFROST/name for name in (
        'device/backend/mali_kbase_device_hw_jm.c','device/mali_kbase_device_hw.c')]
    actors +=[Path(__file__).with_name('test_g17_opp_power.py')]
    actors +=[PROJECT/'chromium/driver-patches'/name for name in compiler.TARGET_PATCHES['g17-thermal']]
    patch=PROJECT/'chromium/driver-patches/0018-g17-guard-register-access-after-power-failure.patch'
    if not args.control_only:actors +=[patch]
    inputs={str(path):hashlib.sha256(path.read_bytes()).hexdigest()for path in actors}
    def methods(module):
        reg=(module/'device/backend/mali_kbase_device_hw_jm.c').read_text()
        removed=(module/'device/mali_kbase_device_hw.c').read_text()
        pm=(PROJECT/'chromium/driver-overlays/pen_mali_pm.c').read_text()
        domain=(PROJECT/'chromium/kernel-compat/pen_gpu_domain.c').read_text()
        return '\n'.join([text[:text.index('#include')]for text in (reg,removed,pm,domain)]+[
            function(domain,'int pen_gpu_domain_error('),function(pm,'static int pen_mali_pm_latch('),
            function(pm,'int pen_mali_pm_io_error('),function(reg,'void kbase_reg_write('),
            function(reg,'u32 kbase_reg_read('),function(removed,'bool kbase_is_gpu_removed(')])
    results={}
    with tempfile.TemporaryDirectory(prefix='pen-g17-mmio-',dir=args.work_dir)as temporary:
        root=Path(temporary)
        module=compiler.stage_module_inputs(source,root/'staged','g17-thermal')
        for name in compiler.TARGET_PATCHES['g17-thermal']:
            subprocess.run(['git','apply','--whitespace=error-all',str(PROJECT/'chromium/driver-patches'/name)],
                cwd=root/'staged',check=True,timeout=10)
        for variant in (('control',)if args.control_only else ('control','candidate')):
            if variant=='candidate':
                subprocess.run(['git','apply','--check','--whitespace=error-all',str(patch)],cwd=root/'staged',check=True,timeout=10)
                subprocess.run(['git','apply','--whitespace=error-all',str(patch)],cwd=root/'staged',check=True,timeout=10)
            bodies=methods(module)
            (root/'g17_mmio_methods.inc').write_text(bodies)
            binary=root/variant
            subprocess.run(['cc','-std=gnu11','-O0','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie',
                '-DPEN_GPU_STOCK_MMIO_GUARD=1','-I'+str(root),str(Path(__file__).with_name('g17_mmio_guard_test.c')),
                '-o',str(binary)],check=True,timeout=30)
            for case in (('physical','unknown-zero')if variant=='control' else CASES):
                done=subprocess.run([str(binary),case],text=True,capture_output=True,timeout=8,
                    env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
                if variant=='control':
                    if done.returncode!=-6 or '!reads && !writes' not in done.stderr:
                        raise RuntimeError('Old MMIO did not reproduce failed-power bus access: '+done.stderr)
                elif done.returncode or done.stderr:raise RuntimeError(case+': '+done.stderr)
            results[variant]=dict(cases=2 if variant=='control' else len(CASES),
                actual_methods_sha256=hashlib.sha256(bodies.encode()).hexdigest())
    if any(hashlib.sha256(Path(path).read_bytes()).hexdigest()!=digest for path,digest in inputs.items()):
        raise RuntimeError('MMIO inputs changed during test')
    print(json.dumps(dict(results=results,inputs_sha256=inputs,actual_register_and_error_methods=True,
        bus_and_struct_layout_mocked=True,whole_job_cleanup=False,hardware_accepted=False),indent=2))


if __name__=='__main__':main()
