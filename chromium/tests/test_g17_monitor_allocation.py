# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Preserve the real stock monitor OOM reproducer before replacing its callers."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import tempfile

from test_g17_opp_power import function

SOURCE = 'drivers/soc/rockchip/rockchip_system_monitor.c'
SOURCE_SHA = '5ba1a649c9d2bf4245bed416e187b99d0e9b326bf5eccee3e9d6212cda6f4762'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--work-dir', type=Path)
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    path = args.source_root / SOURCE
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SOURCE_SHA:
        raise ValueError('Requires the pinned actual stock-monitor source')
    text = raw.decode()
    bodies = {name: function(text, name) for name in (
        'static int rockchip_system_monitor_parse_supplies(',
        'static int rockchip_monitor_set_opp(',
        'struct monitor_dev_info *\nrockchip_system_monitor_register(',
        'void rockchip_system_monitor_unregister(')}
    here = Path(__file__).parent
    harness = here / 'g17_monitor_allocation_test.c'
    with tempfile.TemporaryDirectory(prefix='pen-g17-monitor-oom-', dir=args.work_dir) as temporary:
        root = Path(temporary)
        (root/'g17_monitor_allocation.inc').write_text(text[:text.index('#include')]+'\n'.join(bodies.values()))
        binary = root / 'monitor'
        subprocess.run(['cc', '-std=gnu11', '-Wall', '-Wextra', '-Werror', '-O0', '-g',
                        '-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-fno-pie', '-no-pie',
                        '-I'+str(root), str(harness), '-o', str(binary)], check=True, timeout=30)
        rows = {}
        for case in ('normal', 'parse-oom', 'register-oom'):
            done = subprocess.run([str(binary),case], text=True, capture_output=True, timeout=10,
                env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
            if case == 'register-oom':
                if not done.returncode or 'null pointer' not in done.stderr:
                    raise RuntimeError('Actual register path did not reproduce the expected NULL access: '+done.stderr)
                rows[case] = dict(expected_null_access=True,exit_code=done.returncode)
            else:
                if done.returncode or done.stderr:
                    raise RuntimeError(f'{case}: {done.returncode}: {done.stderr}')
                if case=='parse-oom' and done.stdout.strip()!='table_reference_leaked=1':
                    raise RuntimeError('Actual parser did not reproduce its reference leak')
                rows[case] = dict(expected_control_passed=True)
    if path.read_bytes()!=raw:
        raise RuntimeError('Reference source changed during test')
    print(json.dumps(dict(source_sha256=SOURCE_SHA,functions_sha256={k:hashlib.sha256(v.encode()).hexdigest()
        for k,v in bodies.items()},harness_sha256=hashlib.sha256(harness.read_bytes()).hexdigest(),
        results=rows,monitor_fixed=False,kernel_abi_accepted=False,hardware_accepted=False),indent=2))


if __name__ == '__main__':
    main()
