# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Real core resource entries and production initializer, with provider spies."""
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


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root',type=Path)
    parser.add_argument('--work-dir',type=Path)
    parser.add_argument('--control-only',action='store_true')
    args=parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    source=args.source_root.resolve() if args.source_root else None
    if args.control_only and not source:
        parser.error('--control-only requires --source-root')
    if source and (subprocess.check_output(['git','-C',str(source),'rev-parse','HEAD'],text=True).strip()!=compiler.REVISION
            or subprocess.check_output(['git','-C',str(source),'status','--porcelain','--untracked-files=no'],text=True)):
        raise ValueError('Requires clean pinned non-Android source')
    cases=[(name,0)for name in ('normal','repeat','context','status','snapshot','off','active',
        'partial-clocks','empty-opps','oversize-opps','pending-missing','drift','preexisting',
        'late-drift','no-applied-rate','foreign-clock-count','foreign-regulator-count','null-device','null-node')]
    cases +=[(kind,index)for kind in ('name','clock','defer')for index in range(4)]
    cases +=[(kind,index)for kind in ('foreign-clock','foreign-regulator')for index in range(4)]
    actors=[Path(__file__),Path(__file__).with_name('g17_owned_resources_test.c'),
        PROJECT/'chromium/scripts/compile_g17_candidate.py',
        *[PROJECT/'chromium/driver-overlays'/name for name in (
            'pen_mali_pm.h','pen_mali_resources.h','pen_mali_resources.c')],
        *[PROJECT/'chromium/kernel-compat'/name for name in ('pen_gpu_domain.h','pen_gpu_opps.h')]]
    if source:
        actors +=[source/compiler.BIFROST/name for name in (
            'mali_kbase_core_linux.c','device/backend/mali_kbase_device_jm.c')]
        actors +=[PROJECT/'chromium/driver-patches'/name for name in compiler.TARGET_PATCHES['g17-resources']]
    inputs={str(path):hashlib.sha256(path.read_bytes()).hexdigest()for path in actors}
    with tempfile.TemporaryDirectory(prefix='pen-g17-resource-test-',dir=args.work_dir)as temporary:
        root=Path(temporary)
        if source:
            module=compiler.stage_module_inputs(source,root/'staged','g17-pm')
            for name in compiler.TARGET_PATCHES['g17-pm']:
                subprocess.run(['git','apply','--whitespace=error-all',str(PROJECT/'chromium/driver-patches'/name)],
                    cwd=root/'staged',check=True,timeout=10)
            core=module/'mali_kbase_core_linux.c'
            original=core.read_text()
        def entries(text):
            return text[:text.index('#include')]+'\n'+ '\n'.join(function(text,name)for name in (
                'int power_control_init(', 'void power_control_term('))
        def build_and_run(control):
            if source:
                (root/'g17_resource_entries.inc').write_text(entries(core.read_text()))
            for name in ('clk.h','of_clk.h','of.h','kernel.h'):
                target=root/'linux'/name; target.parent.mkdir(exist_ok=True)
                target.write_text('/* Kernel provider declarations are the explicit fixture boundary. */\n')
            (root/'mali_kbase.h').write_text('/* Mali fields are explicit fixture boundaries. */\n')
            binary=root/('control'if control else 'candidate')
            subprocess.run(['cc','-std=gnu11','-O0','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie',
                *(['-DPEN_RESOURCE_CONTROL=1']if control else []),
                *([]if source else ['-DPEN_RESOURCE_DIRECT=1']),'-I'+str(root),
                '-I'+str(PROJECT/'chromium/driver-overlays'),'-I'+str(PROJECT/'chromium/kernel-compat'),
                str(Path(__file__).with_name('g17_owned_resources_test.c')),'-o',str(binary)],
                check=True,timeout=30)
            for kind,index in ([('normal',0)]if control else cases):
                done=subprocess.run([str(binary),kind,str(index)],text=True,capture_output=True,timeout=8,
                    env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
                if control:
                    if done.returncode!=-6 or '!mutations' not in done.stderr:
                        raise RuntimeError('Old initializer did not reproduce duplicate ownership: '+done.stderr)
                elif done.returncode or done.stderr:raise RuntimeError(f'{kind}/{index}: {done.stderr}')
        if not source:
            build_and_run(False)
            if any(hashlib.sha256(Path(path).read_bytes()).hexdigest()!=digest for path,digest in inputs.items()):
                raise RuntimeError('Fixture inputs changed during tests')
            print(json.dumps(dict(cases=len(cases),actual_resource_initializer=True,
                actual_core_entries=False,hardware_accepted=False,inputs_sha256=inputs),indent=2)); return
        build_and_run(True)
        if args.control_only:
            print(json.dumps(dict(old_duplicate_ownership_reproduced=True,hardware_accepted=False))); return
        patch=PROJECT/'chromium/driver-patches/0016-g17-borrow-only-observer-clock-references.patch'
        subprocess.run(['git','apply','--check','--whitespace=error-all',str(patch)],cwd=root/'staged',check=True,timeout=10)
        subprocess.run(['git','apply','--whitespace=error-all',str(patch)],cwd=root/'staged',check=True,timeout=10)
        build_and_run(False)
        # Verify the real reverse init table drains trace notifiers before refs.
        table=(module/'device/backend/mali_kbase_device_jm.c').read_text()
        init=table[table.index('static const struct kbase_device_init dev_init[]'):]
        assert init.index('kbase_device_pm_init, kbase_device_pm_term')<init.index(
            'kbase_clk_rate_trace_manager_init, kbase_clk_rate_trace_manager_term')
        if any(hashlib.sha256(Path(path).read_bytes()).hexdigest()!=digest for path,digest in inputs.items()):
            raise RuntimeError('Source/fixture inputs changed during tests')
        print(json.dumps(dict(old_duplicate_ownership_reproduced=True,cases=len(cases),
            actual_core_entries=True,actual_resource_initializer=True,provider_services_mocked=True,
            whole_notifier_drain_tested=False,hardware_accepted=False,
            inputs_sha256=inputs,
            old_entries_sha256=hashlib.sha256(entries(original).encode()).hexdigest(),
            new_entries_sha256=hashlib.sha256(entries(core.read_text()).encode()).hexdigest(),
            patch_sha256=hashlib.sha256(patch.read_bytes()).hexdigest()),indent=2))


if __name__=='__main__':main()
