# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Execute the actual independent devfreq owner with kernel services mocked."""
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
OWNER = HERE.parent / 'kernel-compat'
CASES = ('normal', 'descending', 'sync-remove', 'concurrent', 'duplicate', 'wrong-owner', 'optional-frequency',
         'queue-fail', 'allocation-1', 'allocation-2', 'module-going', 'invalid-exit', 'invalid-table',
         'invalid-count', 'invalid-order', 'invalid-target', 'add-error-early', 'add-error-late', 'add-error-sync', 'remove-error',
         'owned-normal', 'owned-foreign', 'owned-error', 'owned-remove-error')


def run_tests():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    actors = [Path(__file__), HERE / 'gpu_devfreq_owner_test.c', HERE / 'fixtures/gpu_devfreq_boundary.h',
              *[OWNER / name for name in ('pen_gpu_devfreq.c', 'pen_gpu_devfreq.h', 'pen_gpu_devfreq_release.S')]]
    inputs = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in actors}
    original = (OWNER / 'pen_gpu_devfreq.c').read_text()
    results = {}
    with tempfile.TemporaryDirectory(prefix='pen-devfreq-owner-') as tmp:
        root = Path(tmp)
        (root / 'tests').mkdir(); (root / 'kernel-compat').mkdir(); (root / 'linux').mkdir()
        shutil.copy2(HERE / 'gpu_devfreq_owner_test.c', root / 'tests/gpu_devfreq_owner_test.c')
        shutil.copy2(OWNER / 'pen_gpu_devfreq.h', root / 'kernel-compat/pen_gpu_devfreq.h')
        for name in ('module.h', 'slab.h', 'mutex.h', 'spinlock.h', 'refcount.h', 'rcupdate.h',
                     'workqueue.h', 'devfreq.h', 'device.h', 'err.h'):
            (root / 'linux' / name).write_text('#include "gpu_devfreq_boundary.h"\n')
        (root / 'linux/errno.h').write_text('#include_next <linux/errno.h>\n')
        for variant in ('candidate', 'borrow-data', 'skip-close', 'drop-unknown-core', 'remove-before-close',
                        'skip-owned-put', 'false-owned-ack', 'steal-reference'):
            body = original
            cases = CASES
            expected = None
            if variant == 'borrow-data':
                token = '"simple_ondemand", &owner->data)'
                assert body.count(token) == 1
                body = body.replace(token, '"simple_ondemand", (void *)data)', 1)
                cases = ('normal',); expected = 'df->data!=&data'
            elif variant == 'skip-close':
                token = '\towner->attached = false;\n\towner->target = NULL;\n\towner->status = NULL;\n\towner->frequency = NULL;'
                assert body.count(token) == 1
                body = body.replace(token, '\t(void)owner;', 1)
                cases = ('normal',); expected = 'frequency,0)==-ENODEV'
            elif variant == 'drop-unknown-core':
                token = '\t\tpen_devfreq_put(owner); /* Client is detached;'
                assert body.count(token) == 1
                body = body.replace(token, '\t\tpen_devfreq_put(owner);\n' + token, 1)
                cases = ('add-error-early',); expected = '!rcu_work && !retire_work'
            elif variant == 'remove-before-close':
                token = '\towner->closing = true;'
                assert body.count(token) == 1
                body = body.replace(token, '\terror = devfreq_remove_device(devfreq);\n' + token, 1)
                # ERRORCHECK mutexes turn the real reentrant deadlock into a deterministic assertion.
                cases = ('normal',); expected = '!pthread_mutex_lock'
            elif variant == 'skip-owned-put':
                token = '\t\terror = devfreq_resume_device(devfreq);'; assert body.count(token) == 1
                body = body.replace(token, '\t\terror = 0;', 1)
                cases = ('owned-normal',); expected = 'core_resume_calls==1'
            elif variant == 'false-owned-ack':
                token = '\t\t*returned = true;'; assert body.count(token) == 1
                body = body.replace(token, '\t\t(void)returned;', 1)
                cases = ('owned-normal',); expected = '&& returned'
            elif variant == 'steal-reference':
                token = '\tif (return_suspend) {'; assert body.count(token) == 1
                body = body.replace(token, '\tif (true) {\n\t\t(void)return_suspend;', 1)
                cases = ('normal',); expected = 'core_suspend_count>0'
            (root / 'kernel-compat/pen_gpu_devfreq.c').write_text(body)
            binary = root / variant
            subprocess.run(['cc', '-std=gnu11', '-O0', '-g', '-Wall', '-Wextra', '-Werror',
                '-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-fno-pie', '-no-pie', '-pthread',
                '-I' + str(root), '-I' + str(HERE / 'fixtures'),
                str(root / 'tests/gpu_devfreq_owner_test.c'), '-o', str(binary)], check=True, timeout=30)
            for case in cases:
                done = subprocess.run([str(binary), case], text=True, capture_output=True, timeout=5,
                    env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',
                             UBSAN_OPTIONS='halt_on_error=1'))
                if expected:
                    if done.returncode != -6 or expected not in done.stderr:
                        raise RuntimeError(variant + '/' + case + ': ' + done.stderr)
                elif done.returncode or done.stderr:
                    raise RuntimeError(case + ': ' + done.stderr)
            results[variant] = list(cases)
    if any(hashlib.sha256(Path(p).read_bytes()).hexdigest() != h for p, h in inputs.items()):
        raise RuntimeError('Owner/fixture changed during test')
    return dict(results=results, inputs_sha256=inputs, actual_owner_implementation=True,
                kernel_devfreq_workqueue_rcu_services_mocked=True,
                ambiguous_early_failure_intentionally_retained=True, hardware_accepted=False)


class OwnerTests(unittest.TestCase):
    def test_owner_lifetime(self):
        run_tests()


if __name__ == '__main__':
    import sys
    if sys.argv[1:] == ['--receipt']:
        print(json.dumps(run_tests(), indent=2))
    else:
        unittest.main()
