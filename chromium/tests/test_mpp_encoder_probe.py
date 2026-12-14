# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Execute actual private encoder probe bodies, not a separate state model."""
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
    def git(*arguments):return subprocess.check_output(['git','-C',str(source),*arguments],text=True).strip()
    if git('rev-parse','HEAD')!=REVISION or git('status','--porcelain','--untracked-files=no'):
        raise ValueError('Requires clean pinned non-Android kernel source')
    harness=Path(__file__).with_name('mpp_encoder_probe_test.c')
    names=('mpp_common.c','mpp_iommu.c','mpp_common.h','mpp_rkvenc2.c')
    digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    inputs={str(p):digest(p) for p in (Path(__file__),harness,Path(builder.__file__),
        Path(__file__).with_name('test_g17_opp_power.py'),
        PROJECT/'chromium/scripts/compile_g17_candidate.py',
        *[source/builder.MODULE/n for n in names],*builder.PATCHES)}
    cases=[(name,0,0) for name in ('normal','metadata','pm-active','service-missing','service-disabled',
        'service-pdev','service-data','queue-missing','queue-range','queue-null','resetgroup-range','resetgroup-null',
        'no-mmio','short-mmio','reg-range','mmio-busy','iommu-missing','iommu-disabled','iommu-pdev',
        'no-group','no-domain','allocation','hwid','wrong-hwid','no-clock-on','no-clock-off',
        'no-init','no-exit','negative-reg','no-expected-id','no-reg-space','clock-positive')]
    cases +=[(name,0,error) for name in ('irq','map-error','init','pm-get','clock-off','pm-put') for error in (-5,-517)]
    cases +=[(name,at,error) for name,error in (('clock',-5),('clock-and-put',-16),('null-clock',0),('error-clock',0)) for at in range(3)]
    controls=[('metadata',0,0),('pm-get',0,-5),('clock',1,-5),('mmio-busy',0,0),
        ('iommu-disabled',0,0),('init',0,-5),('service-disabled',0,0),('resetgroup-range',0,0),
        ('clock-off',0,-5),('pm-put',0,-5)]
    rows=[]
    with tempfile.TemporaryDirectory(prefix='pen-mpp-probe-',dir=args.work_dir) as temporary:
        root=Path(temporary);stage=root/'stage';module=stage/builder.MODULE
        shutil.copytree(source/builder.MODULE,module)
        def apply(patch):
            subprocess.run(['git','apply','--check','--whitespace=error-all',str(patch)],cwd=stage,check=True,timeout=10)
            subprocess.run(['git','apply','--whitespace=error-all',str(patch)],cwd=stage,check=True,timeout=10)
        def entries():
            c=(module/'mpp_common.c').read_text();i=(module/'mpp_iommu.c').read_text()
            e=(module/'mpp_rkvenc2.c').read_text();h=(module/'mpp_common.h').read_text()
            parts=[c[:c.index('#include')],i[:i.index('#include')],e[:e.index('#include')],
                function(h,'static inline int mpp_clk_safe_enable(')]
            if 'enum mpp_power_state {' in h:
                begin=h.index('enum mpp_power_state {');end=h.index('\n};',begin)+3
                parts.append(h[begin:end])
            parts +=[function(e,name) for name in ('static int rkvenc_clk_on(','static int rkvenc_clk_off(')]
            parts +=[function(i,name) for name in ('struct mpp_iommu_info *\nmpp_iommu_probe(','int mpp_iommu_remove(')]
            parts +=[function(c,'static int mpp_attach_service(')]
            if '\nstatic int mpp_probe_hw_id(' in c:parts.append(function(c,'static int mpp_probe_hw_id('))
            parts +=[function(c,name) for name in ('int mpp_dev_probe(','int mpp_dev_remove(')]
            start=e.index('static struct rkvenc_hw_info rkvenc_540c_hw_info = {')
            at=e.index('.hw = {',start)+len('.hw = {');end=e.index('\n\t},',at)
            metadata='static struct mpp_hw_info probe_metadata = {'+e[at:end]+'\n};\n'
            return '\n'.join(parts),metadata
        def run(label,scenarios,control=False,mutation=None):
            text,metadata=entries()
            if mutation:
                before,after=mutation
                if text.count(before)!=1:raise ValueError('Mutation is not unique: '+label)
                text=text.replace(before,after,1)
            (root/'mpp_probe_functions.inc').write_text(text)
            (root/'mpp_probe_metadata.inc').write_text(metadata);binary=root/label
            subprocess.run(['cc','-std=gnu11','-O0','-g','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
                '-fno-omit-frame-pointer','-fno-pie','-no-pie','-I'+str(root),str(harness),'-o',str(binary)],check=True,timeout=30)
            for case in scenarios:
                done=subprocess.run([str(binary),*map(str,case)],capture_output=True,text=True,timeout=8,
                    env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
                if control:
                    if done.returncode!=42 or not done.stderr.startswith('CONTRACT: ') or 'Sanitizer' in done.stderr:
                        raise RuntimeError(f'Unexpected baseline {case}: {done.returncode} {done.stderr}')
                elif done.returncode or done.stderr or done.stdout!='PASS probe contract\n':
                    raise RuntimeError(f'{case}: {done.returncode} {done.stderr}')
                rows.append(dict(build=label,case=case,returncode=done.returncode,stderr=done.stderr))
            return dict(functions_sha256=hashlib.sha256(text.encode()).hexdigest(),metadata_sha256=hashlib.sha256(metadata.encode()).hexdigest())
        for patch in builder.PATCHES[:3]:apply(patch)
        old=run('control',controls,True)
        for patch in builder.PATCHES[3:]:apply(patch)
        new=run('candidate',cases)
        mutations=[
            ('identity','ret = id == info->expected_hw_id ? 0 : -ENODEV;',
             'ret = 0;',('wrong-hwid',0,0)),
            ('pm-noidle','\t\tpm_runtime_put_noidle(mpp->dev);','\t\t/* omitted */',('pm-get',0,-5)),
            ('clock-unwind','disable_aclk:\n\tclk_disable_unprepare(enc->aclk_info.clk);',
             'disable_aclk:\n\tif (false) clk_disable_unprepare(enc->aclk_info.clk);',('clock',1,-5)),
            ('exclusive-map','devm_ioremap_resource(dev, res)',
             'devm_ioremap(dev, res->start, resource_size(res))',('normal',0,0)),
            ('service-defer','dev_err(dev, "failed attach service\\n");\n\t\treturn -EPROBE_DEFER;',
             'dev_err(dev, "failed attach service\\n");\n\t\treturn -ENODEV;',('service-data',0,0)),
            ('init-unwind','if (hw_initialized)','if (false && hw_initialized)',('wrong-hwid',0,0)),
            ('iommu-node-put','\t\tif (np)\n\t\t\tof_node_put(np);',
             '\t\t/* omitted */',('iommu-disabled',0,0)),
            ('iommu-idempotent','\t\tinfo->group = NULL;','\t\t/* omitted */',('normal',0,0)),
            ('cleanup-status','if (cleanup_ret && !ret)','if (false && cleanup_ret && !ret)',('clock-off',0,-5)),
        ]
        # Some guards occur in both service and IOMMU functions: select by scope.
        for label,before,after,case in mutations:
            if label=='iommu-node-put':
                before='mpp_err("failed to get device node\\n");\n'+before
                after='mpp_err("failed to get device node\\n");\n'+after
            run('mutation-'+label,[case],True,(before,after))
        if any(digest(Path(name))!=value for name,value in inputs.items()):raise RuntimeError('Probe inputs changed')
        print(json.dumps(dict(kind='actual-mpp-probe-contract',inputs=inputs,results=rows,old=old,new=new,
            staged_sources={name:digest(module/name) for name in names},
            kernel_providers_and_devres_mocked=True,reset_activation_tested=False,task_dma_tested=False,
            stock_abi_accepted=False,module_load_accepted=False,hardware_accepted=False),indent=2))


if __name__=='__main__':main()
