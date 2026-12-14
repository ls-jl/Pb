# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
import json
import ast
import copy
import hashlib
import mmap
import os
import re
import runpy
from pathlib import Path
import sys
import subprocess
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from build_paths import isolated_path
from runtime_policy import features,verify_distribution,verify_platform_package,REJECTED_WIDE_SCAN_BACKEND
from collect_gpu_scope import validate,checked_mappings,collect_rows,write_observation
from native_distribution_checks import valid_plugin_directory,check_clean_vpu
from frame_clock_policy import VERSION,PATCH,PATCH_SHA,verify_clock_launch,verify_clock_manifest
import pinyin_inputs


class RuntimeDistributionTests(unittest.TestCase):
    def test_stock_candidate_requires_sources_before_opening_build_inputs(self):
        from gpu_owner_inputs import candidate
        with self.assertRaisesRegex(AssertionError,'matching source kit'):
            candidate(Path('/missing-link'),Path('/missing-helper'),None)

    def test_stock_source_binding_rejects_forged_metadata_and_payload(self):
        from gpu_owner_inputs import verify_source_binding,source_pins,SOURCE_MANIFEST
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            with self.assertRaisesRegex(AssertionError,'source metadata'):
                verify_source_binding(root,{})
            metadata=dict(source_pins(),path=SOURCE_MANIFEST)
            with self.assertRaises(FileNotFoundError):verify_source_binding(root,metadata)
            path=root/SOURCE_MANIFEST;path.parent.mkdir(parents=True)
            path.write_text('{}');path.chmod(0o644)
            with self.assertRaisesRegex(AssertionError,'source manifest mismatch'):
                verify_source_binding(root,metadata)
            with self.assertRaisesRegex(AssertionError,'source metadata'):
                verify_source_binding(root,dict(metadata,path='../foreign'))

    def test_native_gpu_owner_requires_matching_marker_and_no_shell_owner(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);(root/'libexec').mkdir()
            manifest={'engine':'pen_browser','distribution_variant':'gpu-private',
                'runtime_features':features('gpu-private'),'gpu_kernel_policy':'existing-device-only',
                'gpu_owner_protocol':'native-v1'}
            (root/'runtime-capabilities').write_text('gpu-private\n')
            with self.assertRaises(FileNotFoundError):verify_distribution(root,manifest)
            marker=root/'gpu-owner-protocol';marker.write_text('native-v1\n');marker.chmod(0o644)
            worker=root/'libexec/pen-gpu-owner';worker.write_text('ELF verified separately');worker.chmod(0o755)
            verify_distribution(root,manifest)
            with self.assertRaisesRegex(AssertionError,'Unmarked native GPU owner'):
                verify_distribution(root,dict(manifest,gpu_owner_protocol=None))
            worker.chmod(0o777)
            with self.assertRaisesRegex(AssertionError,'Unsafe native GPU owner'):verify_distribution(root,manifest)
            worker.chmod(0o755)
            (root/'runtime').mkdir();legacy=root/'runtime/gpu-session.sh';legacy.touch()
            with self.assertRaisesRegex(AssertionError,'Shell GPU owner'):verify_distribution(root,manifest)
            legacy.unlink();marker.write_text('native-v2\n')
            with self.assertRaisesRegex(AssertionError,'marker mismatch'):verify_distribution(root,manifest)
            marker.write_text('native-v1\n')
            for changes in ({'gpu_owner_protocol':'v0'},{'engine':'content_shell'},{'distribution_variant':'cpu-clean'}):
                with self.subTest(changes=changes),self.assertRaisesRegex(AssertionError,'Invalid native GPU owner'):
                    verify_distribution(root,dict(manifest,**changes))

    def test_stock_gpu_policy_cannot_admit_a_legacy_owner_or_unpinned_module(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);(root/'libexec').mkdir()
            manifest={'engine':'pen_browser','gpu_kernel_policy':'stock-owned-development-v1'}
            with self.assertRaisesRegex(AssertionError,'native GPU owner'):verify_distribution(root,manifest)
            manifest.update(distribution_variant='gpu-private',runtime_features=features('gpu-private'),
                gpu_owner_protocol='native-v1')
            for name,value in (('gpu-owner-protocol','native-v1\n'),('libexec/pen-gpu-owner','fixture'),
                    ('runtime-capabilities','gpu-private\n'),('gpu-kernel-policy','stock-owned-development-v1\n')):
                path=root/name;path.write_text(value);path.chmod(0o644)
            with self.assertRaisesRegex(AssertionError,'Invalid stock GPU ownership'):verify_distribution(root,manifest)
            from gpu_owner_inputs import pins,STOCK_POLICY
            modules=pins()
            manifest['stock_gpu_inputs']=dict(kind=STOCK_POLICY,modules=modules,
                hardware_fault_paths_accepted=False,public_release_accepted=False)
            for name in modules:
                path=root/'gpu/modules/5.10.160'/name;path.parent.mkdir(parents=True,exist_ok=True)
                path.write_text('not the pinned ELF');path.chmod(0o644)
            with self.assertRaisesRegex(AssertionError,'module mismatch'):verify_distribution(root,manifest)
            manifest['stock_gpu_inputs']['public_release_accepted']=True
            with self.assertRaisesRegex(AssertionError,'gate misrepresented'):verify_distribution(root,manifest)

    def test_untimed_stock_gpu_still_requires_valid_keyboard_resources_before_staging(self):
        source=Path(__file__).resolve().parents[1]/'build_miniapp.py'
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);(root/'session-policy').write_text('lifetime-v1\n')
            (root/'runtime-manifest.json').write_text(json.dumps(dict(session_policy='lifetime-v1',
                distribution_variant='gpu-private',gpu_kernel_policy='stock-owned-development-v1')))
            for flags in ([],['--diagnostics','--diagnostic-timeout-seconds','0']):
                argv=[str(source),'--without-log-upload','--runtime',str(root),'--jsapi',str(root/'absent.so'),*flags]
                with self.subTest(flags=flags),patch.object(sys,'argv',argv),patch.object(subprocess,'run') as run,\
                        patch('tempfile.mkdtemp') as stage:
                    with self.assertRaisesRegex(AssertionError,'Reassemble Pen Browser with '+pinyin_inputs.VERSION):
                        runpy.run_path(str(source),run_name='__main__')
                    run.assert_not_called();stage.assert_not_called()

    def test_failed_visibility_scan_cannot_be_newly_packaged_by_flag_or_known_binary(self):
        verify_platform_package({})
        verify_platform_package({'platform':{'build':{'compile_command':['clang','-DPEN_VISIBILITY_WIDE_SCANNER=1']}}})
        for command in (['clang','-DPEN_VISIBILITY_WIDE_SCAN=1'],['clang','-DPEN_VISIBILITY_WIDE_SCAN'],
                ['clang','-D','PEN_VISIBILITY_WIDE_SCAN=0']):
            with self.subTest(command=command),self.assertRaisesRegex(AssertionError,'Rejected wide alpha'):
                verify_platform_package({'platform':{'build':{'compile_command':command}}})
        for manifest in ({'platform':{'build':{'backend_sha256':REJECTED_WIDE_SCAN_BACKEND}}},
                {'files':[{'path':'modules/pen-backend.so','sha256':REJECTED_WIDE_SCAN_BACKEND}]}):
            with self.subTest(manifest=manifest),self.assertRaisesRegex(AssertionError,'cannot be repackaged'):
                verify_platform_package(manifest)
        source=Path(__file__).resolve().parents[1]/'build_miniapp.py'
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);(root/'session-policy').write_text('lifetime-v1\n')
            (root/'runtime-manifest.json').write_text(json.dumps(dict(session_policy='lifetime-v1',
                distribution_variant='gpu-private',gpu_kernel_policy='existing-device-only',
                platform={'build':{'compile_command':['clang','-DPEN_VISIBILITY_WIDE_SCAN=1']}})))
            with patch.object(sys,'argv',[str(source),'--without-log-upload','--runtime',str(root),'--jsapi',str(root/'absent.so')]),\
                    patch.object(subprocess,'run') as run,patch('tempfile.mkdtemp') as stage:
                with self.assertRaisesRegex(AssertionError,'Rejected wide alpha'):runpy.run_path(str(source),run_name='__main__')
                run.assert_not_called();stage.assert_not_called()

    def test_native_capture_requires_a_matching_marker_and_production_embedder(self):
        self.assertTrue(features('gpu-private',capture=True)['native_capture_consent'])
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            manifest={'engine':'pen_browser','platform':{'available':'cooperative'},'capture_policy':'system-ask'}
            with self.assertRaisesRegex(AssertionError,'Capture policy marker'):verify_distribution(root,manifest)
            marker=root/'capture-policy';marker.write_text('system-ask-v1\n');marker.chmod(0o644)
            verify_distribution(root,manifest)
            manifest.update(distribution_variant='gpu-private',runtime_features=features('gpu-private',capture=True))
            (root/'runtime-capabilities').write_text('gpu-private\n')
            verify_distribution(root,manifest)
            with self.assertRaisesRegex(AssertionError,'capability metadata'):
                verify_distribution(root,dict(manifest,runtime_features=features('gpu-private')))
            for value in ('unknown','ask',True,None):
                with self.subTest(value=value),self.assertRaises(AssertionError):
                    verify_distribution(root,dict(manifest,capture_policy=value))
            marker.write_text('system-ask-v0\n')
            with self.assertRaisesRegex(AssertionError,'capture marker'):verify_distribution(root,manifest)
            marker.write_text('system-ask-v1\n');marker.chmod(0o666)
            with self.assertRaisesRegex(AssertionError,'capture marker'):verify_distribution(root,manifest)
            marker.chmod(0o644)
            with self.assertRaisesRegex(AssertionError,'production|cooperative'):verify_distribution(root,dict(manifest,engine='content_shell'))
            marker.unlink();target=root/'target';target.write_text('system-ask-v1\n');marker.symlink_to(target)
            with self.assertRaisesRegex(AssertionError,'Capture policy marker'):verify_distribution(root,manifest)

    def test_encoder_requires_explicit_direct_capability_and_canonical_payload(self):
        self.assertTrue(features('cpu-clean','direct',True)['direct_mpp_encoder'])
        with self.assertRaises(AssertionError):features('cpu-clean','legacy',True)
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);(root/'lib').mkdir()
            manifest={'engine':'pen_browser','platform':{'available':'cooperative'},
                'mpp_backend':'direct','direct_mpp_inputs':{'fixture':True}}
            (root/'mpp-backend').write_text('direct\n')
            for name in ('libpen_mpp.so.1','librockchip_mpp.so.1'):(root/'lib'/name).touch()
            def files():manifest['files']=[{'path':p.relative_to(root).as_posix()} for p in root.rglob('*') if p.is_file()]
            files();verify_distribution(root,manifest)
            (root/'lib/libpen_mpp_encoder.so.1').touch()
            with self.assertRaisesRegex(AssertionError,'Encoder library'):verify_distribution(root,manifest)
            manifest['mpp_encoder_inputs']={'fixture':True};files()
            with self.assertRaisesRegex(AssertionError,'Encoder marker'):verify_distribution(root,manifest)
            (root/'mpp-encoder').write_text('h264\n');files();verify_distribution(root,manifest)
            # Historical ABI 1 is readable, but cannot become a new package.
            with self.assertRaisesRegex(AssertionError,'encoder ABI'):verify_platform_package(manifest)
            (root/'mpp-encoder').write_text('h265\n')
            with self.assertRaisesRegex(AssertionError,'encoder marker'):verify_distribution(root,manifest)
            manifest['mpp_encoder_inputs']={}
            with self.assertRaisesRegex(AssertionError,'encoder capability'):verify_distribution(root,manifest)

    def test_encoder_abi_two_paths_reject_old_mixed_and_unversioned_payload(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);(root/'lib').mkdir()
            manifest={'engine':'pen_browser','platform':{'available':'cooperative'},
                'mpp_backend':'direct','direct_mpp_inputs':{'fixture':True},
                'mpp_encoder_inputs':{'inputs':{'encoder_abi_version':2}}}
            (root/'mpp-backend').write_text('direct\n');(root/'mpp-encoder').write_text('h264\n')
            for name in ('libpen_mpp.so.1','librockchip_mpp.so.1','libpen_mpp_encoder.so.2'):
                (root/'lib'/name).touch()
            def files():manifest['files']=[{'path':p.relative_to(root).as_posix()} for p in root.rglob('*') if p.is_file()]
            files();verify_distribution(root,manifest);verify_platform_package(manifest)
            for name in ('libpen_mpp_encoder.so.1','libpen_mpp_encoder.so','libpen_mpp_encoder.so.3'):
                extra=root/'lib'/name;extra.touch();files()
                with self.subTest(extra=name),self.assertRaisesRegex(AssertionError,'Encoder library'):
                    verify_distribution(root,manifest)
                extra.unlink()
            (root/'lib/libpen_mpp_encoder.so.2').rename(root/'lib/libpen_mpp_encoder.so.1');files()
            with self.assertRaisesRegex(AssertionError,'Encoder library'):verify_distribution(root,manifest)
            manifest['mpp_encoder_inputs']['inputs']['encoder_abi_version']=1
            verify_distribution(root,manifest)
            with self.assertRaisesRegex(AssertionError,'encoder ABI'):verify_platform_package(manifest)
            for version in (None,True,'2',3):
                manifest['mpp_encoder_inputs']['inputs']['encoder_abi_version']=version
                with self.subTest(version=version),self.assertRaisesRegex(AssertionError,'encoder ABI'):
                    verify_distribution(root,manifest)

    def test_new_native_gpu_policy_forbids_kernel_modules_and_loader_payload(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            manifest={'engine':'pen_browser','gpu_kernel_policy':'existing-device-only'}
            self.assertEqual(verify_distribution(root,manifest),'gpu-private')
            for name in ('gpu/modules/5.10.160/bifrost_kbase.ko','renamed.ko','runtime/gpu-runtime.sh'):
                path=root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text('fixture')
                with self.subTest(name=name),self.assertRaises(AssertionError):verify_distribution(root,manifest)
                path.unlink()
            for value in ('legacy-diagnostic-autoload','unknown',None,True):
                with self.subTest(value=value),self.assertRaises(AssertionError):
                    verify_distribution(root,dict(manifest,gpu_kernel_policy=value))
            # Read-only verification of immutable legacy manifests stays possible;
            # the packaging entry below refuses them for new GPU AMRs.
            self.assertEqual(verify_distribution(root,{'engine':'pen_browser'}),'gpu-private')

    def test_packaging_refuses_legacy_gpu_before_external_commands_or_staging(self):
        source=Path(__file__).resolve().parents[1]/'build_miniapp.py'
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);(root/'session-policy').write_text('lifetime-v1\n')
            for policy in (None,'legacy-diagnostic-autoload','unknown'):
                manifest={'session_policy':'lifetime-v1','distribution_variant':'gpu-private'}
                if policy is not None:manifest['gpu_kernel_policy']=policy
                (root/'runtime-manifest.json').write_text(json.dumps(manifest))
                argv=[str(source),'--without-log-upload','--runtime',str(root),'--jsapi',str(root/'absent.so')]
                with self.subTest(policy=policy),patch.object(sys,'argv',argv),patch.object(subprocess,'run') as run:
                    with self.assertRaisesRegex(AssertionError,'existing-device-only'):runpy.run_path(str(source),run_name='__main__')
                    run.assert_not_called()

    def test_assembly_uses_the_platform_build_override_or_the_shared_default(self):
        source=Path(__file__).resolve().parents[1]/'assemble_runtime.py'
        tree=ast.parse(source.read_text())
        assignments=[node for node in ast.walk(tree) if isinstance(node,ast.Assign) and
            any(isinstance(target,ast.Name) and target.id=='stage' for target in node.targets)]
        self.assertEqual(len(assignments),1)
        expression=compile(ast.Expression(assignments[0].value),str(source),'eval')
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            for value in (None,'',str(root/'isolated platform')):
                environment={} if value is None else {'CHROMIUM_PLATFORM_OUTPUT':value}
                # Execute the production path expression, not a second resolver.
                class Environment:
                    environ=environment
                actual=eval(expression,{'Path':Path,'os':Environment,'root':root,'isolated_path':isolated_path})
                self.assertEqual(actual,(Path(value) if value else root/'platform-stage').resolve())

    def test_retired_begin_frame_runtime_is_never_repackaged(self):
        project=Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);(root/'session-policy').write_text('lifetime-v1\n')
            (root/'runtime-manifest.json').write_text(json.dumps(dict(session_policy='lifetime-v1',
                distribution_variant='gpu-private',gpu_kernel_policy='existing-device-only',wayland_begin_frames=True)))
            for extra in ([],['--capture'],['--diagnostics'],['--diagnostics','--diagnostic-timeout-seconds','0'],
                    ['--diagnostics','--capture','--diagnostic-timeout-seconds','600']):
                argv=[str(project/'build_miniapp.py'),'--without-log-upload','--runtime',str(root),'--jsapi',str(root/'absent.so'),*extra]
                with self.subTest(extra=extra),patch.object(sys,'argv',argv),patch.object(subprocess,'run') as run:
                    with self.assertRaisesRegex(AssertionError,'Retired Wayland BeginFrame experiment failed the animation gate'):
                        runpy.run_path(str(project/'build_miniapp.py'),run_name='__main__')
                    run.assert_not_called()

    def test_repaired_clock_requires_matching_source_binary_and_bounded_gpu(self):
        source=dict(patches=[dict(file=PATCH,sha256=PATCH_SHA)])
        manifest=dict(wayland_frame_clock=VERSION,engine='pen_browser',platform=dict(available='cooperative'),
            distribution_variant='gpu-private',source=source,unstripped_content_sha256='fixture-engine',
            engine_build=dict(kind='completed_engine_build_v1',engine='pen_browser',
                inputs=dict(source_inputs=hashlib.sha256(json.dumps(source,indent=2).encode()).hexdigest()),
                outputs=dict(pen_browser='fixture-engine')))
        verify_clock_launch(manifest,'auto',True,600)
        for key,value in (('wayland_frame_clock',True),('engine','content_shell'),('platform',dict(available='exclusive')),
                ('distribution_variant','cpu-clean'),('wayland_sync_file',True),('wayland_begin_frames',True),
                ('source',dict(patches=[])),('unstripped_content_sha256','old-engine')):
            with self.subTest(key=key),self.assertRaises(AssertionError):verify_clock_manifest(dict(manifest,**{key:value}))
        for gpu,diagnostics,timeout,override in (('off',True,600,''),('auto',False,600,''),('auto',True,0,''),('auto',True,600,'off')):
            with self.subTest(gpu=gpu,diagnostics=diagnostics,timeout=timeout,override=override),self.assertRaises(AssertionError):
                verify_clock_launch(manifest,gpu,diagnostics,timeout,override)
        # Even consistently rehashed metadata cannot admit the unpatched engine.
        for patches in ([],[dict(file=PATCH,sha256='old')],[source['patches'][0],source['patches'][0]]):
            altered=copy.deepcopy(manifest);altered['source']['patches']=patches
            altered['engine_build']['inputs']['source_inputs']=hashlib.sha256(json.dumps(altered['source'],indent=2).encode()).hexdigest()
            with self.assertRaisesRegex(AssertionError,'repair is missing'):verify_clock_manifest(altered)
        project=Path(__file__).resolve().parents[1]
        for extra in (['--variant','cpu-clean','--engine','pen_browser','--platform','cooperative'],
                ['--engine','content_shell'],['--engine','pen_browser','--platform','cooperative','--wayland-sync-file']):
            result=subprocess.run([sys.executable,str(project/'assemble_runtime.py'),'--private',
                '--wayland-frame-clock',VERSION,*extra],text=True,capture_output=True,timeout=10)
            self.assertNotEqual(result.returncode,0);self.assertIn('Clock trial requires isolated',result.stderr)
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);(root/'session-policy').write_text('lifetime-v1\n')
            (root/'runtime-manifest.json').write_text(json.dumps(dict(manifest,session_policy='lifetime-v1',gpu_kernel_policy='existing-device-only')))
            for extra in ([],['--capture'],['--diagnostics','--diagnostic-timeout-seconds','0'],
                    ['--diagnostics','--gpu-mode','off'],['--diagnostics','--gpu-startup-override','off']):
                argv=[str(project/'build_miniapp.py'),'--without-log-upload','--runtime',str(root),'--jsapi',str(root/'absent.so'),*extra]
                with self.subTest(extra=extra),patch.object(sys,'argv',argv),patch.object(subprocess,'run') as run:
                    with self.assertRaisesRegex(AssertionError,'bounded GPU diagnostics'):
                        runpy.run_path(str(project/'build_miniapp.py'),run_name='__main__')
                    run.assert_not_called()

    def test_clean_cpu_inventory_is_real_not_just_manifest_claims(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            (root/'runtime-capabilities').write_text('cpu-clean\n')
            manifest={'engine':'pen_browser','platform':{'available':'cooperative'},
                'distribution_variant':'cpu-clean','runtime_features':features('cpu-clean'),
                'files':[{'path':'runtime-capabilities'}]}
            self.assertEqual(verify_distribution(root,manifest),'cpu-clean')
            for relative in ('gpu/mali/lib/libEGL.so.1','renamed.ko','lib/libv4l-rkmpp.so','lib/librockchip_mpp.so.1',
                             'libexec/pen-gpu-probe','unlisted-file'):
                path=root/relative;path.parent.mkdir(parents=True,exist_ok=True);path.write_text('fixture')
                with self.subTest(path=relative),self.assertRaises(AssertionError):verify_distribution(root,manifest)
                path.unlink()
            manifest['runtime_features']['packaged_mali']=True
            with self.assertRaises(AssertionError):verify_distribution(root,manifest)
            manifest['runtime_features']=features('cpu-clean')
            (root/'runtime-capabilities').write_text('gpu-private\n')
            with self.assertRaises(AssertionError):verify_distribution(root,manifest)

    def test_legacy_private_variant_does_not_become_clean_cpu(self):
        self.assertEqual(verify_distribution(Path('/unused'),{}),'gpu-private')
        with self.assertRaises(AssertionError):features('unknown')

    def test_direct_runtime_rejects_a_legacy_plugin(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);(root/'lib').mkdir()
            (root/'runtime-capabilities').write_text('gpu-private\n')
            (root/'mpp-backend').write_text('direct\n')
            for name in ('libpen_mpp.so.1','librockchip_mpp.so.1'):(root/'lib'/name).touch()
            manifest={'engine':'pen_browser','platform':{'available':'cooperative'},'distribution_variant':'gpu-private',
                'runtime_features':features('gpu-private','direct'),'mpp_backend':'direct','direct_mpp_inputs':{'fixture':True}}
            manifest['files']=[{'path':p.relative_to(root).as_posix()} for p in root.rglob('*') if p.is_file()]
            self.assertEqual(verify_distribution(root,manifest),'gpu-private')
            (root/'mpp-cpu-output').write_text('shm\n')
            with self.assertRaisesRegex(AssertionError,'marker mismatch'):verify_distribution(root,manifest)
            manifest['mpp_cpu_output']=True
            manifest['files'].append({'path':'mpp-cpu-output'})
            self.assertEqual(verify_distribution(root,manifest),'gpu-private')
            (root/'mpp-cpu-cacheable').write_text('cached\n')
            with self.assertRaisesRegex(AssertionError,'cache marker'):verify_distribution(root,manifest)
            manifest['mpp_cpu_cacheable']=True;manifest['files'].append({'path':'mpp-cpu-cacheable'})
            self.assertEqual(verify_distribution(root,manifest),'gpu-private')
            (root/'mpp-cpu-cacheable').write_text('invalid\n')
            with self.assertRaisesRegex(AssertionError,'cache marker'):verify_distribution(root,manifest)
            (root/'mpp-cpu-cacheable').unlink();manifest['mpp_cpu_cacheable']=False
            manifest['files']=[row for row in manifest['files'] if row['path']!='mpp-cpu-cacheable']
            (root/'mpp-cpu-output').write_text('invalid\n')
            with self.assertRaisesRegex(AssertionError,'output marker'):verify_distribution(root,manifest)
            (root/'mpp-cpu-output').unlink();manifest['mpp_cpu_output']=False
            manifest['files']=[row for row in manifest['files'] if row['path']!='mpp-cpu-output']
            (root/'lib/libv4l-rkmpp.so').touch()
            with self.assertRaises(AssertionError):verify_distribution(root,manifest)
        self.assertEqual(features('cpu-clean','direct'),{'packaged_mali':False,'experimental_mpp_plugin':False,'direct_mpp':True})

    def test_clean_cpu_direct_vpu_is_explicit_and_never_allows_gpu_payload(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);(root/'lib').mkdir()
            (root/'runtime-capabilities').write_text('cpu-clean\n')
            (root/'mpp-backend').write_text('direct\n')
            for name in ('libpen_mpp.so.1','librockchip_mpp.so.1'):(root/'lib'/name).touch()
            manifest={'engine':'pen_browser','platform':{'available':'cooperative'},'distribution_variant':'cpu-clean',
                'runtime_features':features('cpu-clean','direct'),'mpp_backend':'direct','direct_mpp_inputs':{'fixture':True}}
            def inventory():manifest['files']=[{'path':p.relative_to(root).as_posix()} for p in root.rglob('*') if p.is_file()]
            inventory()
            with self.assertRaisesRegex(AssertionError,'requires shared-memory'):verify_distribution(root,manifest)
            (root/'mpp-cpu-output').write_text('shm\n');manifest['mpp_cpu_output']=True;inventory()
            self.assertEqual(verify_distribution(root,manifest),'cpu-clean')
            (root/'mpp-hevc').write_text('main8\n');inventory()
            with self.assertRaisesRegex(AssertionError,'HEVC marker'):verify_distribution(root,manifest)
            manifest['mpp_hevc']=True;manifest['runtime_features']=features('cpu-clean','direct',hevc=True)
            self.assertEqual(verify_distribution(root,manifest),'cpu-clean')
            (root/'mpp-hevc').write_text('main10\n')
            with self.assertRaisesRegex(AssertionError,'HEVC marker'):verify_distribution(root,manifest)
            (root/'mpp-hevc').unlink();manifest['mpp_hevc']=False
            manifest['runtime_features']=features('cpu-clean','direct');inventory()
            for relative in ('gpu/mali/lib/libEGL.so.1','modules/hidden.ko','lib/renamed/librockchip_mpp.so.1',
                    'runtime/gpu-session.sh','lib/libv4l-rkmpp.so'):
                path=root/relative;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(b'not allowed')
                inventory()
                with self.subTest(relative=relative),self.assertRaises(AssertionError):verify_distribution(root,manifest)
                path.unlink()

    def test_cpu_live_mapping_validation_catches_gpu_or_decoder_leaks(self):
        rows=[{'role':role,'mali_maps':[],'private_video_maps':[]} for role in ('browser','renderer','weston')]
        validate(rows,'cpu')
        for field in ('mali_maps','private_video_maps'):
            rows[0][field]=['unexpected-library']
            with self.assertRaises(ValueError):validate(rows,'cpu')
            rows[0][field]=[]

    def test_cpu_vpu_keeps_mpp_only_in_the_decoder_and_mali_nowhere(self):
        rows=[{'role':role,'mali_maps':[],'private_video_maps':
            ['/owned/lib/libpen_mpp.so.1','/owned/lib/librockchip_mpp.so.1'] if role=='gpu' else []}
            for role in ('browser','renderer','weston','gpu')]
        validate(rows,'cpu-vpu')
        for index,field,value in ((0,'mali_maps',['libmali.so.1']),
            (1,'private_video_maps',['/owned/lib/librockchip_mpp.so.1']),
            (3,'private_video_maps',[]),(3,'private_video_maps',['/owned/lib/libv4l-rkmpp.so'])):
            old=rows[index][field];rows[index][field]=value
            with self.subTest(index=index,field=field),self.assertRaises(ValueError):validate(rows,'cpu-vpu')
            rows[index][field]=old

    def test_framework_double_slashes_do_not_become_a_false_plugin_escape(self):
        work='/owned/8001237796221269/data/browser/chromium'
        self.assertTrue(valid_plugin_directory('/owned/8001237796221269//data//browser/chromium/disabled-video-plugins',work))
        self.assertFalse(valid_plugin_directory('/usr/lib/libv4l/plugins',work))
        self.assertFalse(valid_plugin_directory(work+'/../foreign',work))

    def test_released_scope_is_not_active_decoder_acceptance(self):
        rows=[{'role':role,'mali_maps':[],'private_video_maps':[]} for role in ('browser','renderer','weston','gpu')]
        validate(rows,'cpu-vpu-released','/owned')
        with self.assertRaises(ValueError):validate(rows,'cpu-vpu')
        rows[-1]['private_video_maps']=['/owned/lib/librockchip_mpp.so.1']
        validate(rows,'cpu-vpu-released','/owned')
        with self.assertRaises(ValueError):validate(rows,'cpu-vpu')
        for path in ('/external/lib/librockchip_mpp.so.1','/owned/lib/libv4l-rkmpp.so'):
            rows[-1]['private_video_maps']=[path]
            with self.assertRaises(ValueError):validate(rows,'cpu-vpu-released','/owned')
        rows[-1]['private_video_maps']=[];rows[0]['mali_maps']=['/lib/libmali.so.1']
        with self.assertRaises(ValueError):validate(rows,'cpu-vpu-released','/owned')

    def test_unreadable_maps_cannot_certify_no_gpu_libraries(self):
        self.assertEqual(len(checked_mappings('1000-2000 r-xp 00000000 00:00 123 /owned/pen_browser')),1)
        for raw in ('','cat: /proc/42/maps: No such file','connection closed'):
            with self.assertRaises(ValueError):checked_mappings(raw)

    def test_real_proc_records_use_lf_not_unicode_filename_separators(self):
        # Linux escapes LF in map filenames, but other Unicode/control
        # separators remain data. str.splitlines() incorrectly splits them.
        with tempfile.TemporaryDirectory() as temporary:
            for separator in ('\v','\f','\x1c','\x1d','\x1e','\x85','\u2028','\u2029'):
                path=Path(temporary)/('mapped-'+separator+'-frame')
                with path.open('w+b') as stream:
                    stream.truncate(mmap.PAGESIZE)
                    with mmap.mmap(stream.fileno(),mmap.PAGESIZE):
                        raw=Path('/proc/self/maps').read_bytes().decode('utf-8','surrogateescape')
                        self.assertIn(str(path),raw)
                        self.assertGreater(len(raw.splitlines()),len(raw.rstrip('\n').split('\n')))
                        self.assertEqual(len(checked_mappings(raw)),len(raw.rstrip('\n').split('\n')))
        line='1000-2000 r-xp 00000000 00:00 123 /owned/pen_browser'
        with self.assertRaises(ValueError):checked_mappings(line+'\n\n'+line)

    def test_legacy_android_anonymous_name_can_contain_literal_newlines(self):
        # Actual first-SKU prctl probe: old kernels retain the caller's pointer,
        # and unlike file paths, the name's LF is not escaped in proc maps.
        anonymous='1000-2000 ---p 00000000 00:00 0 [anon:pen-\nK\udce4\x7f]'
        library='2000-3000 r-xp 00000000 00:01 42 /owned/gpu/mali/lib/libmali.so.1'
        self.assertEqual(checked_mappings(anonymous+'\n'+library+'\n'),[anonymous,library])
        for raw in (anonymous[:-1],anonymous+'\ncat: read error',
                anonymous.replace('[anon:','/file-'),
                anonymous.replace('00:00 0','00:01 42'),
                anonymous[:-1]+'\n'+library+'\n]',
                '1000-2000 ---p 0 00:00 0 [anon:'+('x'*4097)+'\n]'):
            with self.subTest(raw=raw[:70]),self.assertRaises(ValueError):checked_mappings(raw)


class ScopeSnapshotTests(unittest.TestCase):
    def setUp(self):
        self.runtime='/userdisk/owned/runtime';self.observations=[];self.stat_reads={}
        self.roles={'10':'browser','11':'gpu','12':'renderer','13':'weston'}
        self.maps={};self.after={};self.memory={}
        for pid,role in self.roles.items():
            name='/gpu/mali/lib/libmali.so.1' if role in ('gpu','weston') else '/pen_browser'
            self.maps[pid]='1000-2000 r-xp 00000000 00:00 123 '+self.runtime+name
            self.memory[pid]='Pss: 42 kB\nSwapPss: 0 kB\nPrivate_Clean: 3 kB\nPrivate_Dirty: 39 kB'

    def adb(self,command):
        if command=='pidof pen_browser content_shell weston pen-vis-copy pen-alpha-reader':return ' '.join(self.roles)
        pid,kind=re.search(r'/proc/(\d+)/(stat|maps|smaps_rollup|exe|cmdline)',command).groups()
        role=self.roles[pid]
        if kind=='exe':return self.runtime+('/weston' if role=='weston' else '/pen_browser')
        if kind=='cmdline':return 'pen_browser'+(' --type=gpu-process' if role=='gpu' else ' --type=renderer --num-raster-threads=2' if role=='renderer' else '')
        if kind=='maps':return self.maps[pid]
        if kind=='smaps_rollup':return self.memory[pid]
        self.stat_reads[pid]=self.stat_reads.get(pid,0)+1
        state,birth=self.after.get(pid,('S','99')) if self.stat_reads[pid]>1 else ('S','99')
        fields=[state]+['0']*20;fields[19]=birth
        return pid+' (worker (with space)) '+' '.join(fields)

    def test_actual_collector_keeps_valid_filename_separators_and_scoped_maps(self):
        self.maps['12']+='\n2000-3000 rw-s 0 00:00 124 /dev/shm/frame\vname'
        rows=collect_rows(self.adb,self.runtime,self.observations)
        validate(rows,'scoped',self.runtime)
        self.assertEqual(next(row for row in rows if row['role']=='renderer')['raster_threads'],2)
        observed=next(row for row in self.observations if row['pid']==12)
        self.assertEqual(observed['lf_records'],2)
        self.assertEqual(observed['legacy_splitlines_records'],3)
        self.assertEqual(observed['filename_separators'],{'0xb':1})
        self.assertTrue(all(row['phase']=='verified' and row['before']==row['after'] for row in self.observations))

    def test_census_race_skips_only_separately_confirmed_exit_before_identity(self):
        calls=[]
        def read(command,presence='absent',code=1):
            calls.append(command)
            if command.startswith('pidof '):return self.adb(command)+' 14'
            if command=='readlink /proc/14/exe':raise subprocess.CalledProcessError(code,['readlink'])
            if command.startswith('if test -d /proc/14;'):return presence
            return self.adb(command)
        rows=collect_rows(read,self.runtime,self.observations);validate(rows,'scoped',self.runtime)
        self.assertEqual({row['pid'] for row in rows},{10,11,12,13})
        self.assertEqual(self.observations[-1],dict(pid=14,phase='exited_before_identity',proc_directory_absent=True))
        for presence in ('present','','permission denied'):
            with self.subTest(presence=presence),self.assertRaises(subprocess.CalledProcessError):
                collect_rows(lambda command:read(command,presence),self.runtime,[])
        calls.clear()
        with self.assertRaises(subprocess.CalledProcessError):collect_rows(lambda command:read(command,code=255),self.runtime,[])
        self.assertFalse(any(command.startswith('if test -d /proc/14;') for command in calls))
        def empty(command):return '' if command=='readlink /proc/12/exe' else self.adb(command)
        with self.assertRaisesRegex(ValueError,'Unreadable executable'):collect_rows(empty,self.runtime,[])

    def test_disappearing_required_gpu_is_not_a_complete_scope_sample(self):
        def read(command):
            if command=='readlink /proc/11/exe':raise subprocess.CalledProcessError(1,['readlink'])
            if command.startswith('if test -d /proc/11;'):return 'absent'
            return self.adb(command)
        rows=collect_rows(read,self.runtime,[])
        with self.assertRaisesRegex(ValueError,'No complete live'):validate(rows,'scoped',self.runtime)

    def test_native_file_census_keeps_scope_and_identity_gates_without_text_fallback(self):
        def reader(pid,birth,exe):
            self.assertEqual(birth,'99')
            self.assertTrue(exe.startswith(self.runtime+'/'))
            path=self.runtime+('/gpu/mali/lib/libmali.so.1' if self.roles[pid] in ('gpu','weston') else '/pen_browser')
            return [path,'/memfd:label/gpu/mali/not-a-library'],{'consistent_passes':2,'mapping_count':2}
        def adb(command):
            self.assertFalse(command.endswith('/maps'),'Native census must not fall back to anonymous label text')
            return self.adb(command)
        rows=collect_rows(adb,self.runtime,self.observations,mapping_reader=reader)
        validate(rows,'scoped',self.runtime)
        self.assertTrue(all(row['mapping_snapshot']['consistent_passes']==2 for row in self.observations))
        def leak(pid,birth,exe):
            paths,meta=reader(pid,birth,exe)
            if pid=='12':paths.append(self.runtime+'/lib/libmali.so.1')
            return paths,meta
        with self.assertRaisesRegex(ValueError,'Mali leaked into renderer'):
            validate(collect_rows(adb,self.runtime,[],mapping_reader=leak),'scoped',self.runtime)
        def failure(*args):raise subprocess.CalledProcessError(1,['owned-probe'])
        with self.assertRaises(subprocess.CalledProcessError):collect_rows(adb,self.runtime,[],mapping_reader=failure)
        self.stat_reads={};self.after['12']=('S','100')
        with self.assertRaisesRegex(ValueError,'identity/liveness changed'):
            collect_rows(adb,self.runtime,[],mapping_reader=reader)

    def test_missing_or_unreadable_maps_still_fail_with_identity_context(self):
        for raw in ('','cat: permission denied','connection closed'):
            self.setUp();self.maps['12']=raw
            with self.subTest(raw=raw),self.assertRaisesRegex(ValueError,'pid=12 role=renderer birth=99'):
                collect_rows(self.adb,self.runtime,self.observations)
            self.assertEqual(self.observations[-1]['phase'],'maps')
            self.assertEqual(self.observations[-1]['after'],{'birth':'99','state':'S'})

    def test_real_collector_preserves_multiline_anon_record_and_scoped_library_checks(self):
        self.maps['12']+='\n2000-3000 ---p 0 00:00 0 [anon:pen-\nK\udce4\x7f]'
        rows=collect_rows(self.adb,self.runtime,self.observations)
        validate(rows,'scoped',self.runtime)
        sample=next(row for row in self.observations if row['pid']==12)
        self.assertEqual((sample['lf_records'],sample['parsed_records'],sample['multiline_anon_records']),(3,2,1))
        self.maps['12']+='\n3000-4000 r-xp 0 00:01 123 '+self.runtime+'/gpu/mali/lib/libmali.so.1'
        with self.assertRaisesRegex(ValueError,'Mali leaked into renderer'):
            validate(collect_rows(self.adb,self.runtime,[]),'scoped',self.runtime)

    def test_invalid_map_evidence_is_bounded_and_omits_filenames(self):
        self.maps['12']='\n'.join('broken /private/filename-'+str(n) for n in range(10))
        with self.assertRaisesRegex(ValueError,'pid=12 role=renderer'):
            collect_rows(self.adb,self.runtime,self.observations)
        evidence=self.observations[-1]['invalid_map_records']
        self.assertEqual(evidence['count'],10)
        self.assertEqual(len(evidence['examples']),4)
        self.assertEqual([row['index'] for row in evidence['examples']],list(range(4)))
        self.assertTrue(all(row['prefix']=='broken ' for row in evidence['examples']))
        self.assertNotIn('filename',json.dumps(evidence))

    def test_invalid_maps_capture_does_not_allow_a_sample_to_pass(self):
        self.maps['12']='invalid\nraw\udce4';captured=[]
        with self.assertRaisesRegex(ValueError,'pid=12 role=renderer'):
            collect_rows(self.adb,self.runtime,self.observations,
                lambda pid,raw,observation:captured.append((pid,raw,observation['phase'])))
        self.assertEqual(captured,[('12',self.maps['12'],'maps')])

    def test_raster_metadata_does_not_guess_missing_or_ambiguous_switches(self):
        for suffix,expected in (('',None),(' --num-raster-threads=3',3),
                (' --num-raster-threads',None),(' --num-raster-threads=9',None),
                (' --num-raster-threads=2 --num-raster-threads=3',None),
                (' --num-raster-threads=2 --num-raster-threads=invalid',None)):
            self.setUp();original=self.adb
            def adb(command):
                if command=="tr '\\000' ' ' < /proc/12/cmdline":return 'pen_browser --type=renderer'+suffix
                return original(command)
            rows=collect_rows(adb,self.runtime,self.observations)
            self.assertEqual(next(row for row in rows if row['role']=='renderer')['raster_threads'],expected)

    def test_reused_dead_or_suspended_process_is_not_accepted(self):
        for state,birth in (('S','100'),('Z','99'),('X','99'),('T','99'),('t','99')):
            self.setUp();self.after['12']=(state,birth)
            with self.subTest(state=state,birth=birth),self.assertRaisesRegex(ValueError,'identity/liveness changed') as failure:
                collect_rows(self.adb,self.runtime,self.observations)
            self.assertIn('before_birth=99 after_birth='+birth+' state='+state,str(failure.exception))
            self.assertEqual(self.observations[-1]['phase'],'identity')
            self.assertEqual(self.observations[-1]['after'],dict(birth=birth,state=state))

    def test_incomplete_memory_is_not_zero(self):
        self.memory['12']='Pss: 0 kB'
        with self.assertRaisesRegex(ValueError,'Incomplete process memory'):
            collect_rows(self.adb,self.runtime,self.observations)

    def test_failure_observation_is_private_and_cannot_replace_existing_evidence(self):
        with tempfile.TemporaryDirectory() as temporary:
            path=Path(temporary)/'observation.json'
            payload={'completed':False,'processes':[{'pid':12,'phase':'maps'}]}
            write_observation(path,payload)
            self.assertEqual(json.loads(path.read_text()),payload)
            self.assertEqual(path.stat().st_mode&0o777,0o600)
            with self.assertRaises(FileExistsError):write_observation(path,{'completed':True})
            link=Path(temporary)/'alias.json';link.symlink_to(path)
            with self.assertRaises(FileExistsError):write_observation(link,{'completed':True})
            self.assertEqual(json.loads(path.read_text()),payload)

    def test_real_cli_publishes_success_or_failure_and_refuses_overwrite_before_adb(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);responses={'uname -m':'aarch64',
                'pidof pen_browser content_shell weston pen-vis-copy pen-alpha-reader':' '.join(self.roles)}
            for pid in self.roles:
                for command in ('readlink /proc/'+pid+'/exe','cat /proc/'+pid+'/stat',
                    "tr '\\000' ' ' < /proc/"+pid+'/cmdline','cat /proc/'+pid+'/maps','cat /proc/'+pid+'/smaps_rollup'):
                    responses[command]=self.adb(command)
            data=root/'responses.json';data.write_text(json.dumps(responses))
            fake=root/'adb'
            fake.write_text('''#!/usr/bin/python3
import json,os,sys
from pathlib import Path
root=Path(os.environ['SCOPE_FIXTURE'])
with (root/'commands').open('a') as stream:stream.write(json.dumps(sys.argv[1:])+'\\n')
assert sys.argv[1:4]==['-s','fixture','shell']
print(json.loads((root/'responses.json').read_text())[sys.argv[4]])
''')
            fake.chmod(0o755)
            env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],SCOPE_FIXTURE=str(root))
            command=[sys.executable,str(Path(__file__).with_name('collect_gpu_scope.py')),
                '--serial','fixture','--runtime',self.runtime,'--scope','scoped','--observation-file']
            success=root/'success.json'
            result=subprocess.run(command+[str(success)],env=env,text=True,capture_output=True,timeout=10)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertTrue(json.loads(success.read_text())['completed'])
            self.assertEqual(len(json.loads(result.stdout)['processes']),4)
            responses['cat /proc/12/maps']='';data.write_text(json.dumps(responses))
            failure=root/'failure.json'
            result=subprocess.run(command+[str(failure)],env=env,text=True,capture_output=True,timeout=10)
            self.assertNotEqual(result.returncode,0)
            observed=json.loads(failure.read_text());self.assertFalse(observed['completed'])
            self.assertEqual(observed['error_type'],'ValueError')
            self.assertEqual(observed['processes'][-1]['pid'],12)
            self.assertEqual(observed['processes'][-1]['phase'],'maps')
            self.assertIn('pid=12 role=renderer birth=99',result.stderr)
            self.assertEqual(failure.stat().st_mode&0o777,0o600)
            raw_path=root/observed['processes'][-1]['invalid_maps_file']
            self.assertEqual(raw_path.read_bytes(),b'')
            self.assertEqual(raw_path.stat().st_mode&0o777,0o600)
            original=failure.read_bytes();commands=(root/'commands').read_bytes()
            result=subprocess.run(command+[str(failure)],env=env,text=True,capture_output=True,timeout=10)
            self.assertEqual(result.returncode,2)
            self.assertEqual(failure.read_bytes(),original)
            self.assertEqual((root/'commands').read_bytes(),commands)


class InstalledVpuCollectorTests(unittest.TestCase):
    def test_optional_native_encoder_and_hevc_are_not_mistaken_for_gpu_payload(self):
        runtime='/owned/runtime';work='/owned/work';plugin=work+'/disabled-video-plugins'
        for encoder in (False,True):
            for hevc in (False,True):
                manifest=dict(distribution_variant='cpu-clean',mpp_backend='direct',mpp_cpu_output=True,
                    mpp_hevc=hevc,runtime_features=features('cpu-clean','direct',encoder,hevc))
                if encoder:manifest['mpp_encoder_inputs']={'sealed':True}
                files=[runtime+'/pen_browser',runtime+'/mpp-backend',runtime+'/lib/libpen_mpp.so.1']
                if encoder:files += [runtime+'/mpp-encoder',runtime+'/lib/libpen_mpp_encoder.so.1']
                if hevc:files += [runtime+'/mpp-hevc']
                responses={'cat '+runtime+'/runtime-manifest.json':json.dumps(manifest),
                    'test -e '+runtime+'/gpu && echo leaked || echo absent':'absent',
                    'cat '+runtime+'/runtime-capabilities':'cpu-clean',
                    'cat '+runtime+'/mpp-backend':'direct','cat '+runtime+'/mpp-cpu-output':'shm',
                    'cat '+runtime+'/mpp-encoder':'h264','cat '+runtime+'/mpp-hevc':'main8',
                    'find '+runtime+' -type f':'\n'.join(files),
                    'cat '+work+'/chromium.log':'Pen distribution: variant=cpu-clean hardware_video=direct-mpp-candidate',
                    'cat '+work+'/gpu-profile':'cpu-off',
                    "tr '\\000' '\\n' < /proc/10/environ | sed -n 's/^LIBV4L2_PLUGIN_DIR=//p'":plugin,
                    'stat -c %a '+plugin:'700','find '+plugin+' -mindepth 1 -maxdepth 1 | wc -l':'0'}
                evidence={'media_gpu_scope':{'processes':[{'role':'browser','pid':10}]}}
                with self.subTest(encoder=encoder,hevc=hevc):
                    check_clean_vpu(responses.__getitem__,runtime,work,evidence)
                    self.assertFalse(evidence['clean_vpu_distribution']['installed_gpu_payload'])
                    for bad in (dict(manifest,runtime_features={**manifest['runtime_features'],'unknown':True}),
                            dict(manifest,mpp_hevc=not hevc)):
                        responses['cat '+runtime+'/runtime-manifest.json']=json.dumps(bad)
                        with self.assertRaises(AssertionError):check_clean_vpu(responses.__getitem__,runtime,work,evidence)
                    responses['cat '+runtime+'/runtime-manifest.json']=json.dumps(manifest)
                    responses['find '+runtime+' -type f']+='\n'+runtime+'/gpu/mali/lib/libmali.so.1'
                    with self.assertRaises(AssertionError):check_clean_vpu(responses.__getitem__,runtime,work,evidence)


if __name__=='__main__':unittest.main()
