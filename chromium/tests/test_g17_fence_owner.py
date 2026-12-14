# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Compile actual fence allocation/export/exit methods with kernel boundaries."""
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

PATCH = '0029-g17-pin-exported-fences-through-rcu-release.patch'
CASES = ('held', 'duplicate', 'fd-first', 'sync-failed', 'fd-failed', 'coming',
         'going', 'get-failed', 'alloc-failed', 'exit-race')


def without_includes(text):
    return '\n'.join(line for line in text.splitlines() if not line.startswith('#include')) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--work-dir', type=Path)
    parser.add_argument('--control-only', action='store_true')
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    source = args.source_root.resolve()
    if (subprocess.check_output(['git', '-C', str(source), 'rev-parse', 'HEAD'], text=True).strip() != compiler.REVISION
            or subprocess.check_output(['git', '-C', str(source), 'status', '--porcelain', '--untracked-files=no'], text=True)):
        raise ValueError('Requires clean pinned source')
    inputs = [Path(__file__), Path(__file__).with_name('g17_fence_owner_test.c'),
              PROJECT / 'chromium/scripts/compile_g17_candidate.py',
              *[PROJECT / 'chromium/driver-patches' / p for p in compiler.TARGET_PATCHES['g17-counter-terminal']],
              *[PROJECT / 'chromium/driver-overlays' / ('pen_mali_fence.' + suffix) for suffix in ('c', 'h')],
              PROJECT / 'chromium/driver-overlays/pen_mali_fence_release.S']
    if not args.control_only:
        inputs.append(PROJECT / 'chromium/driver-patches' / PATCH)
    digests = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}
    results = {}
    with tempfile.TemporaryDirectory(prefix='pen-fence-owner-', dir=args.work_dir) as tmp:
        root = Path(tmp)
        module = compiler.stage_module_inputs(source, root / 'staged', 'g17-counter-terminal')
        for name in compiler.TARGET_PATCHES['g17-counter-terminal']:
            subprocess.run(['git', 'apply', '--whitespace=error-all', str(PROJECT / 'chromium/driver-patches' / name)],
                           cwd=root / 'staged', check=True, timeout=15)
        variants = ('control',) if args.control_only else ('control', 'candidate', 'missing-pin',
                    'missing-live-gate', 'allocation-pin-leak', 'missing-exit-barrier')
        for variant in variants:
            if variant == 'candidate':
                subprocess.run(['git', 'apply', '--whitespace=error-all', str(PROJECT / 'chromium/driver-patches' / PATCH)],
                               cwd=root / 'staged', check=True, timeout=15)
            owner = '' if variant == 'control' else '\n'.join(without_includes(
                (PROJECT / 'chromium/driver-overlays' / ('pen_mali_fence.' + s)).read_text()) for s in ('h', 'c'))
            core = (module / 'mali_kbase_core_linux.c').read_text()
            methods = {
                'fence_owner': owner,
                'fence_ops': without_includes((module / 'mali_kbase_fence_ops.c').read_text()),
                'fence_factory': without_includes((module / 'mali_kbase_fence.c').read_text()),
                'fence_remove': function((module / 'mali_kbase_fence.h').read_text(), 'static inline void kbase_fence_out_remove('),
                'fence_export': function((module / 'mali_kbase_sync_file.c').read_text(), 'int kbase_sync_fence_out_create('),
                'fence_exit': function(core, 'static void __exit kbase_driver_exit('),
            }
            cases, failure = CASES, None
            if variant == 'control':
                cases, failure = ('held',), 'module_refs==1'
            mutations = {
                'missing-pin': ('fence_owner', '!try_module_get(owner)', 'false', ('held',), 'module_refs==1'),
                'missing-live-gate': ('fence_owner', '(owner && READ_ONCE(owner->state) != MODULE_STATE_LIVE)',
                                      'false', ('coming',), '!kbase_fence_out_new'),
                'allocation-pin-leak': ('fence_owner', '\t\tmodule_put(THIS_MODULE);', '\t\t/* injected leak */',
                                        ('alloc-failed',), '!atom.dma_fence.fence && !module_refs'),
                'missing-exit-barrier': ('fence_exit', '\trcu_barrier();', '\t/* injected missing join */',
                                         ('exit-race',), 'barrier_entered && !exited'),
            }
            if variant in mutations:
                key, old, new, cases, failure = mutations[variant]
                if methods[key].count(old) != 1:
                    raise ValueError('Ambiguous negative control: ' + variant)
                methods[key] = methods[key].replace(old, new, 1)
            for name, text in methods.items():
                (root / (name + '.inc')).write_text(text)
            binary = root / variant
            subprocess.run(['cc', '-std=gnu11', '-O0', '-g', '-Wall', '-Wextra', '-Werror',
                '-Wno-unused-function', '-Wno-unused-parameter', '-fsanitize=address,undefined',
                '-fno-omit-frame-pointer', '-fno-pie', '-no-pie', '-pthread',
                '-DOLD_FENCE_CONTROL=1' if variant == 'control' else '-DPEN_GPU_STOCK_FENCE_OWNER=1',
                '-I' + str(root), str(Path(__file__).with_name('g17_fence_owner_test.c')), '-o', str(binary)],
                check=True, timeout=30)
            for case in cases:
                done = subprocess.run([str(binary), case], text=True, capture_output=True, timeout=10,
                    env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
                if failure:
                    if done.returncode != -6 or failure not in done.stderr:
                        raise RuntimeError(variant + '/' + case + ': intended failure not reproduced: ' + done.stderr)
                elif done.returncode or done.stderr:
                    raise RuntimeError(case + ': ' + done.stderr)
            results[variant] = dict(cases=list(cases),
                actual_methods_sha256={k: hashlib.sha256(v.encode()).hexdigest() for k, v in methods.items()})
    if any(hashlib.sha256(Path(p).read_bytes()).hexdigest() != digest for p, digest in digests.items()):
        raise RuntimeError('Fence inputs changed')
    print(json.dumps(dict(results=results, inputs_sha256=digests,
        actual_allocation_export_ops_and_exit=True, kernel_rcu_fd_and_allocator_mocked=True,
        asm_release_is_host_adapter=True, requires_arm64_instruction_proof=True,
        hardware_accepted=False, global_reset_retirement_complete=False), indent=2))


if __name__ == '__main__':
    main()
