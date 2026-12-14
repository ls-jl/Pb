# Copyright (c) 2026 ls-jl.
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#
# 本文件是 Pb 项目的一部分。
# 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
#
# This file is part of Pb.
# Choose GNU AGPL version 3 only, or separate written authorization
# from the applicable rightsholder(s), limited to the rights expressly granted.
#
# 第三方材料仍适用其原有许可。
# Third-party materials remain under their respective licenses.
"""Exercise explicit diagnostic launch and real CLI admission boundaries."""
import ast
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import runtime_policy
import mali_inputs
from gpu_owner_inputs import DIAGNOSTIC_POLICY
from test_gpu_stage import create_mali_stage
from local_keyboard_fixture import install_local_keyboard

PROJECT = Path(__file__).resolve().parents[2]


class DiagnosticPackagingTests(unittest.TestCase):
    def launch(self, **changes):
        from diagnostic_gpu_policy import verify_launch
        values = dict(enabled=True, gpu_mode='auto', diagnostics=True, capture=True, touch=True,
                      timeout=600, startup_override='',
                      test_url='http://127.0.0.1:49153/rotation-seat.html?gpu=1')
        values.update(changes)
        return verify_launch(self.manifest(), **values)

    def manifest(self):
        return dict(engine='pen_browser', distribution_variant='gpu-private',
                    platform=dict(available='cooperative'), gpu_kernel_policy=DIAGNOSTIC_POLICY,
                    gpu_owner_protocol='native-v1', capture_policy='deny',
                    diagnostic_gpu_owner=dict(path='share/licenses/pen-gpu-kernel/OWNER-BUILD.json',
                                              manifest_sha256='a'*64, binary_sha256='b'*64))

    def test_launch_requires_explicit_isolated_bounded_gpu_configuration(self):
        self.assertTrue(self.launch())
        for key, value in dict(enabled=False, gpu_mode='off', diagnostics=False, capture=False,
                               touch=False, timeout=0, startup_override='off',
                               test_url='https://example.test/').items():
            with self.subTest(key=key), self.assertRaises(AssertionError):
                self.launch(**{key:value})
        for timeout in (True, -1, 14, 601, 3600, '600'):
            with self.subTest(timeout=timeout), self.assertRaises(AssertionError):
                self.launch(timeout=timeout)

    def test_normal_launch_cannot_autodetect_or_relabel_diagnostic_payload(self):
        from diagnostic_gpu_policy import verify_launch
        arguments = dict(enabled=False, gpu_mode='auto', diagnostics=True, capture=True,
                         touch=True, timeout=600, startup_override='',
                         test_url='http://127.0.0.1:49153/rotation-seat.html?gpu=1')
        normal = dict(self.manifest(), gpu_kernel_policy='stock-owned-development-v1')
        with self.assertRaises(AssertionError):verify_launch(normal, **arguments)
        normal.pop('diagnostic_gpu_owner')
        self.assertFalse(verify_launch(normal, **arguments))
        with self.assertRaises(AssertionError):verify_launch(normal, **dict(arguments, enabled=True))

    def test_distribution_opt_in_selects_separate_verifier_not_normal_allowlist(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root/'runtime-capabilities').write_text('gpu-private\n')
            manifest = self.manifest()
            manifest.update(runtime_features=runtime_policy.features('gpu-private'))
            with patch('gpu_owner_inputs.verify_diagnostic_runtime') as diagnostic, \
                 patch('gpu_owner_inputs.verify_runtime', side_effect=AssertionError('normal refused')) as normal:
                with self.assertRaisesRegex(AssertionError, 'normal refused'):
                    runtime_policy.verify_distribution(root, manifest)
                diagnostic.assert_not_called()
                self.assertEqual(runtime_policy.verify_distribution(root, manifest, diagnostic_gpu=True), 'gpu-private')
                self.assertEqual(normal.call_count, 1)
                diagnostic.assert_called_once_with(root, manifest)
            with self.assertRaises(AssertionError):
                runtime_policy.verify_distribution(root, manifest, diagnostic_gpu='yes')

    def test_amr_cli_rejects_missing_opt_in_and_unbounded_gpu_before_staging(self):
        source = PROJECT/'chromium/build_miniapp.py'
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root/'session-policy').write_text('lifetime-v1\n')
            manifest = dict(self.manifest(), session_policy='lifetime-v1')
            (root/'runtime-manifest.json').write_text(json.dumps(manifest))
            accepted = ['--diagnostic-gpu', '--diagnostics', '--capture', '--touch',
                        '--diagnostic-timeout-seconds', '600', '--test-url',
                        'http://127.0.0.1:49153/rotation-seat.html?gpu=1']
            bad = ([], ['--diagnostic-gpu'],
                   accepted+['--diagnostic-timeout-seconds','0'], accepted+['--gpu-mode','off'])
            for flags in bad:
                argv = [str(source), '--runtime', str(root), '--jsapi', str(root/'missing.so'),
                        '--without-log-upload', *flags]
                with self.subTest(flags=flags), patch.object(sys, 'argv', argv), \
                     patch.object(subprocess, 'run') as run, patch('tempfile.mkdtemp') as stage:
                    with self.assertRaises(AssertionError):runpy.run_path(str(source), run_name='__main__')
                    run.assert_not_called();stage.assert_not_called()

    def test_amr_actual_validation_command_forwards_explicit_diagnostic_scope(self):
        source = PROJECT/'chromium/build_miniapp.py'
        class ValidationBoundary(Exception):pass
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);(root/'libexec').mkdir()
            (root/'session-policy').write_text('lifetime-v1\n')
            manifest = dict(self.manifest(), session_policy='lifetime-v1')
            install_local_keyboard(root, manifest)
            (root/'runtime-manifest.json').write_text(json.dumps(manifest))
            for name in ('browser-supervisor','libexec/browser-spawn','jsapi.so'):
                (root/name).write_bytes(b'External ELF validation boundary, not a runtime')
            argv=[str(source),'--runtime',str(root),'--jsapi',str(root/'jsapi.so'),'--without-log-upload',
                  '--diagnostic-gpu','--diagnostics','--capture','--touch','--test-url',
                  'http://127.0.0.1:49153/rotation-seat.html?gpu=1']
            with patch.object(sys,'argv',argv),patch.object(subprocess,'run',side_effect=ValidationBoundary) as run:
                with self.assertRaises(ValidationBoundary):runpy.run_path(str(source),run_name='__main__')
                command=run.call_args.args[0]
                self.assertEqual(Path(command[1]).name,'verify_runtime.py')
                self.assertEqual(command[-2:],['--read-only','--diagnostic-gpu'])

    def test_runtime_verifier_actual_cli_cannot_infer_diagnostics_from_metadata(self):
        source=PROJECT/'chromium/verify_runtime.py'
        class ValidationBoundary(Exception):pass
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);manifest=self.manifest()
            (root/'runtime-manifest.json').write_text(json.dumps(manifest))
            for flags,selected,experiment in (([],False,False),(['--diagnostic-gpu'],True,False),
                    (['--mali-experiment'],False,True),(['--diagnostic-gpu','--mali-experiment'],True,True)):
                with self.subTest(flags=flags),patch.object(sys,'argv',[str(source),str(root),'--read-only',*flags]), \
                     patch('runtime_policy.verify_distribution',side_effect=ValidationBoundary) as verify:
                    with self.assertRaises(ValidationBoundary):runpy.run_path(str(source),run_name='__main__')
                    verify.assert_called_once_with(root,manifest,diagnostic_gpu=selected,mali_experiment=experiment)

    def test_assembly_opt_in_requires_exact_owned_cohort_before_build_or_lock(self):
        source = PROJECT/'chromium/assemble_runtime.py'
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            stage, verifier_project = create_mali_stage(root)
            cohort = ['--stock-gpu-link','/missing/link','--stock-gpu-helper','/missing/helper',
                '--stock-gpu-source','/missing/source']
            cases = ((['--gpu-stage',str(stage),'--engine','pen_browser'], 'exact link/helper/source cohort'),
                (['--gpu-stage',str(stage),'--engine','content_shell',*cohort], 'requires cooperative GPU Pen Browser'),
                (['--variant','cpu-clean','--engine','pen_browser',*cohort], 'requires cooperative GPU Pen Browser'))
            for flags, reason in cases:
                argv = [str(source),'--private','--platform','cooperative','--diagnostic-gpu-owner','/missing',*flags]
                with self.subTest(flags=flags), patch.object(sys, 'argv', argv), \
                        patch.dict(os.environ, CHROMIUM_PEN_ROOT=str(root/'must-not-build')), \
                        patch.object(mali_inputs, 'PROJECT', verifier_project), \
                        patch.object(subprocess, 'run', wraps=subprocess.run) as run, \
                        patch('fcntl.flock') as lock:
                    with self.assertRaisesRegex(AssertionError,reason):
                        runpy.run_path(str(source), run_name='__main__')
                    lock.assert_not_called()
                    run.assert_not_called()
                self.assertFalse((root/'must-not-build').exists())


    def test_actual_assembly_publication_callback_keeps_stage_and_cache_scope(self):
        source=PROJECT/'chromium/assemble_runtime.py'
        tree=ast.parse(source.read_text())
        callbacks=[node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name=='verify_read_only']
        self.assertEqual(len(callbacks),1)
        for owner,experiment in ((None,False),(None,True),
                (self.manifest()['diagnostic_gpu_owner'],False),(self.manifest()['diagnostic_gpu_owner'],True)):
            namespace=dict(sys=sys,subprocess=subprocess,project=PROJECT,diagnostic_owner_inputs=owner,
                args=SimpleNamespace(mali_experiment=experiment))
            exec(compile(ast.Module(body=callbacks,type_ignores=[]),str(source),'exec'),namespace)
            with self.subTest(diagnostic=bool(owner),experiment=experiment),patch.object(subprocess,'run') as verify:
                for path in ('/stage/owned.staging','/cache/pen-test'):
                    namespace['verify_read_only'](Path(path))
                self.assertEqual(verify.call_count,2)
                for call,path in zip(verify.call_args_list,('/stage/owned.staging','/cache/pen-test')):
                    self.assertEqual(call.args[0],[sys.executable,str(PROJECT/'chromium/verify_runtime.py'),
                        path,'--read-only',*(['--diagnostic-gpu'] if owner else []),
                        *(['--mali-experiment'] if experiment else [])])
                    self.assertTrue(call.kwargs['check'])


if __name__ == '__main__':unittest.main()
