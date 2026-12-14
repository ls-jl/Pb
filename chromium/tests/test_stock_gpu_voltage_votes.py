# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Actual stock disabled-consumer vote and public relaxation semantics."""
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


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root',type=Path,required=True)
    parser.add_argument('--work-dir',type=Path)
    args=parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    path=args.source_root/SOURCE
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=SOURCE_SHA:
        raise ValueError('Requires the pinned actual regulator core')
    text=raw.decode()
    bodies=[function(text,name) for name in ('int regulator_check_voltage(',
            'int regulator_check_consumers(', 'static int regulator_set_voltage_unlocked(')]
    with tempfile.TemporaryDirectory(prefix='pen-voltage-votes-',dir=args.work_dir) as temporary:
        root=Path(temporary)
        (root/'stock_gpu_voltage_votes.inc').write_text(text[:text.index('#include')]+'\n'.join(bodies))
        binary=root/'votes'
        subprocess.run(['cc','-std=gnu11','-Wall','-Wextra','-Werror','-O0','-g',
            '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie',
            '-I'+str(root),str(Path(__file__).with_name('stock_gpu_voltage_votes_test.c')),
            '-o',str(binary)],check=True,timeout=30)
        for case in ('normal','higher-foreign','balance-error'):
            done=subprocess.run([str(binary),case],text=True,capture_output=True,timeout=10,
                env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
            if done.returncode or done.stderr:
                raise RuntimeError(f'{case}: {done.returncode}: {done.stderr}')
    if path.read_bytes()!=raw:
        raise RuntimeError('Source changed during test')
    print(json.dumps(dict(source_sha256=SOURCE_SHA,functions_sha256=[hashlib.sha256(x.encode()).hexdigest()
        for x in bodies],disabled_vote_reproduced=True,relaxation_preserves_other_requests=True,
        hardware_balancing_accepted=False),indent=2))


if __name__=='__main__':
    main()
