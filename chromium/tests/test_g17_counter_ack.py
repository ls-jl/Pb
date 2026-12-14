# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Actual counter ACK: retain DMA identity on busy, rejected write or lost MMIO."""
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

PATCH = '0027-g17-retain-counter-dma-until-disable-ack.patch'
FAULTS = ('pre-busy', 'post-busy', 'ignored', 'ghost', 'io-entry', 'io-write', 'removed')
CASES = tuple(f'{where}-{case}' for where in ('helper', 'internal', 'unrecoverable') for case in ('healthy', *FAULTS))
CASES += ('unrecoverable-empty', 'unrecoverable-partial-pre-busy', 'internal-active-reset-pre-busy')
CASES += ('ready-healthy', 'ready-pre-busy', 'ready-ghost', 'ready-io-entry')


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
    actors = [Path(__file__), Path(__file__).with_name('g17_counter_ack_test.c'),
              Path(__file__).with_name('test_g17_opp_power.py'), PROJECT/'chromium/scripts/compile_g17_candidate.py',
              source/compiler.BIFROST/'backend/gpu/mali_kbase_instr_backend.c',
              source/compiler.BIFROST/'backend/gpu/mali_kbase_instr_defs.h',
              *[PROJECT/'chromium/driver-patches'/p for p in compiler.TARGET_PATCHES['g17-counter']]]
    if not args.control_only:
        actors.append(PROJECT/'chromium/driver-patches'/PATCH)
    inputs = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in actors}
    results = {}
    with tempfile.TemporaryDirectory(prefix='pen-counter-ack-', dir=args.work_dir) as temporary:
        root = Path(temporary)
        module = compiler.stage_module_inputs(source, root/'staged', 'g17-counter')
        for name in compiler.TARGET_PATCHES['g17-counter']:
            subprocess.run(['git', 'apply', '--whitespace=error-all', str(PROJECT/'chromium/driver-patches'/name)],
                           cwd=root/'staged', check=True, timeout=10)
        for variant in (('control',) if args.control_only else (
                'control', 'candidate', 'no-post-wait', 'no-readback', 'no-ready-post-io')):
            if variant == 'candidate':
                subprocess.run(['git', 'apply', '--whitespace=error-all', str(PROJECT/'chromium/driver-patches'/PATCH)],
                               cwd=root/'staged', check=True, timeout=10)
            enum = (module/'backend/gpu/mali_kbase_instr_defs.h').read_text()
            start = enum.index('enum kbase_instr_state {'); end = enum.index('\n};', start)+3
            enum_body = enum[start:end]
            (root/'g17_counter_ack_enum.inc').write_text(enum_body)
            text = (module/'backend/gpu/mali_kbase_instr_backend.c').read_text()
            names = ('static int wait_prfcnt_ready(',
                     'static '+('void' if variant == 'control' else 'int')+' kbasep_instr_hwc_disable_hw_prfcnt(',
                     'int kbase_instr_hwcnt_disable_internal(', 'void kbase_instr_hwcnt_on_unrecoverable_error(',
                     'int kbase_instr_hwcnt_on_quiesced_error(', 'int kbase_instr_hwcnt_wait_for_dump(',
                     'void kbase_instr_hwcnt_sample_done(')
            body = text[:text.index('#include')]+'\n'.join(function(text, n) for n in names)
            if variant == 'no-post-wait':
                old = ('\tkbase_reg_write(kbdev, GPU_CONTROL_REG(PRFCNT_CONFIG), 0);\n'
                       '\terror = wait_prfcnt_ready(kbdev);\n\tif (error)\n\t\treturn error;')
                if body.count(old) != 1:
                    raise ValueError('Disable post-wait is ambiguous')
                body = body.replace(old, '\tkbase_reg_write(kbdev, GPU_CONTROL_REG(PRFCNT_CONFIG), 0);', 1)
            elif variant == 'no-readback':
                old = '\tif (config & ((1u << PRFCNT_CONFIG_AS_SHIFT) - 1u))\n\t\treturn -EIO;'
                if body.count(old) != 1:
                    raise ValueError('Disable readback is ambiguous')
                body = body.replace(old, '\t(void)config;', 1)
            elif variant == 'no-ready-post-io':
                old = '\t\terror = pen_mali_pm_io_error(kbdev);\n\t\tif (error)\n\t\t\treturn error;\n'
                if body.count(old) != 1:
                    raise ValueError('Ready post-read IO gate is ambiguous')
                body = body.replace(old, '', 1)
            (root/'g17_counter_ack_methods.inc').write_text(body)
            binary = root/variant
            subprocess.run(['cc', '-std=gnu11', '-O0', '-g', '-Wall', '-Wextra', '-Werror', '-Wno-unused-function',
                            '-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-fno-pie', '-no-pie',
                            *(['-DOLD_ACK_CONTROL=1'] if variant == 'control' else []),
                            '-I'+str(root), str(Path(__file__).with_name('g17_counter_ack_test.c')), '-o', str(binary)],
                           check=True, timeout=30)
            cases = {'control': ('helper-pre-busy', 'helper-post-busy', 'helper-ignored', 'helper-ghost'),
                     'no-post-wait': ('helper-post-busy',), 'no-readback': ('helper-ignored',),
                     'no-ready-post-io': ('ready-ghost',)}.get(variant, CASES)
            for case in cases:
                done = subprocess.run([str(binary), case], capture_output=True, text=True, timeout=8,
                                      env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
                if variant != 'candidate':
                    expected = 'd.hwcnt.kctx==&c' if variant == 'control' else '(result<0)==bad'
                    if done.returncode != -6 or expected not in done.stderr:
                        raise RuntimeError('Old counter did not reproduce premature DMA release: '+done.stderr)
                elif done.returncode or done.stderr:
                    raise RuntimeError(case+': '+done.stderr)
            results[variant] = dict(cases=list(cases), actual_methods_sha256=hashlib.sha256(body.encode()).hexdigest(),
                                    actual_enum_sha256=hashlib.sha256(enum_body.encode()).hexdigest())
    if any(hashlib.sha256(Path(p).read_bytes()).hexdigest() != h for p, h in inputs.items()):
        raise RuntimeError('Counter ACK inputs changed')
    print(json.dumps(dict(results=results, inputs_sha256=inputs, actual_ready_disable_and_callbacks=True,
                         kernel_wait_mmio_and_physical_stop_boundaries_mocked=True, hardware_accepted=False), indent=2))


if __name__ == '__main__':
    main()
