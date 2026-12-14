# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Actual counter-work ownership and final-signaller join with pthread boundaries."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import tempfile

PROJECT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).parent
CASES = ('normal', 'repeat', 'timeout', 'fatal', 'queue-refused', 'no-start', 'no-lease', 'signaller-race')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work-dir', type=Path)
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    actors = [Path(__file__), HERE/'mali_counter_test.c', HERE/'fixtures/mali_counter_boundary.h',
              PROJECT/'chromium/driver-overlays/pen_mali_counter.c', PROJECT/'chromium/driver-overlays/pen_mali_counter.h']
    inputs = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in actors}
    body = actors[-2].read_text()
    results = {}
    with tempfile.TemporaryDirectory(prefix='pen-counter-owner-', dir=args.work_dir) as temporary:
        root = Path(temporary)
        for name in ('mali_kbase.h', 'linux/completion.h', 'linux/jiffies.h', 'hwcnt/mali_kbase_hwcnt_context.h'):
            path = root/name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('#include "mali_counter_boundary.h"\n')
        for variant in ('no-signaller-join', 'candidate'):
            old = '\tflush_work(&kbdev->hwaccess.backend.pen_counter_work);'
            if body.count(old) != 1:
                raise ValueError('Cannot uniquely identify counter signaller join')
            text = body.replace(old, '', 1) if variant == 'no-signaller-join' else body
            (root/'pen_mali_counter_methods.inc').write_text(text)
            binary = root/variant
            subprocess.run(['cc', '-std=gnu11', '-O0', '-g', '-Wall', '-Wextra', '-Werror',
                            '-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-fno-pie', '-no-pie', '-pthread',
                            '-I'+str(root), '-I'+str(HERE/'fixtures'), '-I'+str(PROJECT/'chromium/driver-overlays'),
                            str(HERE/'mali_counter_test.c'), '-o', str(binary)], check=True, timeout=30)
            cases = ('signaller-race',) if variant == 'no-signaller-join' else CASES
            for case in cases:
                done = subprocess.run([str(binary), case], capture_output=True, text=True, timeout=10,
                                      env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
                if variant == 'no-signaller-join':
                    if done.returncode != -6 or 'owner_returned_before_signaller_join' not in done.stderr:
                        raise RuntimeError('Missing join control did not reproduce early ownership return: '+done.stderr)
                elif done.returncode or done.stderr:
                    raise RuntimeError(case+': '+done.stderr)
            results[variant] = dict(cases=list(cases), actual_counter_source_sha256=hashlib.sha256(text.encode()).hexdigest())
    if any(hashlib.sha256(Path(p).read_bytes()).hexdigest() != h for p, h in inputs.items()):
        raise RuntimeError('Counter ownership inputs changed')
    print(json.dumps(dict(results=results, inputs_sha256=inputs, actual_counter_implementation=True,
                         kernel_workqueue_completion_pm_and_hwcnt_boundaries_mocked=True, hardware_accepted=False), indent=2))


if __name__ == '__main__':
    main()
