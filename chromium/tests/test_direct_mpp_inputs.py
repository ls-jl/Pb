"""Payload/source integrity fixtures, not ELF or hardware acceptance."""
import ast
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from direct_mpp_inputs import verify_candidate
from media_source import MPP_DRM_PATCH


class CandidateTests(unittest.TestCase):
    def setUp(self):
        temporary=tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root=Path(temporary.name)
        self.project=self.root/'project';self.project.mkdir()
        self.candidate=self.root/'build/candidate';self.candidate.mkdir(parents=True)
        self.license=self.root/'LICENSE';self.license.write_text('current project license\n')
        (self.project/'sources.json').write_text(json.dumps({'mpp':{'revision':'a'*40}}))
        sources=['media/'+name for name in ('CMakeLists.txt','exports.map','pen_mpp.cc','pen_mpp.h','pen_mpp_allocator.c')]
        sources+=['media-toolchain.cmake','toolchain.cmake','sdk_config.py','media_source.py','tests/direct_mpp_probe.cc','build_direct_mpp.py']
        sources.append(MPP_DRM_PATCH)
        files=['direct-mpp-probe','lib/libpen_mpp.so','lib/libpen_mpp.so.1','lib/libpen_mpp.so.1.0.0',
            'lib/librockchip_mpp.so.1','licenses/mpp/Apache-2.0','licenses/mpp/MIT','licenses/project-LICENSE']
        self.manifest={'kind':'direct-mpp-native-candidate','inputs':{'mpp_revision':'a'*40,
            'project_license_sha256':self.digest(self.license),'sources':{}},'files':{},'compile_commands_sha256':{}}
        for paths,base,key in ((sources,self.project,self.manifest['inputs']['sources']),
                (files,self.candidate,self.manifest['files'])):
            for name in paths:
                path=base/name;path.parent.mkdir(parents=True,exist_ok=True)
                path.write_bytes(self.license.read_bytes() if name=='licenses/project-LICENSE' else name.encode())
                key[name]=self.digest(path)
        for name in ('mpp','adapter'):
            path=self.candidate.parent/name/'compile_commands.json';path.parent.mkdir();path.write_text('[]')
            self.manifest['compile_commands_sha256'][name]=self.digest(path)
        self.marker=self.candidate/'adapter-manifest.json'
        self.seal()

    @staticmethod
    def digest(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()

    def seal(self):
        self.marker.write_text(json.dumps(self.manifest))

    def test_exact_inputs_payload_and_no_link_escape(self):
        project,candidate=self.project,self.candidate
        self.assertEqual(verify_candidate(candidate,project),self.manifest)
        extra=candidate/'lib/libv4l-rkmpp.so';extra.touch()
        with self.assertRaisesRegex(AssertionError,'Unlisted'):verify_candidate(candidate,project)
        extra.unlink()
        core=candidate/'lib/libpen_mpp.so.1';core.unlink()
        outside=self.root/'outside';outside.write_text('lib/libpen_mpp.so.1');core.symlink_to(outside)
        with self.assertRaisesRegex(AssertionError,'Escaping'):verify_candidate(candidate,project)
        core.unlink();core.write_text('lib/libpen_mpp.so.1')
        (project/'media/pen_mpp.h').write_text('changed ABI')
        with self.assertRaisesRegex(AssertionError,'Stale'):verify_candidate(candidate,project)

    def test_legacy_candidate_without_license_identity_is_rejected(self):
        self.manifest['inputs'].pop('project_license_sha256');self.seal()
        with self.assertRaisesRegex(AssertionError,'project license'):
            verify_candidate(self.candidate,self.project)

    def test_new_path_module_and_included_toolchain_are_sealed_sources(self):
        for name in ('sdk_config.py','toolchain.cmake',MPP_DRM_PATCH):
            path=self.project/name;before=path.read_bytes()
            path.write_bytes(before+b'changed')
            with self.subTest(name=name),self.assertRaisesRegex(AssertionError,'Stale direct MPP source'):
                verify_candidate(self.candidate,self.project)
            path.write_bytes(before)

    def test_root_license_change_invalidates_sealed_candidate(self):
        self.license.write_text('new project license footer\n')
        with self.assertRaisesRegex(AssertionError,'project license'):
            verify_candidate(self.candidate,self.project)

    def test_current_identity_cannot_bless_a_self_consistent_old_payload(self):
        payload=self.candidate/'licenses/project-LICENSE';payload.write_text('old project license\n')
        self.manifest['files']['licenses/project-LICENSE']=self.digest(payload);self.seal()
        with self.assertRaisesRegex(AssertionError,'project license payload'):
            verify_candidate(self.candidate,self.project)

    def test_license_payload_hash_is_still_enforced(self):
        (self.candidate/'licenses/project-LICENSE').write_text('changed payload\n')
        with self.assertRaisesRegex(AssertionError,'Modified direct MPP artifact: licenses/project-LICENSE'):
            verify_candidate(self.candidate,self.project)

    def test_license_only_change_changes_actual_builder_cache_identity(self):
        script=Path(__file__).resolve().parents[1]/'build_direct_mpp.py'
        tree=ast.parse(script.read_text())
        # Execute only the builder's identity assignments, never its build entry.
        assignments=[node for node in tree.body if isinstance(node,ast.Assign)
            and any(isinstance(target,ast.Name) and target.id in ('fingerprint','key') for target in node.targets)]
        self.assertEqual(len(assignments),2)
        code=compile(ast.Module(body=assignments,type_ignores=[]),str(script),'exec')
        def identity():
            namespace=dict(project=self.project,digest=self.digest,inputs={},mpp_revision='a'*40,
                toolchain={'compiler':{'version':'fixed compiler'}},c_toolchain={'compiler':{'version':'fixed C compiler'}},
                sdk=self.root/'sdk',gcc=self.root/'gcc',jobs=6,hashlib=hashlib,json=json,
                subprocess=mock.Mock(check_output=mock.Mock(return_value='fixed compiler')))
            exec(code,namespace)
            self.assertEqual(namespace['fingerprint']['project_license_sha256'],self.digest(self.license))
            return namespace['key']
        before=identity();self.license.write_text('new project license footer\n')
        self.assertNotEqual(identity(),before)


if __name__=='__main__':unittest.main()
