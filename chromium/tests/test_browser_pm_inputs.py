# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Local PM admission tests: real policy, fixture files, explicit ABI/which IO."""
import ast
import contextlib
import copy
import hashlib
import json
import io
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import browser_pm_inputs as pm
import gpu_owner_inputs as gpu
from local_keyboard_fixture import install_local_keyboard
from launch_archive_fixture import bind_test_assets, snapshot_project, synthetic_build
import package_inputs
import package_launch
import pinyin_inputs

PROJECT = Path(__file__).resolve().parents[2]
REJECT = (AssertionError, ValueError, OSError, KeyError, TypeError)


class BrowserPMTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='browser-pm-admission-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.project = self.root/'project'
        for name in pm.binding_inputs():
            path = self.project/name
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(PROJECT/name, path)
        self.build = self.root/'build'
        self.build.mkdir(mode=0o700)
        self.compiler = self.root/'compiler'
        self.compiler.write_text('#!/bin/sh\nprintf "fixture clang 18\\n"\n')
        self.compiler.chmod(0o755)
        header = bytearray(64)
        header[:6] = b'\x7fELF\x02\x01'
        header[16:20] = b'\x03\x00\xb7\x00'
        self.binary = self.build/'pm-device-test'
        self.binary.write_bytes(header)
        self.binary.chmod(0o775)  # build_pm_actor's private output, not runtime mode.
        self.record = dict(command=pm.actor_command(self.project, self.binary),
            inputs={str(self.project/name): pm.sha(self.project/name) for name in pm.SOURCES},
            sha256=pm.sha(self.binary), compiler=dict(path=str(self.compiler),
                sha256=pm.sha(self.compiler), version='fixture clang 18\n'),
            physical_suspend_accepted=False, browser_suspend_accepted=False)
        self.receipt = self.build/'pm-device-build.json'
        self.save_record(self.record)
        self.stock = dict(kind=gpu.STOCK_POLICY, modules=gpu.pins(),
            source_delivery=dict(gpu.source_pins(), path=gpu.SOURCE_MANIFEST),
            hardware_fault_paths_accepted=False, public_release_accepted=False)
        self.which = patch.object(pm.shutil, 'which', return_value=str(self.compiler))
        self.which.start()
        self.addCleanup(self.which.stop)
        # Only the external ELF/ABI inspection is substituted; all hashes,
        # receipt/schema, command, source closure and compiler checks are real.
        self.abi = patch.object(pm, '_verify_abi')
        self.abi_mock = self.abi.start()
        self.addCleanup(self.abi.stop)

    def save_record(self, record):
        self.receipt.write_text(json.dumps(record, indent=3)+'\n\n')
        self.receipt.chmod(0o600)

    def candidate(self):
        return pm.candidate(self.build, self.stock, project=self.project)

    def test_actor_closure_is_exact_and_supervisor_heap_headers_stay_bound(self):
        self.assertEqual(pm._closure(self.project, (pm.SOURCES[0],)), set(pm.SOURCES[:-2]))
        heap = 'chromium/runtime/pen-system-heap-profile.h'
        self.assertNotIn(heap, pm.SOURCES)
        binding = pm.binding_inputs(self.project)
        self.assertEqual(binding[heap], pm.sha(self.project / heap))
        self.assertEqual(binding['chromium/runtime/pen-mali-profile.h'],
            pm.sha(self.project / 'chromium/runtime/pen-mali-profile.h'))

    def manifest(self):
        return dict(kind='private_experimental_runtime', release_accepted=False,
            engine='pen_browser', distribution_variant='gpu-private',
            platform=dict(available='cooperative'), gpu_kernel_policy=gpu.STOCK_POLICY,
            gpu_owner_protocol='native-v1', stock_gpu_inputs=copy.deepcopy(self.stock),
            launcher='native_supervisor', capture_policy='system-ask', mpp_backend='direct')

    def runtime(self):
        root = self.root/'runtime'
        root.mkdir()
        descriptor = self.candidate()
        pm.install(self.build, root, descriptor)
        manifest = self.manifest()
        inputs = pm.binding_inputs(self.project)
        manifest.update(browser_pm_diagnostic=descriptor, helper_inputs=inputs,
            launcher_inputs=dict(inputs, browser_pm_diagnostic=copy.deepcopy(descriptor)),
            helper_toolchain=dict(commands=[['clang++-18', pm.DEFINE,
                str(self.project/'chromium/runtime/pen-supervisor.cc'), '-o',
                str(root/'browser-supervisor')]]))
        manifest['files'] = [dict(path=name, sha256=pm.sha(root/name), bytes=(root/name).stat().st_size)
            for name in (pm.HELPER, pm.MARKER, pm.RECEIPT)]
        return root, manifest

    def verify(self, root, manifest, **kwargs):
        return pm.verify_runtime(root, manifest, project=self.project, **kwargs)

    def install_local_keyboard(self, root, manifest):
        install_local_keyboard(root, manifest)
        self.assertTrue(self.verify(root, manifest))

    def test_candidate_binds_full_inputs_compiler_elf_and_byte_exact_receipt(self):
        original = self.receipt.read_bytes()
        before = self.receipt.stat()
        descriptor = self.candidate()
        self.assertEqual(descriptor['receipt_sha256'], hashlib.sha256(original).hexdigest())
        self.assertEqual(descriptor['binary_sha256'], self.record['sha256'])
        self.assertEqual(descriptor['compiler'], self.record['compiler'])
        self.assertEqual(set(descriptor['inputs']), set(pm.SOURCES))
        root, manifest = self.runtime()
        self.assertTrue(self.verify(root, manifest))
        self.assertEqual((root/pm.RECEIPT).read_bytes(), original)
        self.assertEqual(self.receipt.read_bytes(), original)
        self.assertEqual(self.receipt.stat().st_mtime_ns, before.st_mtime_ns)
        for name, mode in ((pm.HELPER, 0o755), (pm.MARKER, 0o644), (pm.RECEIPT, 0o644)):
            self.assertEqual((root/name).stat().st_mode & 0o7777, mode)
        self.assertEqual((root/pm.MARKER).read_bytes(), b'pm-child-v1\n')

    def test_each_source_header_controller_and_abi_input_is_required_and_current(self):
        for name in pm.SOURCES:
            path = self.project/name
            original = path.read_bytes()
            for change in ('missing', 'tampered'):
                with self.subTest(source=name, change=change):
                    if change == 'missing':path.unlink()
                    else:path.write_bytes(original+b'\n')
                    with self.assertRaises(REJECT):self.candidate()
                    path.write_bytes(original)
            bad = copy.deepcopy(self.record)
            del bad['inputs'][str(path)]
            self.save_record(bad)
            with self.subTest(omitted=name), self.assertRaises(REJECT):self.candidate()
            self.save_record(self.record)

    def test_new_unreceipted_header_dependency_fails_even_if_source_hash_is_updated(self):
        path = self.project/'chromium/tests/pm_device_test.cc'
        path.write_bytes(path.read_bytes()+b'\n#include "new-pm-input.h"\n')
        (path.parent/'new-pm-input.h').write_text('// new dependency\n')
        bad = copy.deepcopy(self.record)
        bad['inputs'][str(path)] = pm.sha(path)
        self.save_record(bad)
        with self.assertRaises(REJECT):self.candidate()

    def test_malformed_missing_tampered_helper_and_receipt_fail(self):
        for path in (self.binary, self.receipt):
            original = path.read_bytes()
            for payload in (None, b'', b'{}', original+b'changed'):
                with self.subTest(path=path.name, payload=payload), self.assertRaises(REJECT):
                    if payload is None:path.unlink()
                    else:path.write_bytes(payload)
                    self.candidate()
                path.write_bytes(original)
        for key, value in (('command', []), ('inputs', {}), ('compiler', {}), ('sha256', '0'*64),
                ('physical_suspend_accepted', True), ('browser_suspend_accepted', True)):
            bad = copy.deepcopy(self.record);bad[key] = value
            self.save_record(bad)
            with self.subTest(key=key), self.assertRaises(REJECT):self.candidate()
        self.save_record(self.record)
        self.binary.write_bytes(b'not ELF')
        bad = dict(self.record, sha256=pm.sha(self.binary));self.save_record(bad)
        with self.assertRaises(REJECT):self.candidate()

    def test_compiler_hash_version_command_and_profile_cannot_be_forged(self):
        for fault in ('hash', 'version', 'path', 'command', 'extra-flag', 'extra-input'):
            bad = copy.deepcopy(self.record)
            if fault == 'hash':bad['compiler']['sha256'] = '0'*64
            elif fault == 'version':bad['compiler']['version'] += ' forged'
            elif fault == 'path':bad['compiler']['path'] = '/missing/compiler'
            elif fault == 'command':bad['command'][0] = 'other-clang'
            elif fault == 'extra-flag':bad['command'].insert(1, '-DFAULT=1')
            else:bad['inputs']['/unrelated/input'] = '0'*64
            self.save_record(bad)
            with self.subTest(fault=fault), self.assertRaises(REJECT):self.candidate()
        self.save_record(self.record)
        self.compiler.write_text('#!/bin/sh\nprintf "changed\\n"\n')
        with self.assertRaises(REJECT):self.candidate()

    def test_runtime_absence_stays_off_and_any_unmarked_payload_or_null_descriptor_fails(self):
        root = self.root/'empty';root.mkdir()
        self.assertFalse(self.verify(root, {}))
        for name in (pm.HELPER, pm.MARKER, pm.RECEIPT):
            path = root/name;path.parent.mkdir(parents=True, exist_ok=True)
            path.symlink_to('/missing-pm-payload')
            with self.subTest(name=name), self.assertRaises(REJECT):self.verify(root, {})
            path.unlink()
        for descriptor in (None, {}, 'pm-child-v1'):
            with self.subTest(descriptor=descriptor), self.assertRaises(REJECT):
                self.verify(root, dict(browser_pm_diagnostic=descriptor))

    def test_runtime_payload_marker_modes_and_descriptor_are_not_advisory(self):
        root, manifest = self.runtime()
        for name in (pm.HELPER, pm.MARKER, pm.RECEIPT):
            path = root/name;data = path.read_bytes();mode = path.stat().st_mode & 0o777
            for fault in ('missing', 'tampered', 'symlink', 'writable'):
                if fault == 'missing':path.unlink()
                elif fault == 'tampered':path.write_bytes(data+b'\n')
                elif fault == 'symlink':path.unlink();path.symlink_to(self.binary)
                else:path.chmod(mode | 0o020)
                with self.subTest(name=name, fault=fault), self.assertRaises(REJECT):self.verify(root, manifest)
                if path.is_symlink():path.unlink()
                path.write_bytes(data);path.chmod(mode)
        for key in manifest['browser_pm_diagnostic']:
            bad = copy.deepcopy(manifest);bad['browser_pm_diagnostic'][key] = None
            with self.subTest(descriptor=key), self.assertRaises(REJECT):self.verify(root, bad)

    def test_pm_inventory_cannot_omit_duplicate_or_misrepresent_payloads(self):
        root, manifest = self.runtime()
        for name in (pm.HELPER, pm.MARKER, pm.RECEIPT):
            for fault in ('missing', 'duplicate', 'hash', 'size'):
                bad = copy.deepcopy(manifest)
                row = next(row for row in bad['files'] if row['path'] == name)
                if fault == 'missing':bad['files'].remove(row)
                elif fault == 'duplicate':bad['files'].append(copy.deepcopy(row))
                elif fault == 'hash':row['sha256'] = '0'*64
                else:row['bytes'] += 1
                with self.subTest(name=name, fault=fault), self.assertRaises(REJECT):self.verify(root, bad)

    def test_scope_rejects_cpu_system_owned_legacy_fault_and_other_rendering_experiments(self):
        root, manifest = self.runtime()
        changes = dict(distribution_variant='cpu-clean', engine='content_shell',
            gpu_kernel_policy='existing-device-only', release_accepted=True,
            diagnostic_gpu_owner={}, mpp_cpu_output=True, mpp_cpu_cacheable=True,
            wayland_sync_file=True, wayland_frame_clock='monotonic-v1', rga_output='rga-copy-v1',
            visibility_transfer='worker-v1', visibility_reader='alpha-v2', visibility_gpu='gpu-v1',
            tile_raster_trial='cpu-tiles-v1', gbm_allocation_trace='bounded-v1', repaint_window_trial_ms=7)
        for key, value in changes.items():
            with self.subTest(key=key), self.assertRaises(REJECT):self.verify(root, dict(manifest, **{key:value}))
        for policy in ('stock-owned-diagnostic-fault-v1', 'legacy-diagnostic-autoload', 'not-packaged'):
            with self.subTest(policy=policy), self.assertRaises(REJECT):
                self.verify(root, dict(manifest, gpu_kernel_policy=policy))
        with self.assertRaises(REJECT):self.verify(root, manifest, diagnostic_gpu=True)
        for key in ('kind', 'modules', 'source_delivery'):
            bad = copy.deepcopy(self.stock);bad[key] = {}
            with self.subTest(stock=key), self.assertRaises(REJECT):
                pm.candidate(self.build, bad, project=self.project)

    def test_helper_and_launcher_hashes_and_exact_supervisor_define_are_required(self):
        root, manifest = self.runtime()
        for section in ('helper_inputs', 'launcher_inputs'):
            for name in pm.binding_inputs(self.project):
                bad = copy.deepcopy(manifest);bad[section][name] = '0'*64
                with self.subTest(section=section, name=name), self.assertRaises(REJECT):self.verify(root, bad)
        for flags in ([], ['-DPEN_BROWSER_PM_DIAGNOSTIC=0'], [pm.DEFINE, pm.DEFINE]):
            bad = copy.deepcopy(manifest)
            command = bad['helper_toolchain']['commands'][0]
            command[1:2] = flags
            with self.subTest(flags=flags), self.assertRaises(REJECT):self.verify(root, bad)
        bad = copy.deepcopy(manifest);bad['launcher_inputs'].pop('browser_pm_diagnostic')
        with self.assertRaises(REJECT):self.verify(root, bad)

    def test_assembly_cli_isolated_admission_precedes_build_lock_and_external_io(self):
        script = PROJECT/'chromium/assemble_runtime.py'
        base = ['--private', '--browser-pm-diagnostic', str(self.build), '--engine', 'pen_browser',
            '--platform', 'cooperative', '--stock-gpu-link', '/missing-link',
            '--stock-gpu-helper', '/missing-helper', '--stock-gpu-source', '/missing-source']
        for extra in (['--variant', 'cpu-clean'], ['--engine', 'content_shell'],
                ['--platform', 'exclusive'], ['--diagnostic-gpu-owner', '/fault'],
                ['--wayland-sync-file'], ['--cpu-tile-raster-trial'], ['--mpp-cpu-output']):
            with self.subTest(extra=extra), patch.object(sys, 'argv', [str(script), *base, *extra]), \
                    patch.object(subprocess, 'run') as run:
                with self.assertRaisesRegex(AssertionError, 'Browser PM'):runpy.run_path(str(script), run_name='__main__')
                run.assert_not_called()
        with patch.object(sys, 'argv', [str(script), *base[:7]]):
            with self.assertRaisesRegex(AssertionError, 'link/helper/source'):
                runpy.run_path(str(script), run_name='__main__')

    def test_actual_supervisor_command_enables_pm_only_on_explicit_assembly(self):
        script = PROJECT/'chromium/assemble_runtime.py'
        calls = [node for node in ast.walk(ast.parse(script.read_text())) if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name) and node.func.id == 'run_helper'
            and any(isinstance(child, ast.Constant) and child.value == 'chromium/runtime/pen-supervisor.cc'
                for child in ast.walk(node))]
        self.assertEqual(len(calls), 1)
        for enabled in (False, True):
            config = pm.SDKConfig(environ={'CHROMIUM_SDK_ROOT': '/fixture/sdk',
                'JSAPI_TOOLCHAIN_ROOT': '/fixture/gcc', 'CHROMIUM_CLANGXX': str(self.compiler)})
            namespace = dict(project=PROJECT, temporary=self.root, br=config.gcc,
                sdk=config.sysroot, clangxx=config.compiler(cxx=True),
                args=SimpleNamespace(wayland_sync_file=False, wayland_frame_clock=None),
                browser_pm_inputs={'explicit': True} if enabled else None, pm_supervisor_flags=pm.supervisor_flags)
            command = eval(compile(ast.Expression(calls[0].args[0]), str(script), 'eval'), namespace)
            self.assertEqual(command.count(pm.DEFINE), int(enabled))
            self.assertEqual(command[0], str(self.compiler))
            self.assertIn('--gcc-toolchain='+str(config.gcc), command)
            self.assertIn('--sysroot='+str(config.sysroot), command)

    def test_distribution_rejects_unmarked_pm_before_normal_or_fault_gpu_admission(self):
        from runtime_policy import verify_distribution
        root = self.root/'unmarked';root.mkdir()
        (root/pm.MARKER).write_text(pm.PROTOCOL+'\n')
        for diagnostic in (False, True):
            with self.subTest(diagnostic=diagnostic), self.assertRaisesRegex(AssertionError, 'Browser PM unmarked'):
                verify_distribution(root, {}, diagnostic_gpu=diagnostic)

    def test_launch_requires_explicit_bounded_diagnostics_without_override(self):
        manifest = dict(self.manifest(), browser_pm_diagnostic={'protocol': pm.PROTOCOL})
        values = dict(gpu_mode='auto', diagnostics=True, timeout=600, startup_override='')
        self.assertTrue(pm.verify_launch(manifest, **values))
        self.assertTrue(pm.verify_launch(manifest, **dict(values, gpu_mode='required', timeout=15)))
        for key, value in (('gpu_mode', 'off'), ('diagnostics', False),
                ('startup_override', 'auto'), *(('timeout', t) for t in (0, -1, 14, 601, True, float('inf'), float('nan'), '60'))):
            with self.subTest(key=key, value=value), self.assertRaises(REJECT):
                pm.verify_launch(manifest, **dict(values, **{key:value}))
        self.assertFalse(pm.verify_launch({}, **values))

    def test_amr_cli_rejects_before_staging(self):
        root, manifest = self.runtime()
        manifest['session_policy'] = 'lifetime-v1'
        (root/'session-policy').write_text('lifetime-v1\n')
        (root/'runtime-manifest.json').write_text(json.dumps(manifest))
        script = PROJECT/'chromium/build_miniapp.py'
        for flags in ([], ['--capture'],
                ['--diagnostics', '--diagnostic-timeout-seconds', '0'],
                ['--diagnostics', '--diagnostic-timeout-seconds', '601'],
                ['--diagnostics', '--gpu-mode', 'off'],
                ['--diagnostics', '--gpu-startup-override', 'auto']):
            with self.subTest(flags=flags), patch.object(sys, 'argv', [str(script), '--without-log-upload', '--runtime', str(root), *flags]), \
                    patch.object(subprocess, 'run') as run, patch('tempfile.mkdtemp') as stage:
                with self.assertRaisesRegex(AssertionError, 'Browser PM'):runpy.run_path(str(script), run_name='__main__')
                run.assert_not_called();stage.assert_not_called()

    def test_critical_launch_sources_cannot_change_during_runtime_validation(self):
        import package_launch
        root,manifest=self.runtime()
        self.install_local_keyboard(root, manifest)
        manifest['session_policy']='lifetime-v1'
        (root/'session-policy').write_text('lifetime-v1\n')
        (root/'runtime-manifest.json').write_text(json.dumps(manifest))
        for name in ('browser-supervisor','libexec/browser-spawn'):
            (root/name).write_bytes(b'fixture: external runtime validation boundary')
        jsapi=self.root/'jsapi.so';jsapi.write_bytes(b'fixture: external JSAPI validation boundary')
        critical=self.root/'critical-source'
        for name in package_launch.CRITICAL_SOURCES:
            path=critical/name;path.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(PROJECT/name,path)
        commands=[]
        def external(command,**kwargs):
            commands.append(command)
            if len(command)>1 and Path(command[1]).name=='verify_runtime.py':
                path=critical/'src/pages/frame/frame.vue'
                path.write_bytes(path.read_bytes()+b'\nchanged during validation\n')
        argv=[str(PROJECT/'chromium/build_miniapp.py'),'--without-log-upload','--runtime',str(root),'--jsapi',str(jsapi),
            '--package-root',str(self.root/'packages'),'--diagnostics','--diagnostic-timeout-seconds','15']
        with patch.object(sys,'argv',argv),patch.object(package_launch,'PROJECT',critical), \
                patch.object(subprocess,'run',side_effect=external), \
                patch('shutil.disk_usage',return_value=SimpleNamespace(free=4*1024**3)):
            with self.assertRaisesRegex(ValueError,'Critical launch source changed during runtime/JSAPI validation'):
                runpy.run_path(str(PROJECT/'chromium/build_miniapp.py'),run_name='__main__')
        self.assertTrue(any(len(command)>1 and Path(command[1]).name=='verify_runtime.py' for command in commands))
        self.assertFalse(any(Path(command[0]).name=='aiot-cli' for command in commands))

    def test_real_packaging_control_flow_retains_pm_receipt_and_records_descriptor(self):
        project = snapshot_project(self.root/'packaging-project')
        # PM's diagnostic actor sources are outside the production source closure.
        for name in pm.binding_inputs(self.project):
            target = project/name
            if not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(self.project/name, target)
        self.project = project
        self.record.update(command=pm.actor_command(project, self.binary),
            inputs={str(project/name): pm.sha(project/name) for name in pm.SOURCES})
        self.save_record(self.record)
        root, manifest = self.runtime()
        manifest['session_policy'] = 'lifetime-v1'
        (root/'session-policy').write_text('lifetime-v1\n')
        entries = {'assets/browser-runtime/'+row['path']:(root/row['path']).read_bytes()
            for row in manifest['files']}
        entries['assets/browser-runtime/session-policy'] = (root/'session-policy').read_bytes()
        synthetic_build(manifest, entries, project)
        bind_test_assets(self, manifest)
        manifest['helper_inputs'].update(pm.binding_inputs(project))
        executables = {'pen_browser', 'pen_state', 'browser-supervisor', 'libexec/browser-spawn'}
        for name, data in entries.items():
            relative = name.removeprefix('assets/browser-runtime/')
            target = root/relative
            if not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
                target.chmod(0o755 if relative in executables else 0o644)
        self.assertTrue(self.verify(root, manifest))
        pinyin_inputs.verify_package(root, manifest, project=project)
        (root/'runtime-manifest.json').write_text(json.dumps(manifest))
        jsapi = self.root/'jsapi.so';jsapi.write_bytes(b'fixture: external JSAPI validation boundary')
        jsapi_receipt = jsapi.parent/'build-manifest.json'
        subprocess.run(['node', str(project/'scripts/jsapi_manifest.mjs'), 'write', str(jsapi),
            str(jsapi_receipt), str(self.compiler)], check=True, capture_output=True, text=True)
        jsapi_build_text = jsapi_receipt.read_bytes()
        package_inputs.verify_builds(manifest, json.loads(jsapi_build_text), pm.sha(jsapi), project=project)
        original_manifest = (root/'runtime-manifest.json').read_bytes()
        original = self.receipt.read_bytes()
        script = project/'chromium/build_miniapp.py'
        commands = []
        run_external = subprocess.run
        def external(command, **kwargs):
            commands.append(command)
            if len(command) > 1 and Path(command[1]).name == 'jsapi_manifest.mjs':
                return run_external(command, **kwargs)
            if Path(command[0]).name == 'aiot-cli':
                stage = kwargs['cwd']
                package = json.loads((stage/'package.json').read_text())
                with zipfile.ZipFile(stage/package_launch.archive_filename(package['version']), 'w') as archive:
                    archive.writestr('manifest.json',json.dumps(dict(appid='8001237796221269',
                        appName=package['appName'], version=package['version'],
                        props=json.loads((stage/'src/app.json').read_text())['props'])))
                    archive.write(stage/'icon.png', 'icon.png')
                    for directory in ('assets', 'libs'):
                        for path in (stage/directory).rglob('*'):
                            if path.is_file():archive.write(path, path.relative_to(stage).as_posix())
        for mode in ('auto', 'required'):
            packages = self.root/('packages-'+mode)
            argv = [str(script), '--without-log-upload', '--runtime', str(root), '--jsapi', str(jsapi), '--package-root', str(packages),
                '--diagnostics', '--gpu-mode', mode, '--diagnostic-timeout-seconds', '15']
            with patch.object(sys, 'argv', argv), patch.object(subprocess, 'run', side_effect=external), \
                    patch.object(package_launch, 'PROJECT', project), patch.object(pinyin_inputs, 'PROJECT', project), \
                    patch('shutil.disk_usage', return_value=SimpleNamespace(free=4*1024**3)), \
                    contextlib.redirect_stdout(io.StringIO()):
                runpy.run_path(str(script), run_name='__main__')
            stage, = packages.iterdir()
            receipt = json.loads((stage/'package-receipt.json').read_text())
            self.assertEqual(receipt['browser_pm_diagnostic'], manifest['browser_pm_diagnostic'])
            self.assertEqual(receipt['local_keyboard'], manifest['local_keyboard'])
            self.assertEqual(receipt['browser_keyboard_renderer'], 'chromium')
            self.assertEqual(receipt['gpu_mode'], mode)
            self.assertIn('chromium/browser_pm_inputs.py', receipt['source_inputs'])
            archive_path = stage / package_launch.archive_filename(json.loads((project/'package.json').read_text())['version'])
            with patch.object(package_launch, 'PROJECT', project):
                contract=package_launch.verify_launch_archive(archive_path,receipt)
            self.assertEqual(contract['source_inputs'], package_inputs.source_inputs(project))
            self.assertIn('chromium/package_launch.py', receipt['source_inputs'])
            with zipfile.ZipFile(archive_path) as archive:
                self.assertEqual(archive.read(package_launch.JSAPI_RECEIPT_PATH), jsapi_build_text)
                packaged_runtime = json.loads(archive.read(package_launch.RUNTIME_MANIFEST_PATH))
                self.assertEqual(packaged_runtime['engine_build'], manifest['engine_build'])
                self.assertEqual(packaged_runtime['production_dependencies'], manifest['production_dependencies'])
                package_inputs.verify_builds(packaged_runtime, json.loads(jsapi_build_text),
                    pm.sha(jsapi), project=project)
                self.assertEqual(json.loads(archive.read('manifest.json'))['props']['browser_keyboard_renderer'], 'chromium')
                for name in manifest['local_keyboard']['payload']:
                    self.assertEqual(archive.read('assets/browser-runtime/'+name), (root/name).read_bytes())
                for name in ('icon.png', 'assets/licenses/pb-icon/LICENSE',
                        'assets/licenses/pb-icon/README.md'):
                    self.assertEqual((stage/name).read_bytes(), (project/name).read_bytes())
                    self.assertEqual(archive.read(name), (stage/name).read_bytes())
                    self.assertEqual(receipt['source_inputs'][name], pm.sha(project/name))
            self.assertEqual((stage/'assets/browser-runtime'/pm.RECEIPT).read_bytes(), original)
            self.assertEqual((root/pm.RECEIPT).read_bytes(), original)
            self.assertEqual((root/'runtime-manifest.json').read_bytes(), original_manifest)
            self.assertEqual(jsapi_receipt.read_bytes(), jsapi_build_text)
        validation = [command for command in commands if len(command) > 1 and Path(command[1]).name == 'verify_runtime.py']
        self.assertEqual(len(validation), 2)
        self.assertTrue(all(command[-1] == '--read-only' and '--diagnostic-gpu' not in command for command in validation))
        self.assertEqual(sum(len(command) > 1 and Path(command[1]).name == 'jsapi_manifest.mjs'
            for command in commands), 2)


if __name__ == '__main__':
    unittest.main()
