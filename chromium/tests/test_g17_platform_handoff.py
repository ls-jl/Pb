# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Exercise actual patched Mali entry points and the production platform helper."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import tempfile

from test_g17_opp_power import function
from test_g17_opp_references import CORE, EXTRA

PROJECT = Path(__file__).resolve().parents[2]
PATCH = PROJECT / 'chromium/driver-patches/0012-g17-guard-stock-platform-handoff.patch'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--work-dir', type=Path)
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    source = args.source_root / CORE
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    if digest not in EXTRA[CORE]:
        raise ValueError('Not the pinned Mali core source')
    patch_digest = hashlib.sha256(PATCH.read_bytes()).hexdigest()
    here = Path(__file__).parent
    cases = ('normal', 'bad-token', 'stale-token', 'helper-missing', 'symbol-1',
             'symbol-2', 'symbol-3', 'register-failed', 'probe-failed',
             'enabled-normal', 'enabled-register-failed', 'enabled-probe-failed',
             'enabled-foreign-bound', 'restore-guard-changed')
    results = {}
    with tempfile.TemporaryDirectory(prefix='pen-g17-handoff-', dir=args.work_dir) as temporary:
        root = Path(temporary)
        path = root / CORE
        path.parent.mkdir(parents=True)
        shutil.copy2(source, path)
        subprocess.run(['git', 'apply', '--check', '--whitespace=error-all', str(PATCH)], cwd=root, check=True)
        subprocess.run(['git', 'apply', '--whitespace=error-all', str(PATCH)], cwd=root, check=True)
        text = path.read_text()
        target_start = text.index('#ifdef PEN_GPU_STOCK_PLATFORM_HANDOFF\n#include "pen_gpu_platform.h"')
        target_end = text.index('\n#endif', target_start)
        target_block = text[target_start:target_end+len('\n#endif')]
        start = text.index('#ifdef PEN_GPU_STOCK_PLATFORM_HANDOFF\nstatic char pen_platform_trial')
        end = text.index('\n#endif', start)
        block = text[start:end+len('\n#endif')]
        functions = '\n'.join(function(text, name) for name in (
            'static int __init kbase_driver_init(', 'static void __exit kbase_driver_exit('))
        old = source.read_text()
        control = '\n'.join(function(old, name) for name in (
            'static int __init kbase_driver_init(', 'static void __exit kbase_driver_exit('))
        for name in ('device.h', 'dma-mapping.h', 'err.h', 'errno.h', 'ioport.h', 'kernel.h', 'kobject.h',
                     'module.h', 'of.h', 'of_platform.h', 'platform_device.h', 'sched.h', 'slab.h', 'string.h'):
            stub = root / 'linux' / name
            stub.parent.mkdir(exist_ok=True)
            stub.write_text('#include "gpu_platform_boundary.h"\n')
        # Legacy functions are also run, but only as the failed-probe control.
        # Keep the new helpers available for the common harness's other branches.
        for variant, bodies, scenarios in (
                ('control', control, ('legacy-probe-failed',)), ('patched', functions, cases)):
            renamed = bodies.replace('kbase_driver_init', 'actual_driver_init').replace('kbase_driver_exit', 'actual_driver_exit')
            include = old[:old.index('#include')] + target_block + '\n' + block + '\n' + renamed + '\n'
            include += '#define kbase_driver_init actual_driver_init\n#define kbase_driver_exit actual_driver_exit\n'
            (root / 'g17_platform_handoff.inc').write_text(include)
            binary = root / variant
            subprocess.run(['cc', '-std=gnu11', '-O0', '-g', '-Wall', '-Wextra', '-Werror',
                            '-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-fno-pie', '-no-pie',
                            '-pthread', '-I'+str(root), '-I'+str(here/'fixtures'),
                            '-I'+str(PROJECT/'chromium/kernel-compat'),
                            str(here/'g17_platform_handoff_test.c'), '-o', str(binary)], check=True, timeout=30)
            for case in scenarios:
                done = subprocess.run([str(binary), case], text=True, capture_output=True, timeout=10,
                    env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
                if done.returncode or done.stderr:
                    raise RuntimeError(f'{variant}/{case}: {done.returncode}: {done.stderr}')
            results[variant] = list(scenarios)
    if hashlib.sha256(source.read_bytes()).hexdigest() != digest or hashlib.sha256(PATCH.read_bytes()).hexdigest() != patch_digest:
        raise RuntimeError('Inputs changed during test')
    print(json.dumps(dict(source_sha256=digest, patch_sha256=patch_digest, results=results,
        kernel_abi_accepted=False, hardware_accepted=False, power_lifecycle_accepted=False), indent=2))


if __name__ == '__main__':
    main()
