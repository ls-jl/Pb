# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Execute actual Mali devfreq init/unwind/term with the independent owner."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import tempfile
from test_g17_reset_lifetime import PROJECT, compiler
from test_g17_opp_power import function

PATCH = '0035-g17-detach-devfreq-through-independent-profile-owner.patch'
COMMON = ('normal', 'queued', 'sync-remove', 'no-clock', 'opp-error', 'mask-error',
          'allocation-1', 'allocation-2', 'allocation-3', 'allocation-4', 'module-going',
          'work-error', 'notifier-error', 'add-error-early', 'add-error-late', 'add-error-sync', 'remove-error')
THERMAL = ('model', 'model-fallback', 'cooling-error', 'model-cooling-error', 'ipa-error')


def methods(module, owned):
    text = (module / 'backend/gpu/mali_kbase_devfreq.c').read_text()
    names = ('static int kbase_devfreq_init_freq_table(', 'static void kbase_devfreq_term_freq_table(',
             'static void kbase_devfreq_term_core_mask_table(', 'static void kbase_devfreq_exit(',
             'static void kbase_devfreq_suspend_resume_worker(', 'void kbase_devfreq_enqueue_work(',
             'static int kbase_devfreq_work_init(', 'static void kbase_devfreq_work_term(',
             'int kbase_devfreq_init(', 'void kbase_devfreq_term(')
    if owned:
        names = names[:4] + ('static int kbase_devfreq_remove(',) + names[4:]
    return '\n'.join(function(text, name) for name in names)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--control-only', action='store_true')
    parser.add_argument('--refs', action='store_true')
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    source = args.source_root.resolve()
    if (subprocess.check_output(['git', '-C', str(source), 'rev-parse', 'HEAD'], text=True).strip()
            != compiler.REVISION or subprocess.check_output(
                ['git', '-C', str(source), 'status', '--porcelain', '--untracked-files=no'], text=True)):
        raise ValueError('Requires clean pinned source')
    here = Path(__file__).parent
    helper = PROJECT / 'chromium/kernel-compat'
    actors = [Path(__file__), here / 'g17_devfreq_client_test.c', here / 'fixtures/gpu_devfreq_boundary.h',
              here / 'test_g17_opp_power.py', here / 'test_g17_reset_lifetime.py',
              PROJECT / 'chromium/scripts/compile_g17_candidate.py',
              *[helper / n for n in ('pen_gpu_devfreq.c', 'pen_gpu_devfreq.h')],
              source / compiler.BIFROST / 'backend/gpu/mali_kbase_devfreq.c',
              *[PROJECT / 'chromium/driver-patches' / p for p in compiler.TARGET_PATCHES['g17-devfreq-publication']]]
    if not args.control_only:
        actors.append(PROJECT / 'chromium/driver-patches' / PATCH)
        if args.refs:
            actors.append(PROJECT / 'chromium/driver-patches/0036-g17-seal-devfreq-work-and-return-owned-suspend.patch')
    inputs = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in actors}
    results = {}
    with tempfile.TemporaryDirectory(prefix='pen-devfreq-client-') as tmp:
        root = Path(tmp)
        module = compiler.stage_module_inputs(source, root / 'staged', 'g17-devfreq-publication')
        for patch in compiler.TARGET_PATCHES['g17-devfreq-publication']:
            subprocess.run(['git', 'apply', '--whitespace=error-all', str(PROJECT / 'chromium/driver-patches' / patch)],
                           cwd=root / 'staged', check=True, timeout=15)
        (root / 'tests').mkdir(); (root / 'kernel-compat').mkdir(); (root / 'linux').mkdir()
        shutil.copy2(here / 'g17_devfreq_client_test.c', root / 'tests/g17_devfreq_client_test.c')
        for name in ('pen_gpu_devfreq.c', 'pen_gpu_devfreq.h'):
            shutil.copy2(helper / name, root / 'kernel-compat' / name)
        for name in ('module.h', 'slab.h', 'mutex.h', 'spinlock.h', 'refcount.h', 'rcupdate.h',
                     'workqueue.h', 'devfreq.h', 'device.h', 'err.h'):
            (root / 'linux' / name).write_text('#include "gpu_devfreq_boundary.h"\n')
        (root / 'linux/errno.h').write_text('#include_next <linux/errno.h>\n')
        variants = ('control',) if args.control_only else ('control', 'candidate', 'legacy-add',
            'legacy-exit', 'legacy-error-table-owner', 'skip-normal-table-free', 'detach-before-work', 'stale-child')
        for variant in variants:
            if variant == 'candidate':
                subprocess.run(['git', 'apply', '--whitespace=error-all', str(PROJECT / 'chromium/driver-patches' / PATCH)],
                               cwd=root / 'staged', check=True, timeout=15)
                if args.refs:
                    subprocess.run(['git', 'apply', '--whitespace=error-all',
                        str(PROJECT / 'chromium/driver-patches/0036-g17-seal-devfreq-work-and-return-owned-suspend.patch')],
                        cwd=root / 'staged', check=True, timeout=15)
            body = methods(module, variant != 'control')
            selected = None
            reason = None
            if variant == 'legacy-add':
                token = 'pen_gpu_devfreq_add(kbdev->dev, dp, &ondemand_data)'
                assert body.count(token) == 1
                body = body.replace(token, 'devfreq_add_device(kbdev->dev, dp, "simple_ondemand", &ondemand_data)', 1)
                selected = ('normal',); reason = 'registered.profile!=&d->devfreq_profile'
            elif variant == 'legacy-exit':
                token = '\tdp->exit = NULL;'; assert body.count(token) == 1
                body = body.replace(token, '\tdp->exit = kbase_devfreq_exit;', 1)
                selected = ('normal',); reason = 'result==expected'
            elif variant == 'legacy-error-table-owner':
                token = '\tfree_devfreq_freq_table = false;'; assert body.count(token) == 1
                body = body.replace(token, token + '\n#endif\n\tfree_devfreq_freq_table = false;\n#if 1', 1)
                selected = ('work-error',); reason = '!d->devfreq_profile.freq_table'
            elif variant == 'skip-normal-table-free':
                original = function(body, 'void kbase_devfreq_term(')
                token = '\tkbase_devfreq_term_freq_table(kbdev);'; assert original.count(token) == 1
                body = body.replace(original, original.replace(token, '', 1), 1)
                selected = ('normal',); reason = '!d->devfreq_profile.freq_table'
            elif variant == 'detach-before-work':
                original = function(body, 'void kbase_devfreq_term(')
                a = '\tkbase_devfreq_work_term(kbdev);'; b = '\terr = kbase_devfreq_remove(kbdev);'
                assert original.count(a) == original.count(b) == 1
                # Swap through an explicit temporary token, not chained replacement of identical text.
                altered = original.replace(a, '\t/* swap */', 1).replace(b, a, 1).replace('\t/* swap */', b, 1)
                body = body.replace(original, altered, 1)
                selected = ('normal',); reason = '!client_queue.live'
            elif variant == 'stale-child':
                token = '\tdev_set_drvdata(&kbdev->devfreq->dev, NULL);'; assert body.count(token) == 1
                body = body.replace(token, '', 1)
                selected = ('normal',); reason = '!registered.dev.data'
            (root / 'devfreq_client_methods.inc').write_text(body)
            results[variant] = {'actual_methods_sha256': hashlib.sha256(body.encode()).hexdigest()}
            for thermal in ((1,) if selected or variant == 'control' else (0, 1)):
                binary = root / (variant + '-' + str(thermal))
                subprocess.run(['cc', '-std=gnu11', '-O0', '-g', '-Wall', '-Wextra', '-Werror',
                    '-Wno-unused-function', '-Wno-unused-variable', '-Wno-unused-parameter',
                    '-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-fno-pie', '-no-pie', '-pthread',
                    '-DPEN_GPU_STOCK_OWNED_THERMAL=1', '-DCONFIG_DEVFREQ_THERMAL=' + str(thermal),
                    *(['-DLEGACY_CLIENT_CONTROL=1'] if variant == 'control' else ['-DPEN_GPU_STOCK_DEVFREQ_OWNER=1']),
                    *(['-DPEN_GPU_STOCK_DEVFREQ_REFS=1'] if args.refs and variant != 'control' else []),
                    '-I' + str(root), '-I' + str(here / 'fixtures'),
                    str(root / 'tests/g17_devfreq_client_test.c'), '-o', str(binary)], check=True, timeout=30)
                cases = ('legacy-late',) if variant == 'control' else (selected or (COMMON +
                    (('owned-normal','owned-foreign','owned-suspend-error','owned-resume-error') if args.refs else ()) +
                    (THERMAL if thermal else ())))
                for case in cases:
                    done = subprocess.run([str(binary), case], text=True, capture_output=True, timeout=8,
                        env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
                    expected = 'heap-use-after-free' if variant == 'control' else reason
                    if expected:
                        if done.returncode != -6 or expected not in done.stderr:
                            raise RuntimeError(variant + '/' + case + ': ' + done.stderr)
                    elif done.returncode or done.stderr:
                        raise RuntimeError(variant + '/' + case + ': ' + done.stderr)
                results[variant]['thermal-' + str(thermal)] = list(cases)
    assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest() == h for p, h in inputs.items())
    print(json.dumps(dict(results=results, inputs_sha256=inputs, actual_mali_init_table_work_and_term=True,
        independent_owner_executed=True, kernel_opp_cooling_notifier_work_rcu_mocked=True,
        fatal_devfreq_and_global_reset_retirement_pending=True, hardware_accepted=False), indent=2))


if __name__ == '__main__':
    main()
