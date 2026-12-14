# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Run real private encoder init/reset/exit/remove with the complete idle helper."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import tempfile

from test_g17_opp_power import function

PROJECT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(PROJECT/'chromium/scripts'))
import compile_mpp_encoder_candidate as builder
from compile_g17_candidate import REVISION


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source-root',type=Path,required=True);p.add_argument('--work-dir',type=Path)
    args=p.parse_args();source=args.source_root.resolve(strict=True);resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    def git(*a):return subprocess.check_output(['git','-C',str(source),*a],text=True).strip()
    if git('rev-parse','HEAD')!=REVISION or git('status','--porcelain','--untracked-files=no'):raise ValueError('Requires clean pinned kernel')
    here=Path(__file__).parent;helper=PROJECT/'chromium/mpp-driver-patches/idle-helper'
    digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    files=[Path(__file__),here/'mpp_idle_client_test.c',here/'mpp_idle_test.c',here/'test_g17_opp_power.py',Path(builder.__file__),*helper.iterdir(),*builder.PATCHES,
        *(source/builder.MODULE/n for n in ('mpp_common.c','mpp_common.h','mpp_rkvenc2.c'))]
    inputs={str(f):digest(f)for f in files};rows=[]
    with tempfile.TemporaryDirectory(prefix='pen-mpp-idle-client-',dir=args.work_dir)as temporary:
        root=Path(temporary);stage=root/'stage';module=stage/builder.MODULE;shutil.copytree(source/builder.MODULE,module)
        tests=root/'chromium/tests';tests.mkdir(parents=True);shutil.copy2(here/'mpp_idle_client_test.c',tests);shutil.copy2(here/'mpp_idle_test.c',tests)
        shutil.copytree(helper,root/'chromium/mpp-driver-patches/idle-helper')
        for name in ('device.h','err.h','errno.h','kernel.h','ktime.h','mfd/syscon.h','module.h','mutex.h','of.h','pm_runtime.h','regmap.h','slab.h','delay.h','string.h'):
            f=root/'linux'/name;f.parent.mkdir(parents=True,exist_ok=True);f.write_text('#include_next <linux/errno.h>\n'if name=='errno.h'else '/* Explicit kernel boundary. */\n')
        def apply(patch):subprocess.run(['git','apply','--whitespace=error-all',str(patch)],cwd=stage,check=True)
        def declaration(text,start):
            at=text.index(start);return text[at:text.index('\n};',at)+3]
        def run(label,cases,negative=False,mutation=None):
            e=(module/'mpp_rkvenc2.c').read_text();c=(module/'mpp_common.c').read_text();h=(module/'mpp_common.h').read_text()
            types='\n'.join(declaration(h,n)for n in ('struct mpp_clk_info {','enum MPP_CLOCK_MODE {','enum MPP_DRIVER_TYPE {','enum mpp_power_state {'))
            types+='\n'+'\n'.join(next(line for line in e.splitlines()if line.startswith('#define '+n))for n in ('RKVENC_SCLR_DONE_STA','RKVENC_MAX_CORE_NUM'))
            (root/'mpp_idle_client_types.inc').write_text(types)
            text=e[:e.index('#include')]+'\n'+c[:c.index('#include')]+'\n'+'\n'.join(function(e,n)for n in ('static int rkvenc_init(','static int rkvenc_exit(','static int rkvenc_soft_reset(','static int rkvenc_reset('))
            text+='\n'+function(c,'int mpp_dev_remove(')+'\n'+declaration(c,'const struct file_operations rockchip_mpp_fops = {')
            if mutation:
                before,after=mutation
                if text.count(before)!=1:raise ValueError('Non-unique client mutation: '+label)
                text=text.replace(before,after,1)
            (root/'mpp_idle_client_functions.inc').write_text(text);binary=root/label
            subprocess.run(['cc','-std=gnu11','-O0','-g','-Wall','-Wextra','-Werror','-DCONFIG_PM_DEVFREQ=1','-DCONFIG_COMPAT=1',
                '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie','-I'+str(root),str(tests/'mpp_idle_client_test.c'),'-o',str(binary)],check=True,timeout=30)
            for case in cases:
                out=subprocess.run([str(binary),case],capture_output=True,text=True,timeout=6,env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
                if negative:
                    if out.returncode!=42 or not out.stderr.startswith('CONTRACT: ') or 'Sanitizer'in out.stderr:raise RuntimeError(f'Invalid old control {case}: {out.returncode} {out.stderr}')
                elif out.returncode or out.stderr or out.stdout!='PASS real idle client chain\n':raise RuntimeError(f'{case}: {out.returncode} {out.stderr}')
                rows.append(dict(build=label,case=case,returncode=out.returncode,stderr=out.stderr))
        for patch in builder.PATCHES[:6]:apply(patch)
        run('old',['ready-exit','fops','legacy-vendor'],True)
        for patch in builder.PATCHES[6:]:apply(patch)
        run('candidate',['ready-exit','fops','get-fail','policy-fail','soft','hard','timeout','prefail','end-fail','foreign','existing','busy-exit'])
        mutations=[
            ('module-owner','.owner\t\t= THIS_MODULE,','.owner\t\t= NULL,','fops'),
            ('policy-cleanup','int cleanup_ret = pen_mpp_idle_put(&enc->idle_owner);','int cleanup_ret = 0;','policy-fail'),
            ('busy-exit','ret = pen_mpp_idle_put(&enc->idle_owner);\n\tif (ret)',
             'ret = pen_mpp_idle_put(&enc->idle_owner);\n\tif (false && ret)','busy-exit'),
            ('remove-error','ret = mpp->hw_ops->exit(mpp);\n\t\tif (ret)',
             'ret = mpp->hw_ops->exit(mpp);\n\t\tif (false && ret)','busy-exit'),
            ('attempt-owner','enc->reset_idle_owned = owned != 0;','enc->reset_idle_owned = false;','timeout'),
            ('preflight','owned = pen_mpp_idle_owned(enc->idle_owner, mpp->power_owner);','owned = 1;','prefail'),
            ('end-error','ret = pen_mpp_idle_end(enc->idle_owner, mpp->power_owner);\n\tif (ret)',
             'ret = pen_mpp_idle_end(enc->idle_owner, mpp->power_owner);\n\tif (false && ret)','end-fail'),
            ('begin','ret = pen_mpp_idle_begin(enc->idle_owner, mpp->power_owner);','ret = 0;','hard'),
            ('pre-reset-owner','ret = pen_mpp_idle_owned(enc->idle_owner, mpp->power_owner);\n\tif (ret)',
             'ret = pen_mpp_idle_owned(enc->idle_owner, mpp->power_owner);\n\tif (false && ret)','foreign'),
        ]
        for label,before,after,case in mutations:run('mutation-'+label,[case],True,(before,after))
        if any(digest(Path(n))!=v for n,v in inputs.items()):raise RuntimeError('Client inputs changed')
        print(json.dumps(dict(kind='actual-idle-helper-client-chain',inputs=inputs,results=rows,
            staged_sources={n:digest(module/n)for n in ('mpp_common.c','mpp_common.h','mpp_rkvenc2.c')},
            helper_sources={f.name:digest(f)for f in helper.iterdir()},kernel_providers_and_client_clock_policy_quiescence_mocked=True,
            task_irq_dma_and_binding_lifetime_tested=False,module_load_accepted=False,hardware_accepted=False),indent=2))


if __name__=='__main__':main()
