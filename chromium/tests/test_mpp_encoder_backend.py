# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Execute actual MPP reset, GRF, IOMMU refresh and rate backends."""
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
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root',type=Path,required=True)
    parser.add_argument('--work-dir',type=Path)
    args=parser.parse_args();source=args.source_root.resolve(strict=True)
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    def git(*a):return subprocess.check_output(['git','-C',str(source),*a],text=True).strip()
    if git('rev-parse','HEAD')!=REVISION or git('status','--porcelain','--untracked-files=no'):
        raise ValueError('Requires clean pinned non-Android kernel source')
    harness=Path(__file__).with_name('mpp_encoder_backend_test.c');digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    names=('mpp_common.c','mpp_common.h','mpp_iommu.c','mpp_rkvenc2.c')
    inputs={str(p):digest(p) for p in (Path(__file__),harness,Path(builder.__file__),
        Path(__file__).with_name('test_g17_opp_power.py'),PROJECT/'chromium/scripts/compile_g17_candidate.py',
        *[source/builder.MODULE/n for n in names],*builder.PATCHES)}
    cases=[(n,0,0) for n in ('reset-soft','reset-hard','reset-unpowered','reset-foreign','reset-no-op','reset-no-done','reset-no-iommu','reset-skip','reset-bad-core','reset-missing-reset','reset-latched','reset-latched-only','rate-fixed','rate-direct','rate-pair','rate-zero','isr-success','isr-retain','isr-failed-off')]
    cases +=[(n,i,e) for n in ('reset-assert','reset-deassert','rate-direct-fail') for i in range(3) for e in (-5,-517)]
    cases +=[('rate-pair-fail',i,e) for i in (0,2) for e in (-5,-517)]
    cases +=[(n,0,e) for n in ('reset-idle-enter','reset-idle-exit','reset-grf','reset-reduce','reset-refresh-disable','reset-refresh-enable') for e in (-5,-517)]
    controls=[('reset-assert',0,-5),('reset-deassert',1,-5),('reset-idle-enter',0,-5),
        ('reset-refresh-enable',0,-5),('reset-grf',0,-5),('reset-unpowered',0,0),('reset-foreign',0,0),
        ('rate-fixed',0,0),('rate-direct-fail',0,-5),('rate-pair-fail',2,-5),('isr-retain',0,0)]
    rows=[]
    with tempfile.TemporaryDirectory(prefix='pen-mpp-backend-',dir=args.work_dir) as temp:
        root=Path(temp);stage=root/'stage';module=stage/builder.MODULE;shutil.copytree(source/builder.MODULE,module)
        def apply(p):
            subprocess.run(['git','apply','--check','--whitespace=error-all',str(p)],cwd=stage,check=True)
            subprocess.run(['git','apply','--whitespace=error-all',str(p)],cwd=stage,check=True)
        def declaration(text,start):
            at=text.index(start);return text[at:text.index('\n};',at)+3]
        def entries():
            c=(module/'mpp_common.c').read_text();h=(module/'mpp_common.h').read_text();e=(module/'mpp_rkvenc2.c').read_text();i=(module/'mpp_iommu.c').read_text()
            types='\n'.join(declaration(h,n) for n in ('enum MPP_CLOCK_MODE {','struct mpp_clk_info {','enum mpp_power_state {'))
            types+='\n'+'\n'.join(next(line for line in e.splitlines() if line.startswith('#define '+name))
                for name in ('RKVENC_SCLR_DONE_STA','RKVENC_MAX_CORE_NUM'))+'\n'
            parts=[x[:x.index('#include')] for x in (c,e,i)]
            parts +=[function(h,n) for n in ('static inline int mpp_safe_reset(','static inline int mpp_safe_unreset(','static inline int mpp_pmu_idle_request(')]
            parts +=[function(c,n) for n in ('int mpp_set_grf(','unsigned long mpp_get_clk_info_rate_hz(','int mpp_clk_set_rate(')]
            parts +=[function(e,n) for n in ('static int rkvenc_soft_reset(','static int rkvenc_reset(','static int rkvenc_set_freq(','static int rkvenc_isr(')]
            if 'static void rkvenc_reset_done(' in e:parts.append(function(e,'static void rkvenc_reset_done('))
            parts +=[function(i,'int mpp_iommu_refresh('),function(c,'int mpp_dev_reset(')]
            parts.append(declaration(e,'static struct mpp_hw_ops rkvenc_hw_ops = {'))
            return '\n'.join(parts),types,'struct mpp_task *task)' in function(c,'int mpp_dev_reset(').split('{')[0]
        def run(label,scenarios,negative=False,mutation=None):
            text,types,owned=entries()
            if mutation:
                before,after=mutation
                if text.count(before)!=1:raise ValueError('Non-unique mutation: '+label)
                text=text.replace(before,after,1)
            (root/'mpp_backend_types.inc').write_text(types);(root/'mpp_backend_functions.inc').write_text(text)
            binary=root/label
            subprocess.run(['cc','-std=gnu11','-O0','-g','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
                '-fno-omit-frame-pointer','-fno-pie','-no-pie','-DPEN_RESET_TASK_API='+str(int(owned)),
                '-I'+str(root),str(harness),'-o',str(binary)],check=True,timeout=30)
            for case in scenarios:
                p=subprocess.run([str(binary),*map(str,case)],text=True,capture_output=True,timeout=8,
                    env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
                if negative:
                    if p.returncode!=42 or not p.stderr.startswith('CONTRACT: ') or 'Sanitizer' in p.stderr:raise RuntimeError(f'Invalid control {case}: {p.returncode} {p.stderr}')
                elif p.returncode or p.stderr or p.stdout!='PASS reset/rate backend contract\n':raise RuntimeError(f'{case}: {p.returncode} {p.stderr}')
                rows.append(dict(build=label,case=case,returncode=p.returncode,stderr=p.stderr))
            return dict(functions_sha256=hashlib.sha256(text.encode()).hexdigest(),types_sha256=hashlib.sha256(types.encode()).hexdigest())
        for p in builder.PATCHES[:5]:apply(p)
        old=run('old',controls,True)
        for p in builder.PATCHES[5:]:apply(p)
        new=run('candidate',cases)
        mutations=[
            ('owner','if (READ_ONCE(mpp->power_owner) != task)',
             'if (false && READ_ONCE(mpp->power_owner) != task)',('reset-foreign',0,0)),
            ('power','if (atomic_read_acquire(&mpp->power_state) != MPP_POWER_ON)',
             'if (false && atomic_read_acquire(&mpp->power_state) != MPP_POWER_ON)',('reset-unpowered',0,0)),
            ('assert','if (first_error)','if (false && first_error)',('reset-assert',0,-5)),
            ('idle-owner','enc->reset_idle_owned = owned != 0;','enc->reset_idle_owned = false;',('reset-idle-enter',0,-5)),
            ('idle-latch','if (enc->reset_idle_owned)','if (false && enc->reset_idle_owned)',('reset-latched-only',0,0)),
            ('refresh','ret = mpp_iommu_refresh(mpp->iommu_info, mpp->dev);\n\tif (!ret)',
             'ret = mpp_iommu_refresh(mpp->iommu_info, mpp->dev);\n\tif (true)',('reset-refresh-enable',0,-5)),
            ('publish','mpp->hw_ops->reset_done(mpp);','/* omitted */',('reset-soft',0,0)),
            ('grf','return regmap_write(grf_info->grf, grf_info->offset, grf_info->val);',
             'regmap_write(grf_info->grf, grf_info->offset, grf_info->val);',('reset-grf',0,-5)),
            ('fixed','if (!of_find_property(np, "operating-points-v2", NULL)',
             'if (false && !of_find_property(np, "operating-points-v2", NULL)',('rate-fixed',0,0)),
            ('rate-error','ret = clk_set_rate(clk_info->clk, clk_rate_hz);\n\t\tif (ret)',
             'ret = clk_set_rate(clk_info->clk, clk_rate_hz);\n\t\tif (false && ret)',('rate-direct-fail',0,-5)),
            ('rate-zero','if (!real_rate_hz)','if (false && !real_rate_hz)',('rate-zero',0,0)),
            ('rate-chain','ret = mpp_clk_set_rate(&enc->aclk_info, task->clk_mode);\n\tif (ret)',
             'ret = mpp_clk_set_rate(&enc->aclk_info, task->clk_mode);\n\tif (false && ret)',('rate-pair-fail',0,-5)),
            ('isr','if (atomic_read_acquire(&mpp->power_state) == MPP_POWER_OFF &&\n\t    READ_ONCE(mpp->power_owner) != mpp_task)',
             'if (true)',('isr-retain',0,0)),
        ]
        for label,before,after,case in mutations:run('mutation-'+label,[case],True,(before,after))
        if any(digest(Path(n))!=v for n,v in inputs.items()):raise RuntimeError('Backend inputs changed')
        print(json.dumps(dict(kind='actual-mpp-reset-rate-backend',inputs=inputs,results=rows,old=old,new=new,
            staged_sources={n:digest(module/n) for n in names},kernel_providers_mmio_locks_and_atomic_primitives_mocked=True,
            idle_helper_boundary_mocked=True,
            physical_reset_activation_and_quarantine_recovery_tested=False,stock_abi_accepted=False,
            fatal_pmu_provider_not_executed=True,
            module_load_accepted=False,hardware_accepted=False),indent=2))


if __name__=='__main__':main()
