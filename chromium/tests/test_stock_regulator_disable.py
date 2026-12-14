# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Actual stock regulator errors can occur before OR after reference consumption.

This is a failure witness for module-only adapter design, not a repaired driver.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import tempfile

from test_g17_opp_power import function

SOURCE = 'drivers/regulator/core.c'
SOURCE_SHA = '8bccf1a32c57b01b1766fc4dceed361ae8126fbe87230c372541ddc8f435512e'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--work-dir', type=Path)
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    source = args.source_root / SOURCE
    original = source.read_bytes()
    if hashlib.sha256(original).hexdigest() != SOURCE_SHA:
        raise ValueError('Requires the pinned non-Android stock regulator implementation')
    text = original.decode()
    bodies = [function(text, definition) for definition in (
        'static int _regulator_handle_consumer_disable(',
        'static int _regulator_do_disable(',
        'static int _regulator_disable(struct regulator *regulator)\n{',
        'int regulator_disable(')]
    extracted = text[:text.index('#include')] + '\n'.join(bodies)
    harness = Path(__file__).with_name('stock_regulator_disable_test.c')
    rows = []
    with tempfile.TemporaryDirectory(prefix='stock-regulator-', dir=args.work_dir) as temporary:
        root = Path(temporary)
        (root / 'stock_regulator_disable.inc').write_text(extracted)
        binary = root / 'disable'
        subprocess.run(['cc', '-std=gnu11', '-Wall', '-Wextra', '-Werror', '-O0', '-g',
                        '-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-fno-pie', '-no-pie',
                        '-I' + str(root), str(harness), '-o', str(binary)], check=True, timeout=30)
        for case in ('normal', 'provider-failure', 'notifier-veto', 'load-failure',
                     'balance-failure', 'supply-failure', 'shared', 'shared-load-retry'):
            done = subprocess.run([str(binary), case], text=True, capture_output=True, timeout=10,
                                  env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',
                                           UBSAN_OPTIONS='halt_on_error=1'))
            if done.returncode or done.stderr:
                raise RuntimeError(f'{case}: exit={done.returncode}: {done.stderr}')
            rows.append(json.loads(done.stdout))
    if source.read_bytes() != original:
        raise RuntimeError('Reference source changed during extraction')
    assert any(row['result'] < 0 and row['reference_consumed'] for row in rows)
    assert any(row['result'] < 0 and not row['reference_consumed'] for row in rows)
    assert any(row['retry_disabled_foreign'] for row in rows)
    print(json.dumps(dict(source_sha256=SOURCE_SHA,
                         controller_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                         harness_sha256=hashlib.sha256(harness.read_bytes()).hexdigest(),
                         functions_sha256=[hashlib.sha256(body.encode()).hexdigest() for body in bodies],
                         results=rows, retry_on_every_error_safe=False,
                         stock_module_abi_accepted=False, hardware_accepted=False), indent=2))


if __name__ == '__main__':
    main()
