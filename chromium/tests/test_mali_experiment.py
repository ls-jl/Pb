# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 Pb 测试编排、项目参数及结果核对。
# Only Pb test orchestration, project parameters and result checks.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Actual Python/native admission and opt-in sealed-payload mutation checks."""
import copy
import itertools
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

PROJECT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(PROJECT/'chromium'))
import mali_experiment as policy
import mali_inputs


def runtime():
    return dict(mali_driver_experiment=policy.PROFILE,engine='pen_browser',
        distribution_variant='gpu-private',platform=dict(available='cooperative'),
        gpu_owner_protocol='native-v1',gpu_kernel_policy='stock-owned-development-v1')


def options():
    return dict(enabled=True,diagnostics=True,capture=True,touch=True,timeout=300,gpu_mode='auto',
                startup_override='',experiment='baseline',data_tag='lab-g29-ab')


class Admission(unittest.TestCase):
    def test_unmarked_allocator_cannot_bypass_current_helper_manifest_admission(self):
        from system_heap_inputs import MODULE
        for variant in ('cpu-clean','gpu-private'):
            with self.subTest(variant=variant),self.assertRaisesRegex(ValueError,'unmarked'):
                mali_inputs.verify_current_helper_manifest(dict(distribution_variant=variant,
                    files=[dict(path=MODULE)]))

    def test_driver_default_cannot_escape_the_fixed_vendor_experiment(self):
        opts=dict(options(),experiment='driver-default')
        self.assertTrue(policy.verify_launch(runtime(),**opts))
        with self.assertRaises(ValueError):policy.verify_launch({},**dict(opts,enabled=False))
        for key,value in (('diagnostics',False),('capture',False),('touch',False),
            ('gpu_mode','off'),('timeout',0),('data_tag','')):
            with self.subTest(key=key),self.assertRaises(ValueError):
                policy.verify_launch(runtime(),**dict(opts,**{key:value}))
    def test_explicit_opt_in_and_no_ordinary_or_mixed_experiment(self):
        self.assertTrue(policy.verify_launch(runtime(),**options()))
        self.assertFalse(policy.verify_launch({},**dict(options(),enabled=False)))
        for manifest,opts in (({},options()),(runtime(),dict(options(),enabled=False))):
            with self.assertRaises(ValueError):policy.verify_launch(manifest,**opts)
        for key,value in (('diagnostics',False),('capture',False),('touch',False),('timeout',0),
            ('timeout',True),('timeout',14),('timeout',901),('gpu_mode','off'),('gpu_mode','required'),
            ('startup_override','off'),('experiment',''),('experiment','candidate'),('data_tag',''),
            ('data_tag','lab-'),('data_tag','lab-A'),('data_tag','lab-a/b'),('data_tag','../normal')):
            with self.subTest(key=key,value=value),self.assertRaises(ValueError):
                policy.verify_launch(runtime(),**dict(options(),**{key:value}))
        for key,value in (('engine','content_shell'),('distribution_variant','cpu-clean'),
            ('gpu_owner_protocol',None),('gpu_kernel_policy','stock-owned-diagnostic-fault-v1'),
            ('mali_driver_experiment','other')):
            with self.subTest(key=key),self.assertRaises(ValueError):
                policy.verify_launch(dict(runtime(),**{key:value}),**options())
        for name in ('diagnostic_gpu_owner','browser_pm_diagnostic','wayland_sync_file',
            'rga_output','visibility_transfer','visibility_reader','visibility_gpu','tile_raster_trial',
            'gbm_allocation_trace','repaint_window_trial_ms','wayland_frame_clock'):
            with self.subTest(name=name),self.assertRaises(ValueError):
                policy.verify_launch(dict(runtime(),**{name:'enabled'}),**options())

    def test_normal_runtime_cannot_hide_an_experimental_marker(self):
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            self.assertFalse(policy.verify_runtime(root,{},enabled=False))
            for name in (policy.MARKER,policy.RECEIPT):
                path=root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text('untrusted')
                with self.assertRaises(ValueError):policy.verify_runtime(root,{},enabled=False)
                path.unlink()
            with self.assertRaises(ValueError):policy.verify_runtime(root,runtime(),enabled=False)
            with self.assertRaises(ValueError):policy.verify_runtime(root,{},enabled=True)
        with self.assertRaises(ValueError):
            mali_inputs.verify_current_helper_manifest(dict(distribution_variant='cpu-clean',
                files=[dict(path=policy.MARKER)]))

    def test_actual_native_session_predicate_matches_package_gate(self):
        source=(PROJECT/'chromium/runtime/pen-supervisor.cc').read_text()
        start=source.index('bool maliExperimentSessionAllowed(')
        actual=source[start:source.index('\n}\n',start)+3]
        harness='''#include <iostream>
#include <string>
'''+actual+'''
int main() {
  int marked, diagnostic, capture, input, timeout, gpu, override;
  std::string preset, work;
  while (std::cin >> marked >> diagnostic >> capture >> input >> timeout >> gpu >> override >> preset >> work)
    std::cout << maliExperimentSessionAllowed(marked, diagnostic, capture, input, timeout,
        gpu, override, preset == "empty" ? "" : preset, work) << '\\n';
}
'''
        rows=[];expected=[]
        for flags,timeout,gpu,override,preset,tag in itertools.product(
            itertools.product((False,True),repeat=4),(0,14,15,300,900,901),('off','auto','required'),
            ('','off'),('empty','baseline','driver-default','candidate'),('lab-a','lab-A','lab-','lab-a/b','lab--a')):
            marked,diagnostic,capture,touch=flags
            opts=dict(enabled=marked,diagnostics=diagnostic,capture=capture,touch=touch,timeout=timeout,
                gpu_mode=gpu,startup_override=override,experiment='' if preset=='empty' else preset,data_tag=tag)
            try:policy.verify_launch(runtime() if marked else {},**opts);allowed=True
            except ValueError:allowed=False
            expected.append(str(int(allowed)))
            rows.append(' '.join(map(str,[*map(int,flags),timeout,int(gpu!='auto'),int(bool(override)),
                preset,'/userdisk/private/chromium-'+tag])))
        with tempfile.TemporaryDirectory(prefix='pen-mali-gate-') as directory:
            root=Path(directory);cc=root/'gate.cc';cc.write_text(harness);binary=root/'gate'
            subprocess.run(['c++','-std=c++17','-O1','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
                '-fno-pie','-no-pie',str(cc),'-o',str(binary)],check=True,timeout=30)
            done=subprocess.run([str(binary)],input='\n'.join(rows)+'\n',capture_output=True,text=True,
                check=True,timeout=20,env={**os.environ,'ASAN_OPTIONS':'halt_on_error=1:detect_leaks=1',
                    'UBSAN_OPTIONS':'halt_on_error=1'})
            self.assertEqual(done.stdout.splitlines(),expected)


STAGE=Path(os.environ['CHROMIUM_MALI_EXPERIMENT_STAGE']).resolve(strict=True) if os.environ.get('CHROMIUM_MALI_EXPERIMENT_STAGE') else None


@unittest.skipUnless(STAGE,'Supply the explicitly built g29 browser experiment stage')
class BoundPayload(unittest.TestCase):
    def test_actual_stage_metadata_and_payload_tampering(self):
        report=policy.collect(STAGE)
        manifest=dict(runtime(),release_accepted=False,mali_redistribution=report,gpu_stage_inputs=report,
            launcher_inputs=dict(gpu_stage_inputs=report,mali_driver_experiment=policy.PROFILE),
            files=[dict(path=name,sha256=sha,bytes=(STAGE/name).stat().st_size) for name,sha in report['files'].items()])
        self.assertEqual(policy.verify_manifest(manifest),report['helper_build'])
        self.assertTrue(policy.verify_runtime(STAGE,manifest,enabled=True))
        for mutate in (
            lambda m:m.update(release_accepted=True),
            lambda m:m.pop('mali_driver_experiment'),
            lambda m:m['launcher_inputs'].pop('mali_driver_experiment'),
            lambda m:m['mali_redistribution'].update(normal_package_allowed=True),
            lambda m:m['mali_redistribution']['helper_build']['outputs'].pop('libexec/pen-gpu-probe'),
            lambda m:m['mali_redistribution']['helper_build']['sources'].update({'LICENSE':'0'*64}),
            lambda m:m['files'].pop(),
            lambda m:m['files'].append(copy.deepcopy(m['files'][0])),
            lambda m:m['files'][0].update(sha256='0'*64)):
            modified=copy.deepcopy(manifest);mutate(modified)
            with self.assertRaises(ValueError):policy.verify_manifest(modified)
        # Work only on a small copied receipt/marker tree, never mutate the sealed stage.
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            for name in (policy.RECEIPT,policy.MARKER):
                path=root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes((STAGE/name).read_bytes())
            (root/policy.RECEIPT).write_text(json.dumps(report['helper_build']))
            with self.assertRaisesRegex(ValueError,'canonical'):policy.collect(root)


if __name__=='__main__':unittest.main()
