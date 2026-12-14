# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Run the real reset worker and read-only debugfs getter, not a status model."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import tempfile
from test_g17_reset_refs import compiler, methods, PROJECT
from test_g17_opp_power import function

PATCH = '0039-g17-expose-readonly-reset-retirement-status.patch'
CASES = ('healthy', 'retained', 'retired', 'retired-foreign', 'invalid-state', 'inconsistent-publication')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--control-only', action='store_true')
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    source = args.source_root.resolve()
    if (subprocess.check_output(['git', '-C', str(source), 'rev-parse', 'HEAD'], text=True).strip() != compiler.REVISION or
            subprocess.check_output(['git', '-C', str(source), 'status', '--porcelain', '--untracked-files=no'], text=True)):
        raise ValueError('Requires the clean pinned non-Android source')
    here = Path(__file__).parent
    actors = [Path(__file__), here/'g17_reset_status_test.c', here/'g17_reset_refs_test.c',
              here/'g17_reset_lifetime_test.c', here/'test_g17_reset_refs.py', here/'test_g17_reset_lifetime.py',
              here/'test_g17_opp_power.py', PROJECT/'chromium/scripts/compile_g17_candidate.py',
              *[PROJECT/'chromium/driver-patches'/p for p in compiler.TARGET_PATCHES['g17-reset-refs']]]
    if not args.control_only:
        actors.append(PROJECT/'chromium/driver-patches'/PATCH)
    inputs = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in actors}
    results = {}
    with tempfile.TemporaryDirectory(prefix='pen-reset-status-') as tmp:
        root = Path(tmp)
        module = compiler.stage_module_inputs(source, root/'module', 'g17-reset-refs')
        for name in compiler.TARGET_PATCHES['g17-reset-refs']:
            subprocess.run(['git', 'apply', '--whitespace=error-all', str(PROJECT/'chromium/driver-patches'/name)],
                           cwd=root/'module', check=True, timeout=15)
        core = module/'mali_kbase_core_linux.c'
        anchor = 'static int kbase_device_debugfs_reset_status_read('
        assert anchor not in core.read_text(), 'Old control unexpectedly has a status interface'
        results['control'] = 'no-readonly-retirement-interface'
        if not args.control_only:
            subprocess.run(['git', 'apply', '--whitespace=error-all', str(PROJECT/'chromium/driver-patches'/PATCH)],
                           cwd=root/'module', check=True, timeout=15)
            text = core.read_text()
            getter = function(text, anchor)
            # Registration uses the protected debugfs attr wrapper and has no setter.
            assert 'DEFINE_DEBUGFS_ATTRIBUTE(fops_reset_status, &kbase_device_debugfs_reset_status_read, NULL,' in text
            init = function(text, 'static struct dentry *init_debugfs(')
            assert 'debugfs_create_file("reset_status", 0400,' in init
            assert '&fops_reset_status)' in init
            (root/'g17_reset_methods.inc').write_text(methods(module))
            variants = {
                'candidate': (getter, CASES, None),
                'failed-is-retired': (getter.replace('*value = retired ? 3 : 2;', '*value = 3;'), ('retained',), 'value == 2'),
                'retired-is-success': (getter.replace('*value = retired ? 3 : 2;', '*value = retired ? 0 : 2;'), ('retired',), 'value == 3'),
                'forget-retirement': (getter.replace('bool retired = smp_load_acquire(&kbdev->pen_reset_retired);',
                    'bool retired = smp_load_acquire(&kbdev->pen_reset_retired) && false;'), ('retired',), 'value == 3'),
                'missing-acquire': (getter.replace('smp_load_acquire(&kbdev->pen_reset_retired)', 'kbdev->pen_reset_retired'), ('retired',), 'retirement_read'),
            }
            for name, (body, cases, reason) in variants.items():
                if name != 'candidate':
                    assert body != getter, 'Mutation did not modify production getter'
                (root/'g17_reset_status_method.inc').write_text(body)
                binary = root/name
                subprocess.run(['cc', '-std=gnu11', '-O0', '-g', '-Wall', '-Wextra', '-Werror',
                    '-Wno-unused-function', '-Wno-unused-variable', '-fsanitize=address,undefined',
                    '-fno-omit-frame-pointer', '-fno-pie', '-no-pie', '-DMALI_USE_CSF=0',
                    *['-DPEN_GPU_STOCK_'+n+'=1' for n in ('COUNTER_DRAIN', 'COUNTER_TERMINAL', 'CONTEXT_CLOSE',
                       'CONTEXT_DRAIN', 'PRIVILEGED_RETIRE', 'INSTRUMENTATION_STOP', 'PM_DRAIN',
                       'DEVFREQ_LIFECYCLE', 'RESET_REFS', 'RESET_STATUS')],
                    '-I'+str(root), '-I'+str(here), str(here/'g17_reset_status_test.c'), '-o', str(binary)],
                    check=True, timeout=30)
                for case in cases:
                    done = subprocess.run([str(binary), case], capture_output=True, text=True, timeout=10,
                        env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
                    if reason:
                        if done.returncode != -6 or reason not in done.stderr:
                            raise RuntimeError('Status mutation not rejected: '+name+': '+done.stderr)
                    elif done.returncode or done.stderr:
                        raise RuntimeError(case+': '+done.stderr)
                results[name] = dict(cases=cases, getter_sha256=hashlib.sha256(body.encode()).hexdigest())
    if any(hashlib.sha256(Path(p).read_bytes()).hexdigest() != digest for p, digest in inputs.items()):
        raise RuntimeError('Status test inputs changed')
    print(json.dumps(dict(results=results, inputs_sha256=inputs, actual_worker_and_debugfs_getter=True,
                         kernel_services_mocked=True, hardware_accepted=False, driver_loading_allowed=False), indent=2))


if __name__ == '__main__':
    main()
