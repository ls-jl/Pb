# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Replay actual pre-fix/fixed helpers with the same thermal-ceiling fixture.

Frozen pre-fix source fixtures require no project Git history.
"""
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import tempfile

from project_history_fixtures import baseline, source_bytes

PROJECT=Path(__file__).resolve().parents[2]
FILES=tuple('chromium/kernel-compat/'+name for name in (
    'pen_gpu_supply.c','pen_gpu_supply.h','pen_gpu_domain.c','pen_gpu_domain.h',
    'pen_gpu_opps.c','pen_gpu_opps.h'))
BOUNDARIES=tuple('chromium/tests/fixtures/'+name for name in (
    'gpu_opps_boundary.h','gpu_domain_boundary.h','gpu_supply_test_boundary.h'))
HARNESS='chromium/tests/gpu_opps_test.c'
SUPPORT=('chromium/kernel-compat/pen_gpu_pmu.h',)


def main():
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    revision=baseline('thermal-ceiling')[FILES[0]]['revision']
    actors=(HARNESS,*BOUNDARIES,*SUPPORT,str(Path(__file__).relative_to(PROJECT)))
    hashes={name:hashlib.sha256((PROJECT/name).read_bytes()).hexdigest()for name in (*actors,*FILES)}
    results={}
    with tempfile.TemporaryDirectory(prefix='pen-thermal-ceiling-regression-')as temporary:
        root=Path(temporary)
        for name in ('clk.h','of_clk.h','device.h','err.h','errno.h','kernel.h','list.h','module.h',
                     'mutex.h','of.h','slab.h','string.h','regulator/consumer.h',
                     'nvmem-consumer.h','pm_opp.h','thermal.h'):
            path=root/'include/linux'/name;path.parent.mkdir(parents=True,exist_ok=True)
            path.write_text('#include "gpu_opps_boundary.h"\n')
        for variant in ('baseline','candidate'):
            staging=root/variant
            sources={}
            for name in (*FILES,HARNESS,*BOUNDARIES,*SUPPORT):
                path=staging/name;path.parent.mkdir(parents=True,exist_ok=True)
                if variant=='baseline' and name in FILES:
                    path.write_bytes(source_bytes('thermal-ceiling',name))
                else:shutil.copy2(PROJECT/name,path)
                sources[name]=hashlib.sha256(path.read_bytes()).hexdigest()
            binary=staging/'ceiling'
            subprocess.run(['cc','-std=gnu11','-O0','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie','-pthread',
                '-I'+str(root/'include'),'-I'+str(staging/'chromium/tests/fixtures'),
                str(staging/HARNESS),'-o',str(binary)],check=True,timeout=30)
            cases={}
            for case in ('thermal-ceiling','thermal-ceiling-reentrant'):
                done=subprocess.run([str(binary),case],text=True,capture_output=True,timeout=10,
                    env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
                if variant=='baseline':
                    expected='snapshot.maximum_hz==500000000' if case=='thermal-ceiling' else 'status.pending_hz<=snapshot.maximum_hz'
                    if done.returncode!=-6 or expected not in done.stderr:
                        raise RuntimeError('Baseline did not reproduce expected actual ceiling failure: '+done.stderr)
                elif done.returncode or done.stderr:
                    raise RuntimeError('Fixed helper failed: '+done.stderr)
                cases[case]=dict(exit_code=done.returncode,expected_failure=variant=='baseline')
            results[variant]=dict(source_sha256=sources,cases=cases)
    if any(hashlib.sha256((PROJECT/name).read_bytes()).hexdigest()!=value for name,value in hashes.items()):
        raise RuntimeError('Regression input changed during execution')
    print(json.dumps(dict(baseline_revision=revision,inputs_sha256=hashes,results=results,
        actual_helper_sources=True,provider_boundaries_mocked=True,hardware_accepted=False),indent=2))


if __name__=='__main__':main()
