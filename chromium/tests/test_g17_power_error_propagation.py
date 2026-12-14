# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Actual early/feature methods and literal reset/clock acquisition phases."""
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


def extract(module):
    backend=(module/'backend/gpu/mali_kbase_pm_backend.c').read_text()
    device=(module/'device/mali_kbase_device.c').read_text()
    props=(module/'backend/gpu/mali_kbase_gpuprops_backend.c').read_text()
    driver=(module/'backend/gpu/mali_kbase_pm_driver.c').read_text()
    declaration='int' if '\nint kbase_pm_register_access_enable(' in backend else 'void'
    bodies=[backend[:backend.index('#include')],
        function(backend,declaration+' kbase_pm_register_access_enable('),
        function(backend,'void kbase_pm_register_access_disable('),
        device[:device.index('#include')],function(device,'int kbase_device_early_init('),
        props[:props.index('#include')],function(props,'int kbase_backend_gpuprops_get_features(')]
    # Keep each literal acquisition prefix, replacing only its untested tail
    # with a spy for the first MMIO boundary. This is not whole-reset coverage.
    hw=function(driver,'int kbase_pm_init_hw(')
    hw=hw[:hw.index('\n\t/* Ensure interrupts are off')]
    bodies += [driver[:driver.index('#include')],hw+'\n\t(void)irq_flags; (void)flags; ++mmio; return err;\n}\n']
    clock=function(driver,'void kbase_pm_clock_on(')
    clock=clock[:clock.index('\n\tif (reset_required) {')]
    bodies += [clock+'\n\t(void)flags; reset_seen=reset_required; ++mmio;\n}\n']
    return '\n'.join(bodies)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root',type=Path,required=True)
    parser.add_argument('--work-dir',type=Path)
    args=parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    source=args.source_root.resolve()
    revision=subprocess.check_output(['git','-C',str(source),'rev-parse','HEAD'],text=True).strip()
    if revision!=compiler.REVISION or subprocess.check_output(
            ['git','-C',str(source),'status','--porcelain','--untracked-files=no'],text=True):
        raise ValueError('Requires clean pinned real Mali source')
    results={}
    with tempfile.TemporaryDirectory(prefix='pen-g17-power-errors-',dir=args.work_dir)as temporary:
        root=Path(temporary)
        module=compiler.stage_module_inputs(source,root/'staged','g17-pm')
        for name in compiler.TARGET_PATCHES['g17-binding']:
            subprocess.run(['git','apply','--whitespace=error-all',str(PROJECT/'chromium/driver-patches'/name)],
                           cwd=root/'staged',check=True,timeout=10)
        old=extract(module)
        patch=PROJECT/'chromium/driver-patches/0015-g17-route-runtime-pm-through-owned-domain.patch'
        patch_hash=hashlib.sha256(patch.read_bytes()).hexdigest()
        subprocess.run(['git','apply','--check','--whitespace=error-all',str(patch)],cwd=root/'staged',check=True,timeout=10)
        subprocess.run(['git','apply','--whitespace=error-all',str(patch)],cwd=root/'staged',check=True,timeout=10)
        for variant,bodies in (('control',old),('candidate',extract(module))):
            (root/'g17_power_error_methods.inc').write_text(bodies)
            binary=root/variant
            subprocess.run(['cc','-std=gnu11','-O0','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie',
                '-I'+str(root),str(Path(__file__).with_name('g17_power_error_test.c')),'-o',str(binary)],
                check=True,timeout=30)
            for kind in ('early','features','init-hw','clock'):
                for code in ((-5,)if variant=='control' else(-5,0,1)):
                    done=subprocess.run([str(binary),kind,str(code)],text=True,capture_output=True,timeout=8,
                        env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
                    if variant=='control':
                        if done.returncode!=-6 or 'Assertion' not in done.stderr:
                            raise RuntimeError(f'Original {kind} did not reproduce lost power error: '+done.stderr)
                    elif done.returncode or done.stderr:raise RuntimeError(f'{kind}/{code}: {done.stderr}')
            results[variant]=dict(source_phase_sha256=hashlib.sha256(bodies.encode()).hexdigest(),
                cases=4 if variant=='control' else 12)
    if hashlib.sha256(patch.read_bytes()).hexdigest()!=patch_hash:raise RuntimeError('Patch changed during test')
    print(json.dumps(dict(results=results,patch_sha256=patch_hash,old_power_error_loss_reproduced=True,
        actual_early_and_feature_methods=True,reset_and_clock_acquisition_phase_only=True,
        whole_runtime_job_recovery=False,hardware_accepted=False),indent=2))


if __name__=='__main__':main()
