# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import visibility_copy_policy as policy
from collect_gpu_scope import classify,validate
from native_process_sample import parse_sample


class CopyPolicyTests(unittest.TestCase):
    def fixture(self,root):
        outputs={}
        for source,target in policy.PAYLOAD.items():
            p=root/target;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(source);p.chmod(0o644)
            outputs[source]=policy.digest(p)
        (root/'libexec/pen-vis-copy').chmod(0o755)
        outputs['probe']='a'*64
        inputs={'/fixture/chromium/'+name:'b'*64 for name in ('platform/pen-copy-client.c','platform/pen-copy-client.h',
            'platform/pen-copy-wire.h','platform/pen-copy-worker.c','platform/pen-time.h','platform/pen-visibility-scan.h','tests/pen-copy-device.c')}
        inputs['/fixture/librga-headers/include/im2d.h']='c'*64
        for name in ('scripts/build_chromium_copy_worker.py','scripts/build_chromium_visibility_copy_probe.py','scripts/verify_elf_abi.mjs',
            'librga-headers/COPYING','toolchain/clang','toolchain/lld'):inputs['/fixture/'+name]='d'*64
        peers={name:'e'*64 for name in policy.PEERS};inputs.update({'/fixture/'+name:sha for name,sha in peers.items()})
        m=dict(kind='visibility_copy_worker_experiment_v2',integration_revision=2,wire_protocol='copy-v1',
            peer_inputs=peers,production_runtime_modified=False,
            header_revision='97bff5e9c49d6ec2edfb245993cc77425db85bea',outputs=outputs,inputs=inputs,
            library_sha256=outputs['root/libexec/visibility/librga.so.2'],flags=['--target=aarch64-linux-gnu'])
        m['input_fingerprint']=hashlib.sha256(json.dumps(dict(inputs=inputs,flags=m['flags']),sort_keys=True).encode()).hexdigest()
        m['compile_commands']=[['/fixture/toolchain/clang',*m['flags'],'-fuse-ld=lld-18',
            '/fixture/chromium/'+source,'-ldl','-o','/fixture/stage/'+target] for source,target in
            (('platform/pen-copy-worker.c','root/libexec/pen-vis-copy'),('tests/pen-copy-device.c','probe'))]
        (root/'visibility-transfer').write_text('worker-v1\n');(root/'visibility-transfer').chmod(0o644)
        return dict(visibility_transfer='worker-v1',visibility_transfer_inputs=m,engine='pen_browser',
            platform=dict(available='cooperative',build=dict(inputs=peers,compile_command=[
                '/fixture/chromium/platform/'+name for name in ('pen-copy-client.c','pen-visibility-copy.c',
                    'pen-cached-gem.c','pen-visibility.c','pen-input.c')])),distribution_variant='gpu-private')

    def source_metadata(self,root):
        # Metadata-only fixture. Actual source archive/build verification is
        # exercised separately, not mocked into a hardware/redistribution pass.
        from rga_source import SPEC,LOCK,candidate_fingerprint
        spec=json.loads(SPEC.read_text());lock=json.loads(LOCK.read_text())
        m=self.fixture(root)['visibility_transfer_inputs'];m['kind']=policy.SOURCE_KIND
        m['header_revision']='source:'+spec['component_tree']
        files={'lib/librga.so.2':'a'*64,'share/sources/librga-source.tar.gz':'b'*64,
            'include/rga/im2d.h':lock['files']['im2d_api/im2d.h']}
        files.update({'licenses/rga/'+name:sha for name,sha in spec['notices'].items()})
        source=dict(kind='rga_source_candidate_v1',source_spec_sha256=policy.digest(SPEC),
            source_lock_sha256=policy.digest(LOCK),inputs={},workspace='/fixture/rga-work-test',configuration={},files=files)
        source['input_fingerprint']=candidate_fingerprint({},source['workspace'],{},lock['files'])
        m['rga_source']=source;m['rga_manifest_sha256']=hashlib.sha256(json.dumps(source,sort_keys=True).encode()).hexdigest()
        m['library_sha256']=files['lib/librga.so.2']
        m['inputs'].pop('/fixture/librga-headers/include/im2d.h');m['inputs'].pop('/fixture/librga-headers/COPYING')
        m['inputs'].update({str(SPEC):policy.digest(SPEC),str(LOCK):policy.digest(LOCK),
            '/fixture/chromium/rga_source.py':'c'*64,'/fixture/chromium/visibility_copy_policy.py':'d'*64,
            '/fixture/candidate/rga-manifest.json':m['rga_manifest_sha256'],
            '/fixture/candidate/include/rga/im2d.h':files['include/rga/im2d.h']})
        outputs={'root/libexec/pen-vis-copy':m['outputs']['root/libexec/pen-vis-copy'],'probe':m['outputs']['probe'],
            'root/libexec/visibility/librga.so.2':files['lib/librga.so.2'],
            'rga/rga-manifest.json':m['rga_manifest_sha256']}
        outputs.update({'rga/'+name:sha for name,sha in files.items() if name.startswith(('share/','licenses/'))})
        m['outputs']=outputs
        m['flags'].append('-I/fixture/candidate/include/rga')
        m['compile_commands']=[['/fixture/toolchain/clang',*m['flags'],'-fuse-ld=lld-18',
            '/fixture/chromium/'+source,'-ldl','-o','/fixture/stage/'+target] for source,target in
            (('platform/pen-copy-worker.c','root/libexec/pen-vis-copy'),('tests/pen-copy-device.c','probe'))]
        m['input_fingerprint']=hashlib.sha256(json.dumps(dict(inputs=m['inputs'],flags=m['flags']),sort_keys=True).encode()).hexdigest()
        return m

    def test_source_variant_binds_library_headers_notices_and_source_delivery(self):
        with tempfile.TemporaryDirectory() as directory:
            m=self.source_metadata(Path(directory));policy.verify_inputs(m)
            mapping=policy.payload(m)
            self.assertNotIn('RGA-headers-COPYING',mapping)
            self.assertIn('rga/share/sources/librga-source.tar.gz',mapping)
            for fault in ('source-spec','source-lock','source-fingerprint','header','library','notice','source-kit','source-receipt','extra-output'):
                bad=copy.deepcopy(m)
                if fault=='source-spec':bad['rga_source']['source_spec_sha256']='0'*64
                if fault=='source-lock':bad['rga_source']['source_lock_sha256']='0'*64
                if fault=='source-fingerprint':bad['rga_source']['input_fingerprint']='0'*64
                if fault=='header':bad['inputs']['/fixture/candidate/include/rga/im2d.h']='0'*64
                if fault=='library':bad['outputs']['root/libexec/visibility/librga.so.2']=policy.LIBRARY_SHA
                if fault=='notice':bad['rga_source']['files']['licenses/rga/COPYING']=bad['outputs']['rga/licenses/rga/COPYING']='0'*64
                if fault=='source-kit':bad['outputs'].pop('rga/share/sources/librga-source.tar.gz')
                if fault=='source-receipt':bad['inputs']['/fixture/candidate/rga-manifest.json']='0'*64
                if fault=='extra-output':bad['outputs']['unexpected-file']='a'*64
                with self.subTest(fault=fault),self.assertRaises(AssertionError):policy.verify_inputs(bad)

    def test_opt_in_receipt_marker_and_payload(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);policy.verify_runtime(root,{})
            m=self.fixture(root)
            with patch.object(policy,'LIBRARY_SHA',m['visibility_transfer_inputs']['library_sha256']):
                policy.verify_runtime(root,m)
                for changes in ({'visibility_transfer':None},{'visibility_transfer':'unknown'},
                    {'visibility_reader':'alpha-v2'},
                    {'distribution_variant':'cpu-clean'},{'engine':'content_shell'},{'visibility_transfer_inputs':None}):
                    with self.subTest(changes=changes),self.assertRaises(AssertionError):policy.verify_runtime(root,{**m,**changes})
                for name in policy.PEERS:
                    bad=copy.deepcopy(m);bad['platform']['build']['inputs'][name]='0'*64
                    with self.subTest(peer=name),self.assertRaises(AssertionError):policy.verify_runtime(root,bad)
                for permissions in (0o666,0o775):
                    (root/'visibility-transfer').chmod(permissions)
                    with self.assertRaises(AssertionError):policy.verify_runtime(root,m)
                (root/'visibility-transfer').chmod(0o644)
                for target in policy.PAYLOAD.values():
                    p=root/target;old=p.read_bytes();p.write_text('altered')
                    with self.subTest(target=target),self.assertRaises(AssertionError):policy.verify_runtime(root,m)
                    p.write_bytes(old)
                p=root/'libexec/pen-vis-copy';p.chmod(0o644)
                with self.assertRaises(AssertionError):policy.verify_runtime(root,m)

    def test_source_metadata_cannot_use_mock_abi_or_unknown_inputs(self):
        with tempfile.TemporaryDirectory() as directory:
            m=self.fixture(Path(directory))['visibility_transfer_inputs']
            with patch.object(policy,'LIBRARY_SHA',m['library_sha256']):
                for field,value in (('input_fingerprint','bad'),('inputs',{}),('header_revision','wrong'),
                    ('integration_revision',1),('wire_protocol','unknown'),('peer_inputs',{}),
                    ('flags',['--target=aarch64-linux-gnu','-DPEN_VIS_COPY_ABI=mock'])):
                    bad=copy.deepcopy(m);bad[field]=value
                    with self.subTest(field=field),self.assertRaises(AssertionError):policy.verify_inputs(bad)

    def test_partial_or_inconsistent_build_receipts_are_not_accepted(self):
        with tempfile.TemporaryDirectory() as directory:
            original=self.fixture(Path(directory))['visibility_transfer_inputs']
            with patch.object(policy,'LIBRARY_SHA',original['library_sha256']):
                for name in ('scripts/build_chromium_copy_worker.py','scripts/build_chromium_visibility_copy_probe.py',
                    'scripts/verify_elf_abi.mjs','librga-headers/COPYING','toolchain/clang','toolchain/lld'):
                    bad=copy.deepcopy(original);del bad['inputs']['/fixture/'+name]
                    bad['input_fingerprint']=hashlib.sha256(json.dumps(dict(inputs=bad['inputs'],flags=bad['flags']),sort_keys=True).encode()).hexdigest()
                    with self.subTest(name=name),self.assertRaises(AssertionError):policy.verify_inputs(bad)
                for fault in ('missing','malformed','other-unit','other-flags','other-compiler','other-stage','relative-output','other-output','unrelated-linker'):
                    bad=copy.deepcopy(original);command=bad['compile_commands'][1]
                    if fault=='missing':del bad['compile_commands']
                    if fault=='malformed':bad['compile_commands']=[None,command]
                    if fault=='other-unit':command[-4]='/fixture/chromium/tests/mock.c'
                    if fault=='other-flags':command[1]='--target=x86_64-linux-gnu'
                    if fault=='other-compiler':command[0]='/unbound/clang'
                    if fault=='other-stage':command[-1]='/other/stage/probe'
                    if fault=='relative-output':command[-1]='probe'
                    if fault=='other-output':command[-1]='/fixture/stage/other'
                    if fault=='unrelated-linker':
                        del bad['inputs']['/fixture/toolchain/lld'];bad['inputs']['/unrelated/lld']='e'*64
                    with self.subTest(fault=fault),self.assertRaises(AssertionError):policy.verify_inputs(bad)

    def test_worker_is_counted_and_mali_is_forbidden(self):
        self.assertEqual(classify('irrelevant --type=gpu-process','/bundle/libexec/pen-vis-copy'),'visibility-copy')
        root='/userdisk/bundle';records=[]
        for pid,role,name in ((10,'browser','pen_browser'),(11,'renderer','pen_browser'),(12,'weston','weston'),(13,'visibility-copy','libexec/pen-vis-copy')):
            fields=['S']+['0']*20;fields[19]='99';fields[11]=fields[12]='1'
            stat=f'{pid} (owned) '+ ' '.join(fields)
            records.append(f'PID={pid}\nEXE={root}/{name}\nBEFORE={stat}\nCMD=pen_browser'+
                (' --type=renderer' if role=='renderer' else '')+'\nPss: 1024 kB\nRss: 2048 kB\nSwap: 0 kB\nSwapPss: 32 kB\nAFTER='+stat+'\nEND')
        result=parse_sample('\n'.join(records)+'\nMemAvailable: 12345 kB\nSwapFree: 23456 kB',root)
        self.assertEqual(result['pss_kb'],4096);self.assertEqual(result['swap_pss_kb'],128)
        self.assertEqual(result['processes']['13']['role'],'visibility-copy')
        rows=[dict(role=r,mali_maps=['/gpu/mali/lib/libmali.so.1'] if r in ('gpu','weston') else []) for r in ('browser','renderer','gpu','weston','visibility-copy')]
        validate(rows,'scoped');rows[-1]['mali_maps']=['/gpu/mali/lib/libmali.so.1']
        with self.assertRaisesRegex(ValueError,'visibility-copy'):validate(rows,'scoped')


if __name__=='__main__':unittest.main()
