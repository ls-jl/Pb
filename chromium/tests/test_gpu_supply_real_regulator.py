# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Joint production supply owner and pinned real Linux enable/disable functions."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import tempfile

from test_g17_opp_power import function
from test_stock_regulator_disable import SOURCE, SOURCE_SHA
from test_gpu_supply_owner import HEADERS, HELPER


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--work-dir', type=Path)
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    source = args.source_root / SOURCE
    original = source.read_bytes()
    if hashlib.sha256(original).hexdigest() != SOURCE_SHA:
        raise ValueError('Requires the pinned non-Android regulator source')
    actors = [HELPER / 'pen_gpu_supply.c', HELPER / 'pen_gpu_supply.h', Path(__file__),
              Path(__file__).with_name('gpu_supply_real_regulator_test.c'),
              Path(__file__).parent / 'fixtures/gpu_supply_test_boundary.h']
    hashes = {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in actors}
    text = original.decode()
    bodies = [function(text, definition) for definition in (
        'static int _regulator_handle_consumer_disable(', 'static int _regulator_do_disable(',
        'static int _regulator_disable(struct regulator *regulator)\n{', 'int regulator_disable(',
        'static int _regulator_handle_consumer_enable(',
        'static int _regulator_enable(struct regulator *regulator)\n{', 'int regulator_enable(')]
    extracted = text[:text.index('#include')] + '\n'.join(bodies)
    rows = []
    with tempfile.TemporaryDirectory(prefix='pen-supply-real-', dir=args.work_dir) as temporary:
        root = Path(temporary)
        for name in HEADERS:
            path = root / 'linux' / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('#include "gpu_supply_test_boundary.h"\n')
        (root / 'gpu_supply_real_regulator.inc').write_text(extracted)
        binary = root / 'owner-real-regulator'
        subprocess.run(['cc', '-std=gnu11', '-Wall', '-Wextra', '-Werror', '-O0', '-g',
                        '-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-fno-pie', '-no-pie',
                        '-pthread', '-I' + str(root), '-I' + str(HELPER),
                        '-I' + str(Path(__file__).parent / 'fixtures'), str(actors[3]),
                        '-o', str(binary)], check=True, timeout=30)
        for case in ('normal', 'shared-normal', 'provider-failure', 'notifier-veto', 'load-failure',
                     'balance-failure', 'supply-failure', 'shared-load-failure',
                     'enable-provider-failure', 'enable-rollback-failure'):
            done = subprocess.run([str(binary), case], text=True, capture_output=True, timeout=10,
                                  env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',
                                           UBSAN_OPTIONS='halt_on_error=1'))
            if done.returncode or done.stderr:
                raise RuntimeError(f'{case}: exit={done.returncode}: {done.stderr}')
            rows.append(json.loads(done.stdout) if done.stdout else dict(scenario=case, retained=False))
    if source.read_bytes() != original or any(hashlib.sha256(path.read_bytes()).hexdigest() != hashes[str(path)] for path in actors):
        raise RuntimeError('Test inputs changed')
    print(json.dumps(dict(source_sha256=SOURCE_SHA, actors_sha256=hashes,
                         functions_sha256=[hashlib.sha256(body.encode()).hexdigest() for body in bodies],
                         results=rows, failed_returns_retained_without_retry=True,
                         provider_alias_integration_accepted=False,
                         stock_module_abi_accepted=False, hardware_accepted=False), indent=2))


if __name__ == '__main__':
    main()
