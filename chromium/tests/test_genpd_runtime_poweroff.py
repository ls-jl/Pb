# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Prove that actual RPM/genpd suspended status is not physical power-off proof."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import tempfile
from test_g17_opp_power import function

SOURCES={
    'drivers/base/power/runtime.c':'868e4a64c90772b42ebf9da6dae64e5451465b6b7ac4a6e0aacab7c6ccf1ad53',
    'drivers/base/power/domain.c':'8656979d43217c383d49e6fe60506f2ad1c348f6e79c38122e9e94a6bb0cd9b0',
}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root',type=Path,required=True)
    args=parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    sources={name:(args.source_root/name).read_bytes()for name in SOURCES}
    if any(hashlib.sha256(raw).hexdigest()!=SOURCES[name]for name,raw in sources.items()):
        raise ValueError('Requires the pinned actual RPM/genpd source')
    runtime=sources['drivers/base/power/runtime.c'].decode()
    genpd=sources['drivers/base/power/domain.c'].decode()
    bodies='\n'.join((runtime[:runtime.index('#include')],genpd[:genpd.index('#include')],
        function(genpd,'static int genpd_runtime_suspend(struct device *dev)\n{'),
        function(runtime,'int pm_runtime_force_suspend(')))
    cases=('normal','provider-fails','provider-skipped','driver-fails','force-resume')
    actor=Path(__file__).with_name('genpd_runtime_poweroff_test.c')
    actors={str(path):hashlib.sha256(path.read_bytes()).hexdigest()for path in (actor,Path(__file__))}
    with tempfile.TemporaryDirectory(prefix='pen-genpd-off-proof-')as temporary:
        root=Path(temporary);(root/'genpd_runtime_methods.inc').write_text(bodies)
        binary=root/'genpd'
        subprocess.run(['cc','-std=gnu11','-Wall','-Wextra','-Werror','-O0','-g',
            '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie',
            '-I'+str(root),str(actor),'-o',str(binary)],check=True,timeout=30)
        for case in cases:
            done=subprocess.run([str(binary),case],text=True,capture_output=True,timeout=8,
                env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
            if done.returncode or done.stderr:raise RuntimeError(case+': '+done.stderr)
    if any((args.source_root/name).read_bytes()!=raw for name,raw in sources.items()):
        raise RuntimeError('Kernel source changed during test')
    if any(hashlib.sha256(Path(path).read_bytes()).hexdigest()!=digest for path,digest in actors.items()):
        raise RuntimeError('Fixture changed during test')
    print(json.dumps(dict(cases=list(cases),source_sha256=SOURCES,actors_sha256=actors,
        actual_methods_sha256=hashlib.sha256(bodies.encode()).hexdigest(),
        false_software_suspended_proof_reproduced=True,provider_and_driver_boundaries_mocked=True,
        hardware_accepted=False),indent=2))


if __name__=='__main__':main()
