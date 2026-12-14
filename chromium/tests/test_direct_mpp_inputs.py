# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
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
from mpp_license import MPP_CONTROLS, MPP_NOTICES, PROJECT
import mpp_license as guard
from scripts.rebuild_linked_mpp import HISTORICAL_BUILD, mpp_recipe


class LicenseTests(unittest.TestCase):
    def test_review_scope(self):
        pins = guard.reviewed()
        units = pins['translation_units']
        self.assertEqual((len(units), sum(n for n, _ in units.values())), (274, 280))
        self.assertEqual(len(pins['corrections']), 12)
        self.assertEqual(len(units.keys() & pins['corrections'].keys()), 6)
        notice = (PROJECT/MPP_NOTICES['licenses/mpp/NOTICE']).read_text()
        for name, record in pins['corrections'].items():
            self.assertIn(name, notice)
            self.assertNotEqual(record['pinned'], record['upstream_parent'])
            if name.endswith('.c'):
                self.assertEqual(units[name][1], record['backport'])

    def test_actual_tree_and_commands(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()/'src'
            (root/'mpp').mkdir(parents=True)
            commands = root.parent/'compile_commands.json'
            for name in ('unit.c', 'corrected.h', 'mpp/version.h', 'other.h'):
                (root/name).write_text(name)
            source = str(root/'unit.c')
            row = dict(file=source, arguments=['cc', '-c', source])
            hashes = {name:guard.digest(root/name) for name in ('unit.c','corrected.h','other.h')}
            inventory = ''.join(hashes[k]+'  '+k+'\n' for k in sorted(hashes))
            pins = dict(translation_units={'unit.c':[1,hashes['unit.c']]},
                        version_header=guard.digest(root/'mpp/version.h'),
                        corrections={'corrected.h':{'backport':hashes['corrected.h']}},
                        patched_tree=hashlib.sha256(inventory.encode()).hexdigest())
            with mock.patch.object(guard, 'reviewed', return_value=pins):
                for rows in ([], [row,row], [dict(row,file='/outside.c')],
                             [dict(row,arguments=['cc','-c','/outside.c'])],
                             [dict(row,arguments=['cc','extra.c','-c',source])]):
                    commands.write_text(json.dumps(rows))
                    with self.subTest(rows=rows), self.assertRaises(ValueError):
                        guard.verify_mpp(root, commands)
                commands.write_text(json.dumps([row]))
                guard.verify_mpp(root, commands)
                for name in (*hashes, 'mpp/version.h'):
                    (root/name).write_text('changed')
                    with self.subTest(name=name), self.assertRaises(ValueError):
                        guard.verify_mpp(root, commands)
                    (root/name).write_text(name)
                (root/'extra.h').symlink_to(root/'other.h')
                with self.assertRaises(ValueError):
                    guard.verify_mpp(root, commands)

    def test_replay_uses_recorded_recipe(self):
        prefix = 'build-controls/chromium/'
        drm = prefix+MPP_DRM_PATCH
        correction = prefix+guard.MPP_LICENSE_PATCH
        self.assertEqual(mpp_recipe({'files':{drm:'hash'}}), (HISTORICAL_BUILD,[drm]))
        record = dict(mpp_build_path='/srv/Pb-build/test/build/direct-mpp-0123456789abcdef',
                      files={prefix+p:'hash' for p in MPP_CONTROLS})
        self.assertEqual(mpp_recipe(record), (Path(record['mpp_build_path']),[drm,correction]))
        del record['files'][correction]
        with self.assertRaises(ValueError):
            mpp_recipe(record)

    def test_package_requires_reviewed_runtime_notices(self):
        import package_inputs as package
        files = guard.notice_hashes()
        direct = dict(kind='direct-mpp-native-candidate', files=files, inputs=dict(
            sources={name:guard.digest(PROJECT/name) for name in package.DIRECT_MPP_SOURCES},
            project_license_sha256=guard.digest(PROJECT.parent/'LICENSE'),
            mpp_revision=guard.reviewed()['revision']))
        rows = [dict(path='share/licenses/direct-mpp/'+name.removeprefix('licenses/'), sha256=value)
                for name, value in files.items()]
        runtime = dict(mpp_backend='direct', direct_mpp_inputs=direct, files=rows)
        package.verify_native_sources(runtime)
        for row in rows:
            value = row['sha256']
            row['sha256'] = '0'*64
            with self.subTest(path=row['path']), self.assertRaisesRegex(ValueError, 'packaged MPP notice'):
                package.verify_native_sources(runtime)
            row['sha256'] = value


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
        sources.extend(MPP_CONTROLS)
        staged = mock.patch('direct_mpp_inputs.verify_mpp')
        self.check_stage = staged.start()
        self.addCleanup(staged.stop)
        files=['direct-mpp-probe','lib/libpen_mpp.so','lib/libpen_mpp.so.1','lib/libpen_mpp.so.1.0.0',
            'lib/librockchip_mpp.so.1',*MPP_NOTICES,'licenses/project-LICENSE']
        self.manifest={'kind':'direct-mpp-native-candidate','inputs':{'mpp_revision':'a'*40,
            'project_license_sha256':self.digest(self.license),'sources':{}},'files':{},'compile_commands_sha256':{}}
        for paths,base,key in ((sources,self.project,self.manifest['inputs']['sources']),
                (files,self.candidate,self.manifest['files'])):
            for name in paths:
                path=base/name;path.parent.mkdir(parents=True,exist_ok=True)
                path.write_bytes(self.license.read_bytes() if name=='licenses/project-LICENSE' else name.encode())
                if name in MPP_CONTROLS or name in MPP_NOTICES:
                    path.write_bytes((PROJECT/MPP_NOTICES.get(name,name)).read_bytes())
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

    def test_cached_candidate_rechecks_stage_and_rejects_resealed_notices(self):
        self.check_stage.side_effect = ValueError('staged source changed')
        with self.assertRaisesRegex(ValueError, 'staged source changed'):
            verify_candidate(self.candidate, self.project)
        self.check_stage.side_effect = None
        for name in MPP_NOTICES:
            path = self.candidate/name
            before = path.read_bytes()
            path.write_bytes(b'replaced')
            self.manifest['files'][name] = self.digest(path)
            self.seal()
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'MPP notice'):
                verify_candidate(self.candidate, self.project)
            path.write_bytes(before)
            self.manifest['files'][name] = self.digest(path)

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
