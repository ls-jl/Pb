# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Actual reset worker: bounded counter wait, physical stop, abort and real join."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import tempfile
from test_g17_reset_lifetime import PROJECT, compiler, reset_methods
from test_g17_opp_power import function

PATCH = '0026-g17-bound-reset-counter-disable-and-drain-after-off.patch'
CASES = tuple(f'{where}-{stop}-{abort}-{join}' for where in ('counter', 'queue', 'power', 'reset')
              for stop in ('ok', 'on') for abort in ('abortok', 'abortfail') for join in ('joinok', 'joinfail'))
CASES += tuple(f'{where}-ok-abortok-joinok-{error}' for where in ('counter', 'queue', 'power', 'reset')
               for error in ('ctxfail', 'ringfail')) + ('healthy', 'suspended', 'override')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--work-dir', type=Path)
    parser.add_argument('--counter-terminal',action='store_true')
    args = parser.parse_args()
    source = args.source_root.resolve()
    target='g17-counter-ack' if args.counter_terminal else 'g17-close'
    patch='0028-g17-return-failed-counter-disable-without-restarting.patch' if args.counter_terminal else PATCH
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    if (subprocess.check_output(['git', '-C', str(source), 'rev-parse', 'HEAD'], text=True).strip() != compiler.REVISION or
            subprocess.check_output(['git', '-C', str(source), 'status', '--porcelain', '--untracked-files=no'], text=True)):
        raise ValueError('Requires clean pinned source')
    actors = [Path(__file__), Path(__file__).with_name('g17_counter_worker_test.c'),
              Path(__file__).with_name('g17_reset_lifetime_test.c'), Path(__file__).with_name('test_g17_reset_lifetime.py'),
              Path(__file__).with_name('test_g17_opp_power.py'), PROJECT/'chromium/scripts/compile_g17_candidate.py',
              source/compiler.BIFROST/'backend/gpu/mali_kbase_jm_hw.c',
              source/compiler.BIFROST/'backend/gpu/mali_kbase_jm_rb.c',
              *[PROJECT/'chromium/driver-patches'/p for p in (*compiler.TARGET_PATCHES[target], patch)]]
    inputs = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in actors}
    results = {}
    with tempfile.TemporaryDirectory(prefix='pen-counter-worker-', dir=args.work_dir) as temporary:
        root = Path(temporary)
        module = compiler.stage_module_inputs(source, root/'staged', target)
        for name in compiler.TARGET_PATCHES[target]:
            subprocess.run(['git', 'apply', '--whitespace=error-all', str(PROJECT/'chromium/driver-patches'/name)],
                           cwd=root/'staged', check=True, timeout=10)
        for variant in ('control', 'candidate'):
            if variant == 'candidate':
                subprocess.run(['git', 'apply', '--whitespace=error-all', str(PROJECT/'chromium/driver-patches'/patch)],
                               cwd=root/'staged', check=True, timeout=10)
            text = (module/'backend/gpu/mali_kbase_jm_hw.c').read_text()
            body = function(text, 'static void kbasep_reset_quiesce(')+'\n'+reset_methods(module, include_failure=True)
            (root/'g17_reset_methods.inc').write_text(body)
            binary = root/variant
            subprocess.run(['cc', '-std=gnu11', '-O0', '-g', '-Wall', '-Wextra', '-Werror', '-Wno-unused-function',
                            '-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-fno-pie', '-no-pie',
                            '-DPEN_GPU_STOCK_CONTEXT_CLOSE=1',
                            *(['-DPEN_GPU_STOCK_COUNTER_DRAIN=1'] if variant == 'candidate' or args.counter_terminal else []),
                            *(['-DPEN_RESET_TERMINAL_TEST=1'] if args.counter_terminal else []),
                            *(['-DPEN_GPU_STOCK_COUNTER_TERMINAL=1'] if args.counter_terminal and variant=='candidate' else []),
                            '-I'+str(root), str(Path(__file__).with_name('g17_counter_worker_test.c')), '-o', str(binary)],
                           check=True, timeout=30)
            cases = ('counter-ok-abortok-joinok',) if variant == 'control' else CASES
            if args.counter_terminal and variant=='candidate':
                cases+=tuple(f'{where}-ok-abortok-joinok-returnfail' for where in ('counter','queue','power','reset'))
            for case in cases:
                done = subprocess.run([str(binary), case], capture_output=True, text=True, timeout=8,
                                      env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
                if variant == 'control':
                    reason='counter_returns==' if args.counter_terminal else 'synchronous_counter_stall'
                    if done.returncode != -6 or reason not in done.stderr:
                        raise RuntimeError('Old worker did not reproduce its expected ownership boundary: '+done.stderr)
                elif done.returncode or done.stderr:
                    raise RuntimeError(case+': '+done.stderr)
            results[variant] = dict(cases=list(cases), actual_methods_sha256=hashlib.sha256(body.encode()).hexdigest())
    if any(hashlib.sha256(Path(p).read_bytes()).hexdigest() != h for p, h in inputs.items()):
        raise RuntimeError('Worker inputs changed')
    print(json.dumps(dict(results=results, inputs_sha256=inputs, actual_reset_worker=True,
                         physical_pm_counter_context_and_ring_boundaries_mocked=True, hardware_accepted=False), indent=2))


if __name__ == '__main__':
    main()
