# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Run production bridge with unchanged stock alias publication/lookup/removal."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import tempfile

from test_g17_opp_power import function
from test_g17_opp_references import structure
from test_stock_regulator_disable import SOURCE, SOURCE_SHA
from test_gpu_supply_owner import HELPER, HEADERS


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
    text = original.decode()
    bodies = [structure(text, 'regulator_supply_alias'),
              'static LIST_HEAD(regulator_supply_alias_list);']
    bodies += [function(text, definition) for definition in (
        'static struct regulator_supply_alias *regulator_find_supply_alias(',
        'static void regulator_supply_alias(', 'int regulator_register_supply_alias(',
        'void regulator_unregister_supply_alias(')]
    actors = [*HELPER.glob('*.c'), *HELPER.glob('*.h'), Path(__file__),
              Path(__file__).with_name('gpu_supply_proxy_real_alias_test.c'),
              Path(__file__).with_name('gpu_supply_proxy_test.c'),
              Path(__file__).parent / 'fixtures/gpu_supply_proxy_boundary.h',
              Path(__file__).parent / 'fixtures/gpu_supply_test_boundary.h']
    hashes = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in actors}
    cases = ('normal', 'root-failed', 'register-failed', 'alias-failed', 'enable-failed',
             'disable-before', 'disable-after', 'voltage-failed', 'readback-failed',
             'held-consumer', 'idle-consumer', 'repeated', 'enumeration-failed',
             'native-registration-refs')
    with tempfile.TemporaryDirectory(prefix='pen-proxy-alias-', dir=args.work_dir) as temporary:
        root = Path(temporary)
        for name in (*HEADERS, 'kref.h', 'ktime.h', 'delay.h', 'regulator/driver.h', 'regulator/machine.h'):
            path = root / 'linux' / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('#include "gpu_supply_proxy_boundary.h"\n')
        (root / 'gpu_supply_real_alias.inc').write_text(text[:text.index('#include')] + '\n'.join(bodies))
        binary = root / 'real-alias'
        subprocess.run(['cc', '-std=gnu11', '-Wall', '-Wextra', '-Werror', '-O0', '-g',
                        '-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-fno-pie',
                        '-no-pie', '-pthread', '-I' + str(root), '-I' + str(HELPER),
                        '-I' + str(Path(__file__).parent / 'fixtures'),
                        str(Path(__file__).with_name('gpu_supply_proxy_real_alias_test.c')),
                        '-o', str(binary)], check=True, timeout=30)
        for case in cases:
            done = subprocess.run([str(binary), case], capture_output=True, text=True, timeout=10,
                                  env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',
                                           UBSAN_OPTIONS='halt_on_error=1'))
            if done.returncode or done.stderr:
                raise RuntimeError(f'{case}: exit={done.returncode}: {done.stderr}')
    if source.read_bytes() != original or any(hashlib.sha256(p.read_bytes()).hexdigest() != hashes[str(p)] for p in actors):
        raise RuntimeError('Test inputs changed')
    print(json.dumps(dict(source_sha256=SOURCE_SHA, actors_sha256=hashes,
                         extracted_sha256=[hashlib.sha256(body.encode()).hexdigest() for body in bodies],
                         passed_cases=cases, actual_alias_functions_executed=True,
                         actual_regulator_registration_executed=False,
                         stock_module_abi_accepted=False, hardware_accepted=False), indent=2))


if __name__ == '__main__':
    main()
