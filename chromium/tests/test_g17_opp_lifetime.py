# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Explicit pinned-source test, not a kernel build or hardware power test."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

SOURCE='drivers/gpu/arm/bifrost/mali_kbase_core_linux.c'
SOURCE_SHA='20f9261a771a4be6dd393215a126b9c1d9631ce814afb46dc8fc39e9728fe78d'
PROJECT=Path(__file__).resolve().parents[2]
PATCH=PROJECT/'chromium/driver-patches/0001-g17-balance-opp-helper-reference.patch'
HARNESS=Path(__file__).with_name('g17_opp_lifetime_test.c')

def functions(source):
    notice=source[:source.index('#include')]
    assert 'SPDX-License-Identifier: GPL-2.0 WITH Linux-syscall-note' in notice
    result=[notice]
    for definition in ('int power_control_init(', 'void power_control_term('):
        start=source.index('\n'+definition)+1
        end=source.index('\n}\n',start)+3
        result.append(source[start:end])
    return '\n'.join(result)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root',type=Path,required=True)
    args=parser.parse_args()
    original=(args.source_root/SOURCE).read_bytes()
    assert hashlib.sha256(original).hexdigest()==SOURCE_SHA,'Not the pinned g17 reference source'
    patch_hash=hashlib.sha256(PATCH.read_bytes()).hexdigest()
    results={}
    with tempfile.TemporaryDirectory(prefix='pen-g17-opp-') as directory:
        root=Path(directory);target=root/SOURCE;target.parent.mkdir(parents=True)
        shutil.copy2(args.source_root/SOURCE,target)
        subprocess.run(['git','apply','--check','--whitespace=error-all',str(PATCH)],cwd=root,check=True)
        subprocess.run(['git','apply','--whitespace=error-all',str(PATCH)],cwd=root,check=True)
        fixed=target.read_text()
        for name,source in (('original',original.decode()),('patched',fixed)):
            build=root/name;build.mkdir()
            (build/'power_control.inc').write_text(functions(source))
            results[name]={}
            for platform in ('rockchip','generic'):
                binary=build/platform
                subprocess.run(['cc','-std=gnu11','-O1','-g','-Wall','-Wextra','-Werror',
                    '-Wno-unused-function','-fsanitize=address,undefined','-fno-pie','-no-pie',
                    *(['-DCONFIG_ARCH_ROCKCHIP=1'] if platform=='rockchip' else []),
                    '-I'+str(build),str(HARNESS),'-o',str(binary)],check=True)
                rows=[]
                for scenario in range(4):
                    done=subprocess.run([str(binary),str(scenario)],check=True,text=True,capture_output=True,timeout=10,
                        env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
                    assert not done.stderr,done.stderr
                    rows.append(json.loads(done.stdout))
                results[name][platform]=rows
    for platform in ('rockchip','generic'):
        original_rows=results['original'][platform];fixed_rows=results['patched'][platform]
        assert original_rows[0]['references']==1 and original_rows[0]['callback_registered']
        assert original_rows[1]['invalid_cleanup']==1 and original_rows[1]['references']==1
        assert original_rows[3]['invalid_cleanup']==1 and original_rows[3]['callback_registered']
        for row in fixed_rows:
            assert row['references']==0 and not row['callback_registered'] and row['invalid_cleanup']==0,row
            assert row['unregistered']==(1 if row['scenario'] in (0,3) else 0),row
            assert row['returned']==(0 if row['scenario']==2 else 1),row
    assert hashlib.sha256((args.source_root/SOURCE).read_bytes()).hexdigest()==SOURCE_SHA
    assert hashlib.sha256(PATCH.read_bytes()).hexdigest()==patch_hash
    print(json.dumps(dict(source_sha256=SOURCE_SHA,patch_sha256=patch_hash,
        harness_sha256=hashlib.sha256(HARNESS.read_bytes()).hexdigest(),results=results,
        kernel_abi_accepted=False,regulator_power_accepted=False,hardware_accepted=False),indent=2))

if __name__=='__main__':main()
