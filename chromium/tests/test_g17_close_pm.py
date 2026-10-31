"""Execute actual context close/PM bodies against suspend and fatal transitions."""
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

PATCH = '0025-g17-balance-context-close-after-fatal-quiescence.patch'
CASES = ('normal', 'nested', 'resume', 'fatal', 'fatal-nested', 'fatal-suspended',
         'unproven', 'undrained', 'fail-during-suspend', 'failed-power', 'fatal-mixed')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--work-dir', type=Path)
    parser.add_argument('--control-only', action='store_true')
    args = parser.parse_args()
    source = args.source_root.resolve()
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    if (subprocess.check_output(['git', '-C', str(source), 'rev-parse', 'HEAD'], text=True).strip() != compiler.REVISION or
            subprocess.check_output(['git', '-C', str(source), 'status', '--porcelain', '--untracked-files=no'], text=True)):
        raise ValueError('Requires clean pinned source')
    actors = [Path(__file__), Path(__file__).with_name('g17_close_pm_test.c'),
              Path(__file__).with_name('test_g17_opp_power.py'), PROJECT/'chromium/scripts/compile_g17_candidate.py',
              source/compiler.BIFROST/'mali_kbase_pm.c',
              source/compiler.BIFROST/'context/backend/mali_kbase_context_jm.c',
              *[PROJECT/'chromium/driver-patches'/p for p in compiler.TARGET_PATCHES['g17-cancel']]]
    if not args.control_only:
        actors.append(PROJECT/'chromium/driver-patches'/PATCH)
    inputs = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in actors}
    results = {}
    with tempfile.TemporaryDirectory(prefix='pen-close-pm-', dir=args.work_dir) as temporary:
        root = Path(temporary)
        module = compiler.stage_module_inputs(source, root/'staged', 'g17-cancel')
        for name in compiler.TARGET_PATCHES['g17-cancel']:
            subprocess.run(['git', 'apply', '--whitespace=error-all', str(PROJECT/'chromium/driver-patches'/name)],
                           cwd=root/'staged', check=True, timeout=10)
        variants = ('control',) if args.control_only else (
            'control', 'candidate', 'no-quiescence', 'wrong-token', 'missing-clock-idle')
        for variant in variants:
            if variant == 'candidate':
                subprocess.run(['git', 'apply', '--whitespace=error-all', str(PROJECT/'chromium/driver-patches'/PATCH)],
                               cwd=root/'staged', check=True, timeout=10)
            pm = (module/'mali_kbase_pm.c').read_text()
            ctx = (module/'context/backend/mali_kbase_context_jm.c').read_text()
            names = ['static int kbase_pm_context_active_acquire(',
                     'int kbase_pm_context_active_handle_suspend(',
                     'int kbase_pm_context_active_handle_suspend_checked(',
                     'void kbase_pm_context_idle(']
            if variant != 'control':
                names += ['static bool kbase_pm_teardown_quiesced(',
                          'bool kbase_pm_context_active_for_teardown(',
                          'void kbase_pm_context_idle_for_teardown(']
            body = pm[:pm.index('#include')] + '\n'.join(function(pm, n) for n in names)
            body += '\n' + function(ctx, 'void kbase_destroy_context(')
            if variant == 'no-quiescence':
                old = 'kbdev->hwaccess.backend.pen_reset_quiesced && '
                if body.count(old) != 1:
                    raise ValueError('Physical drain guard is ambiguous')
                body = body.replace(old, '', 1)
            elif variant == 'wrong-token':
                old = 'kbase_pm_context_idle_for_teardown(kbdev, logical_pm)'
                if body.count(old) != 1:
                    raise ValueError('Close PM token is ambiguous')
                body = body.replace(old, 'kbase_pm_context_idle_for_teardown(kbdev, !logical_pm)', 1)
            elif variant == 'missing-clock-idle':
                old = function(pm, 'void kbase_pm_context_idle_for_teardown(')
                new = old.replace('\t\tkbase_clk_rate_trace_manager_gpu_idle(kbdev);\n', '', 1)
                if new == old:
                    raise ValueError('Logical idle notification is missing')
                body = body.replace(old, new, 1)
            (root/'g17_close_pm_methods.inc').write_text(body)
            binary = root/variant
            subprocess.run(['cc', '-std=gnu11', '-O0', '-g', '-Wall', '-Wextra', '-Werror',
                            '-Wno-unused-function', '-fsanitize=address,undefined', '-fno-omit-frame-pointer',
                            '-fno-pie', '-no-pie', '-DPEN_GPU_STOCK_CONTEXT_CANCEL=1',
                            *(['-DPEN_GPU_STOCK_CONTEXT_CLOSE=1'] if variant != 'control' else []),
                            '-I'+str(root), str(Path(__file__).with_name('g17_close_pm_test.c')), '-o', str(binary)],
                           check=True, timeout=30)
            cases = {'control': ('fatal', 'fatal-suspended'), 'no-quiescence': ('undrained',),
                     'wrong-token': ('fatal',), 'missing-clock-idle': ('fatal-mixed',)}.get(variant, CASES)
            for case in cases:
                done = subprocess.run([str(binary), case], capture_output=True, text=True, timeout=8,
                                      env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
                if variant != 'candidate':
                    expected = ('!idles' if case == 'fatal' else 'close_wait_made_no_progress') if variant == 'control' else {
                        'no-quiescence': 'waits==2', 'wrong-token': '!idles', 'missing-clock-idle': 'trace_idle=='}[variant]
                    if done.returncode != -6 or expected not in done.stderr:
                        raise RuntimeError('Old close did not reproduce '+case+': '+done.stderr)
                elif done.returncode or done.stderr:
                    raise RuntimeError(case+': '+done.stderr)
            results[variant] = dict(cases=list(cases), actual_methods_sha256=hashlib.sha256(body.encode()).hexdigest())
    if any(hashlib.sha256(Path(p).read_bytes()).hexdigest() != h for p, h in inputs.items()):
        raise RuntimeError('Close inputs changed')
    print(json.dumps(dict(results=results, inputs_sha256=inputs, whole_actual_context_close=True,
                         pm_hw_wait_and_teardown_boundaries_mocked=True, hardware_accepted=False), indent=2))


if __name__ == '__main__':
    main()
