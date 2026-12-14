# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Metadata/admission refusal fixtures, not compiled-helper acceptance."""
import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import visibility_reader_policy as policy
from collect_gpu_scope import classify,validate


class ReaderPolicyTests(unittest.TestCase):
    def test_reader_is_not_counted_as_browser_or_allowed_mali(self):
        self.assertEqual(classify('owned reader','/bundle/libexec/pen-alpha-reader'),'visibility-reader')
        rows=[dict(role=role,mali_maps=['/gpu/mali/lib/libmali.so.1'] if role in ('gpu','weston') else [])
              for role in ('browser','renderer','gpu','weston','visibility-reader')]
        validate(rows,'scoped');rows[-1]['mali_maps']=['/gpu/mali/lib/libmali.so.1']
        with self.assertRaisesRegex(ValueError,'visibility-reader'):validate(rows,'scoped')

    def fixture(self,root):
        helper=root/policy.HELPER;helper.parent.mkdir(parents=True);helper.write_bytes(b'fixture helper');helper.chmod(0o755)
        marker=root/'visibility-reader';marker.write_text('alpha-v2\n');marker.chmod(0o644)
        inputs={'/fixture/chromium/'+name:'a'*64 for name in ('platform/pen-alpha-worker.c','platform/pen-alpha-wire.h',
            'platform/pen-alpha-scan.h','platform/pen-copy-wire.h','platform/pen-time.h','platform/pen-visibility-scan.h','tests/pen-alpha-device.c')}
        for name in ('scripts/build_chromium_alpha_reader.py','scripts/verify_elf_abi.mjs',
                     'sdk/usr/share/doc/libdrm2/copyright','tools/clang','tools/lld'):inputs['/fixture/'+name]='b'*64
        peers={name:'c'*64 for name in policy.PEERS};inputs.update({'/fixture/'+name:value for name,value in peers.items()})
        m=dict(kind='cpu_alpha_reader_experiment_v2',protocol='alpha-v2',production_runtime_modified=False,browser_integration_accepted=False,
            inputs=inputs,peer_inputs=peers,outputs={'reader':policy.digest(helper),'probe':'d'*64,
                'lib/libdrm.so.2':'e'*64,'libdrm-COPYRIGHT':'f'*64},flags=['--target=aarch64-linux-gnu'])
        m['input_fingerprint']=hashlib.sha256(json.dumps(dict(inputs=inputs,flags=m['flags']),sort_keys=True).encode()).hexdigest()
        m['compile_commands']=[['/fixture/tools/clang',*m['flags'],'-fuse-ld=lld-18',
            '/fixture/chromium/'+unit,*libs,'-o','/fixture/stage/'+output] for unit,libs,output in
            (('platform/pen-alpha-worker.c',[],'reader'),('tests/pen-alpha-device.c',['-ldrm'],'probe'))]
        return dict(visibility_reader='alpha-v2',visibility_reader_inputs=m,engine='pen_browser',
            distribution_variant='gpu-private',platform=dict(available='cooperative',build=dict(inputs=peers,
                compile_command=['clang',*('/fixture/'+name for name in policy.PEERS if name.endswith('.c'))])))

    def test_only_explicit_complete_matching_backend_is_admitted(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);policy.verify_runtime(root,{})
            m=self.fixture(root);policy.verify_runtime(root,m)
            for key,value in (('visibility_reader',None),('visibility_reader','unknown'),
                ('visibility_reader','alpha-v1'),
                ('visibility_reader_inputs',None),('visibility_transfer','worker-v1'),
                ('distribution_variant','cpu-clean'),('engine','content_shell')):
                with self.subTest(key=key),self.assertRaises((AssertionError,TypeError)):
                    policy.verify_runtime(root,{**m,key:value})
            for name in policy.PEERS:
                bad=copy.deepcopy(m);bad['platform']['build']['inputs'][name]='0'*64
                with self.subTest(peer=name),self.assertRaises(AssertionError):policy.verify_runtime(root,bad)
            bad=copy.deepcopy(m);bad['platform']['build']['compile_command']=[]
            with self.assertRaises(AssertionError):policy.verify_runtime(root,bad)
            for mode in (0o666,0o775):
                (root/'visibility-reader').chmod(mode)
                with self.assertRaises(AssertionError):policy.verify_runtime(root,m)
            (root/'visibility-reader').chmod(0o644)
            helper=root/policy.HELPER;helper.chmod(0o644)
            with self.assertRaises(AssertionError):policy.verify_runtime(root,m)
            helper.chmod(0o755);helper.write_bytes(b'changed')
            with self.assertRaises(AssertionError):policy.verify_runtime(root,m)

    def test_partial_or_mock_build_inputs_do_not_become_a_capability(self):
        with tempfile.TemporaryDirectory() as directory:
            original=self.fixture(Path(directory))['visibility_reader_inputs']
            for key,value in (('input_fingerprint','bad'),('peer_inputs',{}),('inputs',{}),
                ('browser_integration_accepted',True),('outputs',{}),('compile_commands',[])):
                bad=copy.deepcopy(original);bad[key]=value
                with self.subTest(key=key),self.assertRaises((AssertionError,KeyError,IndexError)):policy.verify_inputs(bad)
            for index in range(2):
                for slot,value in ((0,'/unbound/clang'),(-1,'reader'),(-3,'/unbound.c')):
                    bad=copy.deepcopy(original);bad['compile_commands'][index][slot]=value
                    with self.subTest(index=index,slot=slot),self.assertRaises(AssertionError):policy.verify_inputs(bad)


if __name__=='__main__':unittest.main()
