# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Execute actual accumulator disable through actual instr wait/abort/disable."""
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

PATCH = '0026-g17-bound-reset-counter-disable-and-drain-after-off.patch'
CASES = ('stalled', 'success', 'held-accumulator', 'already-disabled', 'no-backend', 'request-error')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--work-dir', type=Path)
    parser.add_argument('--counter-ack', action='store_true')
    args = parser.parse_args()
    source = args.source_root.resolve()
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    target = 'g17-counter' if args.counter_ack else 'g17-close'
    patch = '0027-g17-retain-counter-dma-until-disable-ack.patch' if args.counter_ack else PATCH
    if (subprocess.check_output(['git', '-C', str(source), 'rev-parse', 'HEAD'], text=True).strip() != compiler.REVISION or
            subprocess.check_output(['git', '-C', str(source), 'status', '--porcelain', '--untracked-files=no'], text=True)):
        raise ValueError('Requires clean pinned source')
    actors = [Path(__file__), Path(__file__).with_name('g17_counter_drain_test.c'),
              Path(__file__).with_name('test_g17_opp_power.py'), PROJECT/'chromium/scripts/compile_g17_candidate.py',
              source/compiler.BIFROST/'backend/gpu/mali_kbase_instr_backend.c',
              source/compiler.BIFROST/'hwcnt/mali_kbase_hwcnt.c',
              *([source/compiler.BIFROST/'backend/gpu/mali_kbase_instr_defs.h'] if args.counter_ack else []),
              *[PROJECT/'chromium/driver-patches'/p for p in (*compiler.TARGET_PATCHES[target], patch)]]
    inputs = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in actors}
    with tempfile.TemporaryDirectory(prefix='pen-counter-drain-', dir=args.work_dir) as temporary:
        root = Path(temporary)
        module = compiler.stage_module_inputs(source, root/'staged', target)
        for name in (*compiler.TARGET_PATCHES[target], patch):
            subprocess.run(['git', 'apply', '--whitespace=error-all', str(PROJECT/'chromium/driver-patches'/name)],
                           cwd=root/'staged', check=True, timeout=10)
        instr = (module/'backend/gpu/mali_kbase_instr_backend.c').read_text()
        accum = (module/'hwcnt/mali_kbase_hwcnt.c').read_text()
        enum_body = None
        if args.counter_ack:
            enum = (module/'backend/gpu/mali_kbase_instr_defs.h').read_text()
            start = enum.index('enum kbase_instr_state {'); end = enum.index('\n};', start)+3
            enum_body = enum[start:end]
            (root/'g17_counter_drain_enum.inc').write_text(enum_body)
        bodies = {
            'instr': instr[:instr.index('#include')]+'\n'.join(function(instr, n) for n in (
                'int kbase_instr_hwcnt_on_quiesced_error(', 'int kbase_instr_hwcnt_wait_for_dump(',
                'int kbase_instr_hwcnt_disable_internal(')),
            'accum': accum[:accum.index('#include')]+'\n'.join(function(accum, n) for n in (
                'bool kbase_hwcnt_context_disable_atomic(', 'static void kbasep_hwcnt_accumulator_disable(',
                'static void kbasep_hwcnt_context_disable(', 'void kbase_hwcnt_context_disable('))}
        for name, body in bodies.items():
            (root/('g17_counter_drain_'+name+'.inc')).write_text(body)
        binary = root/'drain'
        subprocess.run(['cc', '-std=gnu11', '-O0', '-g', '-Wall', '-Wextra', '-Werror',
                        '-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-fno-pie', '-no-pie', '-pthread',
                        *(['-DPEN_COUNTER_ACK_CHAIN=1'] if args.counter_ack else []),
                        '-I'+str(root), str(Path(__file__).with_name('g17_counter_drain_test.c')), '-o', str(binary)],
                       check=True, timeout=30)
        cases = (*CASES, 'ack-error') if args.counter_ack else CASES
        for case in cases:
            done = subprocess.run([str(binary), case], capture_output=True, text=True, timeout=8,
                                  env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
            if done.returncode or done.stderr:
                raise RuntimeError(case+': '+done.stderr)
    if any(hashlib.sha256(Path(p).read_bytes()).hexdigest() != h for p, h in inputs.items()):
        raise RuntimeError('Counter drain inputs changed')
    print(json.dumps(dict(cases=list(cases), inputs_sha256=inputs,
                         actual_methods_sha256={n: hashlib.sha256(b.encode()).hexdigest() for n, b in bodies.items()},
                         actual_enum_sha256=hashlib.sha256(enum_body.encode()).hexdigest() if enum_body else None,
                         actual_accumulator_and_instr_chain=True,
                         pthread_locks_waits_and_mmio_iface_boundaries=True,
                         actual_jm_watchdog_adapter_executed=False, hardware_accepted=False), indent=2))


if __name__ == '__main__':
    main()
