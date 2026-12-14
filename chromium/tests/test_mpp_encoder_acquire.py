# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Compile real MPP acquisition bodies with explicit provider/devres boundaries."""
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
    parser.add_argument('--control-only',action='store_true')
    args=parser.parse_args();source=args.source_root.resolve(strict=True)
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    def git(*arguments):return subprocess.check_output(['git','-C',str(source),*arguments],text=True).strip()
    if git('rev-parse','HEAD')!=REVISION or git('status','--porcelain','--untracked-files=no'):
        raise ValueError('Requires clean pinned non-Android kernel reference')
    patches=builder.PATCHES
    harness=Path(__file__).with_name('mpp_encoder_acquire_test.c')
    policy_harness=Path(__file__).with_name('mpp_encoder_policy_test.c')
    common=source/builder.MODULE/'mpp_common.c';encoder=source/builder.MODULE/'mpp_rkvenc2.c'
    header=source/builder.MODULE/'mpp_common.h'
    digest=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
    actors=[Path(__file__),harness,policy_harness,Path(builder.__file__),common,encoder,header,
        Path(__file__).with_name('test_g17_opp_power.py'),*patches]
    inputs={str(path):digest(path) for path in actors}
    cases=[('normal',0,0),('repeat',0,0),('helper-existing',0,0)]
    cases +=[(kind,at,0) for kind in ('helper-name','helper-null','init-name','init-reset-null') for at in range(3)]
    cases +=[(kind,at,error) for kind in ('helper-provider','init-provider','init-reset-provider')
        for at in range(3) for error in (-5,-16,-517)]
    controls=[('normal',0,0),('helper-provider',0,-517),('helper-null',1,0),
        ('init-name',1,0),('init-reset-provider',0,-16),('init-policy',0,-5)]
    rows=[]
    with tempfile.TemporaryDirectory(prefix='pen-mpp-acquire-',dir=args.work_dir) as temporary:
        root=Path(temporary);stage=root/'stage';module=stage/builder.MODULE
        shutil.copytree(source/builder.MODULE,module)
        definitions=header.read_text()
        def declaration(start):
            at=definitions.index(start);return definitions[at:definitions.index('\n};',at)+3]
        types=definitions[:definitions.index('#ifndef')]+'\n'+'\n'.join(declaration(name) for name in (
            'enum MPP_DRIVER_TYPE {','enum MPP_CLOCK_MODE {','enum MPP_RESET_TYPE {','struct mpp_clk_info {'))
        (root/'mpp_encoder_types.inc').write_text(types)
        def apply(patch):
            subprocess.run(['git','apply','--check','--whitespace=error-all',str(patch)],cwd=stage,check=True,timeout=10)
            subprocess.run(['git','apply','--whitespace=error-all',str(patch)],cwd=stage,check=True,timeout=10)
        apply(patches[0])
        def entries():
            c=(module/'mpp_common.c').read_text();e=(module/'mpp_rkvenc2.c').read_text()
            return '\n'.join([c[:c.index('#include')],e[:e.index('#include')],
                function(c,'int mpp_get_clk_info('),function(c,'int mpp_set_clk_info_rate_hz('),
                function(e,'static int rkvenc_init(')])
        def policy_entries():
            text=(module/'mpp_rkvenc2.c').read_text()
            return text[:text.index('#include')]+'\n'+ '\n'.join(function(text,name) for name in (
                'static int rkvenc_devfreq_init(','static int rkvenc_devfreq_remove(','static int rkvenc_init('))
        def run(text,label,policy,scenarios,expected_failure=False,*,fixture=harness,
                include='mpp_encoder_acquire.inc',success='PASS acquisition contract\n'):
            (root/include).write_text(text);binary=root/label
            subprocess.run(['cc','-std=gnu11','-O0','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie',
                *(['-DCONFIG_PM_DEVFREQ=1'] if policy else []),'-I'+str(root),str(fixture),'-o',str(binary)],
                check=True,timeout=30)
            for case in scenarios:
                done=subprocess.run([str(binary),*map(str,case)],capture_output=True,text=True,timeout=8,
                    env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
                if expected_failure:
                    if done.returncode!=42 or not done.stderr.startswith('CONTRACT: ') or 'Sanitizer' in done.stderr:
                        raise RuntimeError(f'{label}/{case} did not expose a contract violation: {done.returncode} {done.stderr}')
                elif done.returncode or done.stderr or done.stdout!=success:
                    raise RuntimeError(f'{label}/{case}: {done.returncode} {done.stderr}')
                rows.append(dict(build=label,case=case,returncode=done.returncode,stderr=done.stderr))
        original=entries();run(original,'control',True,controls,True)
        for patch in patches[1:2]:apply(patch)
        policy_original=policy_entries()
        policy_options=dict(fixture=policy_harness,include='mpp_encoder_policy.inc',success='PASS policy contract\n')
        run(policy_original,'policy-control',True,[('matrix',0,0),('matrix',1,0),('invalid',3,0),('disabled',3,0)],True,
            **policy_options)
        if not args.control_only:
            for patch in patches[2:]:apply(patch)
            patched=entries()
            run(patched,'candidate-policy',True,cases+[('init-policy',0,error) for error in (-5,-16,-517)])
            run(patched,'candidate-no-policy',False,cases)
            mutations=[
                ('clock-error','\tif (IS_ERR_OR_NULL(clk))\n\t\treturn clk ? PTR_ERR(clk) : -ENODEV;\n','',
                    ('helper-provider',0,-517)),
                ('existing-clock','\tif (clk_info->clk)\n\t\treturn -EBUSY;\n','',('helper-existing',0,0)),
                ('clock-stop','\t\tmpp_err("failed on clk_get aclk_vcodec\\n");\n\t\treturn ret;',
                    '\t\tmpp_err("failed on clk_get aclk_vcodec\\n");',('init-provider',0,-5)),
                ('reset-error','IS_ERR_OR_NULL(enc->rst_a)','!enc->rst_a',('init-reset-provider',0,-16)),
                ('policy-error','\t\tmpp_err("failed to add venc devfreq\\n");\n\t\treturn ret;',
                    '\t\tmpp_err("failed to add venc devfreq\\n");',('init-policy',0,-5)),
                ('grf-slot','grf_infos[MPP_DRIVER_RKVENC2]','grf_infos[MPP_DRIVER_RKVENC]',('normal',0,0)),
            ]
            for label,before,after,case in mutations:
                if patched.count(before)!=1:raise ValueError('Ambiguous production mutation: '+label)
                run(patched.replace(before,after,1),'mutation-'+label,True,[case],True)
            policy_patched=policy_entries()
            policy_cases=[('matrix',mask,0) for mask in range(8)]
            policy_cases +=[(kind,mask,0) for kind in ('invalid','disabled') for mask in (3,7)]
            policy_cases +=[(kind,mask,error) for kind in ('regulator','clock','opp')
                for mask in (3,7) for error in (-5,-16,-517,-2)]
            policy_cases +=[('monitor',mask,error) for mask in (3,7) for error in (-12,-95)]
            run(policy_patched,'policy-candidate',True,policy_cases,**policy_options)
            run(policy_patched,'policy-init-chain',True,[('chain-'+kind,mask,error)
                for kind,mask,error in policy_cases],**policy_options)
            policy_mutations=[
                ('fixed-clock','\t\treturn 0;\n\t}\n\tif (!has_venc)',
                    '\t\treturn -ENOENT;\n\t}\n\tif (!has_venc)',('matrix',0,0)),
                ('fixed-supply','return -EOPNOTSUPP;','return 0;',('matrix',2,0)),
                ('core-supply','\tif (!has_venc)\n\t\treturn -EINVAL;',
                    '\tif (!has_venc)\n\t\treturn 0;',('matrix',1,0)),
                ('invalid-descriptor','\tif (!opp_np)\n\t\treturn -EINVAL;',
                    '\tif (!opp_np)\n\t\treturn 0;',('invalid',3,0)),
                ('disabled-descriptor','\t\tof_node_put(opp_np);\n\t\treturn -ENODEV;',
                    '\t\tof_node_put(opp_np);\n\t\treturn 0;',('disabled',3,0)),
                ('descriptor-put','\tof_node_put(opp_np);\n\n\tif (has_venc && has_mem)',
                    '\n\tif (has_venc && has_mem)',('matrix',3,0)),
                ('regulator-error','\t\treg_table = dev_pm_opp_set_regulators(dev, reg_names, 2);\n'
                    '\t\tif (IS_ERR(reg_table))\n\t\t\treturn PTR_ERR(reg_table);',
                    '\t\treg_table = dev_pm_opp_set_regulators(dev, reg_names, 2);\n'
                    '\t\tif (IS_ERR(reg_table))\n\t\t\treturn 0;',('regulator',7,-5)),
                ('clock-error','\tif (IS_ERR(clk_table))\n\t\treturn PTR_ERR(clk_table);',
                    '\tif (IS_ERR(clk_table))\n\t\treturn 0;',('clock',3,-517)),
                ('configured-enoent','\t\tdev_err(dev, "failed to init_opp_table\\n");\n\t\treturn ret;',
                    '\t\tdev_err(dev, "failed to init_opp_table\\n");\n\t\treturn 0;',('opp',3,-2)),
            ]
            for label,before,after,case in policy_mutations:
                if policy_patched.count(before)!=1:raise ValueError('Ambiguous policy mutation: '+label)
                run(policy_patched.replace(before,after,1),'policy-mutation-'+label,True,[case],True,**policy_options)
            staged={name:digest(module/name) for name in ('mpp_common.c','mpp_rkvenc2.c')}
        else:patched=original;policy_patched=policy_original;staged={}
        if any(digest(Path(path))!=expected for path,expected in inputs.items()):
            raise RuntimeError('Source/test/patch changed during execution')
        print(json.dumps(dict(kind='actual-mpp-encoder-acquisition',control_only=args.control_only,
            results=rows,inputs=inputs,staged_sources=staged,
            types_sha256=hashlib.sha256(types.encode()).hexdigest(),
            host_compiler=dict(path=str(Path(shutil.which('cc')).resolve()),
                sha256=digest(Path(shutil.which('cc')).resolve()),
                version=subprocess.check_output(['cc','--version'],text=True).splitlines()[0]),
            old_functions_sha256=hashlib.sha256(original.encode()).hexdigest(),
            new_functions_sha256=hashlib.sha256(patched.encode()).hexdigest(),
            old_policy_functions_sha256=hashlib.sha256(policy_original.encode()).hexdigest(),
            new_policy_functions_sha256=hashlib.sha256(policy_patched.encode()).hexdigest(),
            policy_metadata_tested=not args.control_only,
            kernel_provider_and_devres_boundaries_mocked=True,
            policy_backend_ownership_tested=False,whole_probe_unwind_tested=False,
            module_load_accepted=False,hardware_accepted=False),indent=2))


if __name__=='__main__':main()
