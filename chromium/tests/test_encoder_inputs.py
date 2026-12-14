# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Exercise the production encoder provenance gate without a device or SDK."""
import ast
import hashlib
import json
import shutil
import subprocess
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from encoder_inputs import ENCODER_ABI_VERSION,verify_encoder,digest
from mpp_license import MPP_CONTROLS, MPP_NOTICES, PROJECT


class EncoderInputsTests(unittest.TestCase):
    def setUp(self):
        temporary=tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root=Path(temporary.name);self.project=self.root/'project';self.project.mkdir()
        self.candidate=self.root/'build/candidate';self.candidate.mkdir(parents=True)
        self.license=self.root/'LICENSE';self.license.write_text('current project license\n')
        (self.project/'sources.json').write_text(json.dumps({'mpp':{'revision':'fixed'}}))
        self.sources=['encoder/'+name for name in ('CMakeLists.txt','exports.map','pen_mpp_encoder.cc',
            'pen_mpp_encoder.h','pen_mpp_encoder_limits.h','pen_mpp_encoder_annexb.h')]
        self.sources+=['build_mpp_encoder.py','encoder_inputs.py','media-toolchain.cmake','toolchain.cmake','sdk_config.py','tests/mpp_encoder_probe.cc','media/pen_mpp.h']
        files=['lib/'+name for name in ('libpen_mpp_encoder.so','libpen_mpp_encoder.so.2',
            'libpen_mpp_encoder.so.2.0.0','libpen_mpp.so.1','librockchip_mpp.so.1')]
        files+=['mpp-encoder-probe',*MPP_NOTICES,'licenses/project-LICENSE']
        for name in MPP_CONTROLS:
            (self.project/name).parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(PROJECT/name,self.project/name)
        for base,names in ((self.project,self.sources),(self.candidate,files)):
            for name in names:
                path=base/name;path.parent.mkdir(parents=True,exist_ok=True)
                path.write_bytes(self.license.read_bytes() if name=='licenses/project-LICENSE' else ('sealed:'+name).encode())
                if name in MPP_NOTICES:
                    shutil.copyfile(PROJECT/MPP_NOTICES[name],path)
        self.library=self.candidate/'lib/libpen_mpp_encoder.so.2.0.0'
        self.compile_library('libpen_mpp_encoder.so.2')
        for name in ('libpen_mpp_encoder.so','libpen_mpp_encoder.so.2'):
            shutil.copy2(self.library,self.candidate/'lib'/name)
        self.commands=self.candidate.parent/'objects/compile_commands.json'
        self.commands.parent.mkdir();self.commands.write_text('[]')
        self.manifest={'inputs':{'kind':'native-production-mpp-encoder','mpp_revision':'fixed',
            'encoder_abi_version':ENCODER_ABI_VERSION,
            'project_license_sha256':digest(self.license),
            'source':{name:digest(self.project/name) for name in self.sources}},
            'files':{name:digest(self.candidate/name) for name in files},'compile_commands_sha256':digest(self.commands)}
        self.metadata=self.candidate/'encoder-manifest.json'
        self.seal()

    def seal(self):
        self.metadata.write_text(json.dumps(self.manifest))

    def compile_library(self,soname):
        subprocess.run(['cc','-x','c','-','-fPIC','-shared','-Wl,-soname,'+soname,'-o',str(self.library)],
            input='unsigned pen_mpp_encoder_abi_version(void) { return 2; }\n',text=True,check=True,timeout=15)

    def test_current_sources_payload_and_compile_recipe_are_all_required(self):
        project,candidate=self.project,self.candidate
        self.assertEqual(verify_encoder(candidate,project),self.manifest)
        for path in (project/'encoder/pen_mpp_encoder.cc',project/'sdk_config.py',project/'toolchain.cmake',
                candidate/'lib/libpen_mpp_encoder.so.2',self.commands):
            original=path.read_bytes();path.write_bytes(original+b'changed')
            with self.assertRaises(AssertionError):verify_encoder(candidate,project)
            path.write_bytes(original)
        extra=candidate/'unlisted.so';extra.touch()
        with self.assertRaisesRegex(AssertionError,'Unlisted'):verify_encoder(candidate,project)
        extra.unlink()
        self.manifest['inputs']['source'].pop(self.sources[0]);self.seal()
        with self.assertRaisesRegex(AssertionError,'source identity'):verify_encoder(candidate,project)

    def test_legacy_candidate_without_license_identity_is_rejected(self):
        self.manifest['inputs'].pop('project_license_sha256');self.seal()
        with self.assertRaisesRegex(AssertionError,'project license'):
            verify_encoder(self.candidate,self.project)

    def test_old_or_missing_encoder_abi_is_rejected(self):
        for version in (None,1,'2',True):
            if version is None:self.manifest['inputs'].pop('encoder_abi_version',None)
            else:self.manifest['inputs']['encoder_abi_version']=version
            self.seal()
            with self.subTest(version=version),self.assertRaisesRegex(AssertionError,'encoder ABI'):
                verify_encoder(self.candidate,self.project)

    def test_old_soname_cannot_be_relabelled_as_abi_two(self):
        self.compile_library('libpen_mpp_encoder.so.1')
        self.manifest['files']['lib/libpen_mpp_encoder.so.2.0.0']=digest(self.library);self.seal()
        with self.assertRaisesRegex(AssertionError,'Encoder SONAME'):
            verify_encoder(self.candidate,self.project)

    def test_old_payload_names_are_rejected_even_with_current_manifest_abi(self):
        old=self.candidate/'lib/libpen_mpp_encoder.so.1';old.write_bytes(self.library.read_bytes())
        self.manifest['files']['lib/libpen_mpp_encoder.so.1']=digest(old);self.seal()
        with self.assertRaisesRegex(AssertionError,'encoder payload'):
            verify_encoder(self.candidate,self.project)

    def test_root_license_change_invalidates_sealed_candidate(self):
        self.license.write_text('new project license footer\n')
        with self.assertRaisesRegex(AssertionError,'project license'):
            verify_encoder(self.candidate,self.project)

    def test_current_identity_cannot_bless_a_self_consistent_old_payload(self):
        payload=self.candidate/'licenses/project-LICENSE';payload.write_text('old project license\n')
        self.manifest['files']['licenses/project-LICENSE']=digest(payload);self.seal()
        with self.assertRaisesRegex(AssertionError,'project license payload'):
            verify_encoder(self.candidate,self.project)

    def test_license_payload_hash_is_still_enforced(self):
        (self.candidate/'licenses/project-LICENSE').write_text('changed payload\n')
        with self.assertRaisesRegex(AssertionError,'Modified encoder payload: licenses/project-LICENSE'):
            verify_encoder(self.candidate,self.project)

    def test_license_only_change_changes_actual_builder_cache_identity(self):
        script=Path(__file__).resolve().parents[1]/'build_mpp_encoder.py'
        tree=ast.parse(script.read_text())
        main=next(node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name=='main')
        # Execute only the builder's identity assignments, never its build entry.
        assignments=[node for node in main.body if isinstance(node,ast.Assign)
            and any(isinstance(target,ast.Name) and target.id in ('inputs','key') for target in node.targets)]
        self.assertEqual(len(assignments),2)
        code=compile(ast.Module(body=assignments,type_ignores=[]),str(script),'exec')
        compiler=self.root/'compiler';compiler.write_text('fixed compiler')
        decoder=self.root/'decoder';decoder.mkdir()
        (decoder/'adapter-manifest.json').write_text('{}')
        def identity():
            namespace=dict(PROJECT=self.project,digest=digest,decoder=decoder,paths=[],revision='fixed',
                ENCODER_ABI_VERSION=ENCODER_ABI_VERSION,
                toolchain={'compiler':{'version':'fixed compiler','sha256':digest(compiler)}},
                sdk=self.root/'sdk',gcc=self.root/'gcc',hashlib=hashlib,json=json,Path=Path,
                subprocess=mock.Mock(check_output=mock.Mock(return_value='fixed compiler')),
                shutil=mock.Mock(which=mock.Mock(return_value=str(compiler))))
            exec(code,namespace)
            self.assertEqual(namespace['inputs']['project_license_sha256'],digest(self.license))
            return namespace['key']
        before=identity();self.license.write_text('new project license footer\n')
        self.assertNotEqual(identity(),before)


if __name__=='__main__':unittest.main()
