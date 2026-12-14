# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Stock source-delivery guards; an export is not driver/release approval."""
import copy
import io
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import export_g17_stock_source as export

ARCHIVE = None
if __name__ == '__main__':
    parser=argparse.ArgumentParser(add_help=False)
    parser.add_argument('--archive',type=Path)
    known,remaining=parser.parse_known_args()
    ARCHIVE=known.archive
    sys.argv=[sys.argv[0],*remaining]


class StockSourceTests(unittest.TestCase):
    def test_export_checks_exact_current_checkout_sources_for_each_scope(self):
        names = ('chromium/driver-module/Kbuild', 'chromium/scripts/link_g17_stock_module.py',
            'chromium/scripts/compile_g17_candidate.py', 'chromium/scripts/verify_g17_retirement.py',
            'chromium/scripts/verify_g17_mmio_object.py', 'chromium/scripts/inspect_gpu_module.py',
            'chromium/scripts/compare_g17_objects.py', 'chromium/scripts/verify_g17_fault.py')
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)/'new-checkout'; project.mkdir()
            for name in names:
                path = project/name; path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(name+'\n')
            with patch.object(export.policy, 'PROJECT', project):
                for target, count in (('g17-counter-ack', 3), ('g17-reset-refs', 7), ('g17-reset-fault', 8)):
                    bindings = {str(project/name):export.policy.sha(project/name) for name in names[:count]}
                    linked = dict(inputs_sha256=bindings)
                    before = copy.deepcopy(linked)
                    with self.subTest(target=target):
                        export.check_project_link_sources(linked, target)
                        self.assertEqual(linked, before)
                        for key in bindings:
                            changed = copy.deepcopy(linked); changed['inputs_sha256'].pop(key)
                            with self.assertRaisesRegex(ValueError, 'never rewrite historical receipts'):
                                export.check_project_link_sources(changed, target)
                            changed = copy.deepcopy(linked); changed['inputs_sha256'][key] = '0'*64
                            with self.assertRaisesRegex(ValueError, 'Changed bound input'):
                                export.check_project_link_sources(changed, target)

    def test_foreign_project_export_fails_before_build_probes_without_rewriting_receipts(self):
        rows = self.reset_receipts()
        rows[2]['inputs_sha256'] = {'/unavailable-old-checkout/chromium/driver-module/Kbuild':'0'*64}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); roots = [root/name for name in ('native', 'helper', 'link')]
            for path, row in zip(roots, rows):
                path.mkdir(); (path/'receipt.json').write_text(json.dumps(row))
            before = {path/'receipt.json':(path/'receipt.json').read_bytes() for path in roots}
            with patch.object(export, 'check_bound_files') as check, \
                    patch.object(export.policy, 'sha', side_effect=AssertionError('Unexpected build probe')):
                with self.assertRaisesRegex(ValueError, 'rebuild native/helper/link from this checkout'):
                    export.validate_builds(root/'upstream', *roots, None)
                check.assert_not_called()
            self.assertEqual({path:path.read_bytes() for path in before}, before)
            self.assertEqual({path.relative_to(root).as_posix() for path in root.rglob('*')},
                {'native', 'helper', 'link', 'native/receipt.json', 'helper/receipt.json', 'link/receipt.json'})

    def test_rebuild_extractor_accepts_only_canonical_regular_source_members(self):
        import rebuild_stock_gpu_source as rebuild
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);archive=root/'source.tar.gz'
            for name,kind,mode in (('../escape',tarfile.REGTYPE,0o644),
                    ('/absolute',tarfile.REGTYPE,0o644),('a/../escape',tarfile.REGTYPE,0o644),
                    ('link',tarfile.SYMTYPE,0o755),('device',tarfile.CHRTYPE,0o644),
                    ('bad-mode',tarfile.REGTYPE,0o777)):
                with tarfile.open(archive,'w:gz') as stream:
                    item=tarfile.TarInfo(name);item.type=kind;item.mode=mode
                    stream.addfile(item)
                with self.subTest(name=name),self.assertRaises(ValueError):rebuild.unpack(archive,root/'output')
                self.assertFalse((root/'output').exists())
            with tarfile.open(archive,'w:gz') as stream:
                item=tarfile.TarInfo('src');item.type=tarfile.DIRTYPE;item.mode=0o755;stream.addfile(item)
                item=tarfile.TarInfo('src/code.c');item.size=4;item.mode=0o644;stream.addfile(item,io.BytesIO(b'code'))
            output=root/'output';rebuild.unpack(archive,output)
            self.assertEqual((output/'src/code.c').read_bytes(),b'code')
            self.assertEqual((output/'src').stat().st_mode&0o777,0o755)
            self.assertEqual((output/'src/code.c').stat().st_mode&0o777,0o644)
            rebuild.verify_cache(archive,output)
            (output/'src/code.c').write_bytes(b'other')
            with self.assertRaisesRegex(ValueError,'bytes mismatch'):rebuild.verify_cache(archive,output)
            (output/'src/code.c').write_bytes(b'code');(output/'src/code.c').chmod(0o755)
            with self.assertRaisesRegex(ValueError,'mode mismatch'):rebuild.verify_cache(archive,output)
            (output/'src/code.c').chmod(0o644);(output/'extra').write_text('extra')
            with self.assertRaisesRegex(ValueError,'inventory mismatch'):rebuild.verify_cache(archive,output)

    def receipts(self):
        native = dict(kind='g17-counter-ack-source-compile-only', outcome='compiled-relocatable-only',
            source_unchanged=True, controller_patches_unchanged=True, toolchain_unchanged=True,
            inputs=dict(target='g17-counter-ack', revision=export.policy.REVISION,
                compiler_profile='gcc103', historical_config=False, unpatched=False))
        helper = dict(kind='reference-linked-helper-candidate', outcome='linked-helper-candidate',
            source_unchanged=True, controller_patches_unchanged=True, toolchain_unchanged=True,
            thermal_helper_compiled=True, inputs=dict(target='supply-bridge',
                revision=export.policy.REVISION, compiler_profile='gcc103', historical_config=True,
                unpatched=False, platform_helper=True, readonly_probe=False, pmu_probe=False,
                bootstrap_probe=False))
        linked = dict(kind='stock-target-reference-linked-mali', outcome='linked-stock-target-candidate',
            inputs_unchanged=True, original_kernel_unchanged=True, vendor_source_unchanged=True,
            toolchain_unchanged=True, crc_or_vermagic_rewritten=False,
            all_native_functions_and_direct_relocations_match=True, module_scaffold_matches=True)
        return native, helper, linked

    def reset_receipts(self):
        native,helper,linked=self.receipts()
        native.update(kind='g17-reset-refs-source-compile-only',
            reset_owned_reference_return_and_separate_retirement_wait_compiled=True,
            devfreq_lifecycle_and_reset_coordinator_compiled=True)
        native['inputs']['target']='g17-reset-refs'
        helper['devfreq_helper_compiled']=True;helper['inputs']['devfreq_helper']=True
        linked.update(native_target='g17-reset-refs',reset_reference_proof=dict(
            kind='reset-owned-reference-retirement-v1',driver_loading_allowed=False,hardware_accepted=False))
        return native,helper,linked

    def test_reset_kit_rejects_a_missing_helper_or_native_retirement_proof(self):
        rows=self.reset_receipts();self.assertEqual(export.validate_headers(*rows),'g17-reset-refs')
        for index,changes in ((0,{'devfreq_lifecycle_and_reset_coordinator_compiled':False}),
                (1,{'devfreq_helper_compiled':False}), (2,{'reset_reference_proof':None}),
                (2,{'native_target':'g17-counter-ack'}),
                (2,{'reset_reference_proof':dict(kind='other',driver_loading_allowed=False,hardware_accepted=False)})):
            with self.subTest(index=index,changes=changes),self.assertRaises(ValueError):
                altered=copy.deepcopy(rows);altered[index].update(changes);export.validate_headers(*altered)

    def test_diagnostic_source_cannot_be_relabelled_as_production_or_release(self):
        rows=self.reset_receipts();native,helper,linked=rows
        native['kind']='g17-reset-fault-source-compile-only';native['inputs']['target']='g17-reset-fault'
        native.update(diagnostic_only_not_production_profile=True,diagnostic_init_failure_compiled=True,
                      fault_hardware_accepted=False)
        linked.update(native_target='g17-reset-fault',diagnostic_only=True,reset_reference_proof=dict(
            kind='diagnostic-init-failure-retirement-v1',driver_loading_allowed=False,hardware_accepted=False))
        self.assertEqual(export.validate_headers(*rows),'g17-reset-fault')
        template=(export.policy.PROJECT/export.TEMPLATE).read_text()
        readme=export.render_readme(template,'g17-reset-fault')
        self.assertIn('--target g17-reset-fault',readme)
        self.assertIn('--diagnostic-fault',readme);self.assertIn('--devfreq-helper',readme)
        self.assertNotIn('--diagnostic-fault',export.render_readme(template,'g17-reset-refs'))
        for index,changes in ((0,dict(diagnostic_only_not_production_profile=False)),
                (0,dict(fault_hardware_accepted=True)),(1,dict(devfreq_helper_compiled=False)),
                (2,dict(diagnostic_only=False)),(2,dict(reset_reference_proof=dict(
                    kind='reset-owned-reference-retirement-v1',driver_loading_allowed=False,hardware_accepted=False)))):
            with self.subTest(index=index,changes=changes),self.assertRaises(ValueError):
                changed=copy.deepcopy(rows);changed[index].update(changes);export.validate_headers(*changed)

    def test_readme_rebuild_arguments_match_only_the_reviewed_target(self):
        template=(export.policy.PROJECT/export.TEMPLATE).read_text()
        old=export.render_readme(template,'g17-counter-ack');new=export.render_readme(template,'g17-reset-refs')
        self.assertIn('--target g17-counter-ack',old);self.assertNotIn('--devfreq-helper',old)
        self.assertIn('--target g17-reset-refs',new);self.assertIn('--devfreq-helper',new)
        for target in ('g17-devfreq-lifecycle','g17-managed','$(unreviewed)',None):
            with self.assertRaises(ValueError):export.render_readme(template,target)

    def test_export_requires_one_explicit_packaging_scope_before_io(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);output=root/'not-created'
            command=[sys.executable,str(export.policy.PROJECT/'chromium/scripts/export_g17_stock_source.py'),'export']
            for name in ('source-root','native-build','helper-build','stock-link','config'):
                command += ['--'+name,str(root/'unavailable')]
            command += ['--output',str(output)]
            for args in ([],['--runtime',str(root/'unavailable'),'--unpackaged-modules']):
                result=subprocess.run([*command,*args],capture_output=True,text=True,timeout=5)
                self.assertEqual(result.returncode,2,result.stderr);self.assertFalse(output.exists())

    def test_stock_headers_cannot_accept_managed_unfinished_or_forced_inputs(self):
        receipts = self.receipts()
        export.validate_headers(*receipts)
        for index, changes in ((0, {'kind':'private-coherent-managed-kernel'}),
                (0, {'outcome':'preparing'}), (1, {'thermal_helper_compiled':False}),
                (1, {'source_unchanged':False}), (2, {'crc_or_vermagic_rewritten':True}),
                (2, {'inputs_unchanged':False}),
                (2, {'all_native_functions_and_direct_relocations_match':False})):
            with self.subTest(index=index, changes=changes), self.assertRaises(ValueError):
                changed=copy.deepcopy(receipts);changed[index].update(changes)
                export.validate_headers(*changed)
        for index, changes in ((0, {'target':'g17-managed'}), (0, {'historical_config':True}),
                (0, {'revision':'0'*40}), (1, {'readonly_probe':True}),
                (1, {'platform_helper':False}), (1, {'compiler_profile':'clang18'})):
            with self.subTest(index=index, changes=changes), self.assertRaises(ValueError):
                changed=copy.deepcopy(receipts);changed[index]['inputs'].update(changes)
                export.validate_headers(*changed)

    def test_bound_files_reject_mutation_traversal_and_links(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);path=root/'source.c';path.write_text('// source\n')
            bindings={'source.c':export.policy.sha(path)}
            export.check_bound_files(root,bindings)
            with self.assertRaisesRegex(ValueError,'Changed'):
                export.check_bound_files(root,{'source.c':None})
            path.write_text('// changed\n')
            with self.assertRaisesRegex(ValueError,'Changed'):
                export.check_bound_files(root,bindings)
            for name in ('../source.c','/absolute','a/../source.c','./source.c'):
                with self.subTest(name=name), self.assertRaises(ValueError):
                    export.check_bound_files(root,{name:bindings['source.c']})
            path.unlink();path.symlink_to('/dev/null')
            with self.assertRaisesRegex(ValueError,'regular'):
                export.check_bound_files(root,bindings)

    def test_bound_input_cannot_escape_through_a_parent_symlink(self):
        with tempfile.TemporaryDirectory() as directory:
            parent=Path(directory);root=parent/'kit';root.mkdir()
            outside=parent/'outside';outside.mkdir();(outside/'source.c').write_text('// source\n')
            (root/'alias').symlink_to(outside,target_is_directory=True)
            with self.assertRaisesRegex(ValueError,'outside'):
                export.check_bound_files(root,{'alias/source.c':export.policy.sha(outside/'source.c')})

    def test_export_does_not_promote_itself_or_ignore_payload_mutation(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);manifest=root/'SOURCE-MANIFEST.json'
            row=dict(kind=export.KIND,payload={},**{key:False for key in export.FALSE_GATES})
            for key in export.FALSE_GATES:
                manifest.write_text(json.dumps(dict(row,**{key:True})))
                with self.subTest(key=key),self.assertRaisesRegex(ValueError,'not binary'):
                    export.verify(root)
            manifest.write_text(json.dumps(row));(root/'unlisted.c').write_text('// extra\n')
            with self.assertRaisesRegex(ValueError,'payload hash'):
                export.verify(root)

    def test_original_notice_is_preserved_without_extending_license_grants(self):
        prefix=b'// SPDX-License-Identifier: GPL-2.0\n/* (C) ARM\n * retained notice\n */'
        row=export.notice(prefix+b'\n#include <old>\n',prefix+b'\n#include <new>\n')
        self.assertTrue(row['original_notice_preserved'])
        self.assertFalse(row['exception_extended'])
        with self.assertRaisesRegex(ValueError,'notice'):
            export.notice(prefix,prefix.replace(b'ARM',b'other'))
        export.notice(None,b'// SPDX-License-Identifier: GPL-2.0-only\n/* new */\n')
        with self.assertRaisesRegex(ValueError,'GPL'):
            export.notice(None,b'// no grant\n')


@unittest.skipUnless(ARCHIVE, 'Actual stock source archive is an explicit input')
class GeneratedStockSourceTests(unittest.TestCase):
    def test_standalone_archive_verifies_then_rejects_mutation_and_promotion(self):
        with tempfile.TemporaryDirectory(prefix='stock-source-offline-') as directory:
            root=Path(directory);kit=root/'kit';kit.mkdir();outside=root/'unrelated';outside.mkdir()
            with tarfile.open(ARCHIVE) as archive:
                members=archive.getmembers()
                self.assertTrue(all((member.isfile() or member.isdir()) and member.mode in (0o644,0o755)
                    for member in members))
                archive.extractall(kit,filter='data')
                # data_filter deliberately ignores directory permissions; restore
                # only the validated source modes, like GNU tar --same-permissions.
                for member in members:
                    (kit/export.relative(member.name)).chmod(member.mode)
            command=[sys.executable,'-B',str(kit/'chromium/scripts/export_g17_stock_source.py'),'verify',str(kit)]
            env={key:value for key,value in os.environ.items() if not key.startswith(('PYTHONPATH','GIT_'))}
            env.update(PYTHONNOUSERSITE='1',GIT_NO_LAZY_FETCH='1')
            result=subprocess.run(command,cwd=outside,env=env,text=True,capture_output=True,timeout=300)
            self.assertEqual(result.returncode,0,result.stderr)
            data=json.loads(result.stdout)
            self.assertTrue(data['verified']);self.assertFalse(data['binary_release_accepted'])
            self.assertFalse(data['rebuild_accepted']);self.assertFalse(data['public_delivery_accepted'])
            manifest=kit/'SOURCE-MANIFEST.json';raw_manifest=manifest.read_bytes()
            current=json.loads(raw_manifest)
            if current['target']=='g17-reset-fault':
                self.assertTrue(data['diagnostic_only'])
                for changes in (dict(diagnostic_only=False),dict(runtime_module_binding='verified-runtime-files')):
                    manifest.write_text(json.dumps(dict(current,**changes)))
                    result=subprocess.run(command,cwd=outside,env=env,text=True,capture_output=True,timeout=30)
                    self.assertNotEqual(result.returncode,0)
                    self.assertIn('Diagnostic source',result.stderr)
                manifest.write_bytes(raw_manifest)
            config=kit/'config/mali.config';original=config.read_bytes()
            config.write_bytes(original+b'\n# changed\n')
            result=subprocess.run(command,cwd=outside,env=env,text=True,capture_output=True,timeout=30)
            self.assertNotEqual(result.returncode,0);self.assertIn('payload hash/mode mismatch',result.stderr)
            config.write_bytes(original)
            manifest=kit/'SOURCE-MANIFEST.json';data=json.loads(manifest.read_text())
            data['binary_release_accepted']=True;manifest.write_text(json.dumps(data))
            result=subprocess.run(command,cwd=outside,env=env,text=True,capture_output=True,timeout=30)
            self.assertNotEqual(result.returncode,0);self.assertIn('not binary/hardware',result.stderr)


if __name__=='__main__':
    unittest.main()
