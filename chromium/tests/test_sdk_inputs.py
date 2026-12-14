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
"""SDK relocation/provenance fixtures; no real SDK, build or device access."""
import contextlib
import ast
import importlib.util
import io
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sdk_config import SDKConfig
import browser_pm_inputs as pm

PROJECT = Path(__file__).resolve().parents[2]


class SDKInputsTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix='chromium-sdk-inputs-')
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.env = {name: value for name, value in os.environ.items()
            if not name.startswith(('CHROMIUM_', 'JSAPI_')) and name not in
            ('PROJECT_ROOT', 'BR_TOOLCHAIN', 'BR_SYSROOT', 'DEB_SYSROOT', 'DEVICE_CXX', 'CROSS_FILE', 'FULL_PREFIX')}
        self.env.update(CHROMIUM_WORK_ROOT=str(self.root/'work'),
            CHROMIUM_SDK_ROOT=str(self.root/'sdk with spaces'))

    def test_default_and_empty_values_select_independent_layout(self):
        for env in ({}, {'CHROMIUM_WORK_ROOT':'', 'CHROMIUM_SDK_ROOT':'', 'CHROMIUM_CLANGXX':''}):
            config = SDKConfig(environ=env)
            self.assertEqual(config.sdk, Path('/srv/Pb-build/sdk'))
            self.assertEqual(config.sysroot, config.sdk/'debian12-arm64')
            self.assertEqual(config.clangxx, 'clang++-18')

    def test_legacy_paths_and_aliases_are_rejected(self):
        old = Path('/srv')/'wpe-build'
        alias = self.root/'old-sdk-alias'
        alias.symlink_to(old, target_is_directory=True)
        for name, value in [('CHROMIUM_WORK_ROOT', old), ('CHROMIUM_SDK_ROOT', old/'sdk'),
                ('CHROMIUM_SOURCE', old/'research/chromium/chromium-150'),
                ('CHROMIUM_BUILD_ROOT', old/'host'), ('CHROMIUM_SDK_ROOT', alias/'sdk'),
                ('CHROMIUM_SOURCE', PROJECT.parent/'web_browser/chromium')]:
            with self.subTest(name=name, value=str(value)), self.assertRaisesRegex(ValueError, 'Legacy WPE'):
                SDKConfig(environ={name:str(value)})

    def test_host_override_selects_matching_weston_inputs(self):
        config = SDKConfig(environ={'CHROMIUM_BUILD_ROOT':str(self.root/'host tools')})
        self.assertEqual(config.weston_runtime, config.host/'device-stage')
        self.assertEqual(config.weston_headers, config.host/'weston-root/usr/include/libweston-10')
        self.assertFalse(config.host.exists())

    def test_work_root_relocates_all_defaults_without_writes(self):
        config = SDKConfig(environ={'CHROMIUM_WORK_ROOT':str(self.root/'unused')})
        self.assertEqual(config.sdk, config.work/'sdk')
        self.assertEqual(config.root, config.work/'Pb')
        self.assertEqual(config.weston_runtime, config.work/'host/device-stage')
        self.assertEqual(config.weston_headers, config.work/'host/weston-root/usr/include/libweston-10')
        self.assertFalse(config.work.exists())

    def test_media_overrides_base_and_base_overrides_sdk_root(self):
        env = dict(self.env, DEB_SYSROOT=str(self.root/'base-sysroot'),
            BR_TOOLCHAIN=str(self.root/'legacy-gcc'), JSAPI_TOOLCHAIN_ROOT=str(self.root/'base-gcc'),
            CHROMIUM_MEDIA_SYSROOT=str(self.root/'media-sysroot'), CHROMIUM_MEDIA_GCC=str(self.root/'media-gcc'))
        native, media = SDKConfig(environ=env), SDKConfig(media=True, environ=env)
        self.assertEqual(native.sysroot, Path(env['DEB_SYSROOT']))
        self.assertEqual(native.gcc, Path(env['JSAPI_TOOLCHAIN_ROOT']))
        self.assertEqual(media.sysroot, Path(env['CHROMIUM_MEDIA_SYSROOT']))
        self.assertEqual(media.gcc, Path(env['CHROMIUM_MEDIA_GCC']))
        env.pop('JSAPI_TOOLCHAIN_ROOT')
        self.assertEqual(SDKConfig(environ=env).gcc, Path(env['BR_TOOLCHAIN']))

    def test_shell_and_python_select_identical_base_paths(self):
        env = dict(self.env, BR_TOOLCHAIN=str(self.root/'external toolchain'))
        result = subprocess.check_output(['bash', '-c',
            'source "$1"; printf "%s\\n" "$CHROMIUM_PEN_ROOT" "$DEB_SYSROOT" "$BR_TOOLCHAIN"',
            'fixture', str(PROJECT/'scripts/build-env.sh')], env=env, text=True, timeout=10)
        config = SDKConfig(environ=env)
        self.assertEqual(result.splitlines(), [str(config.root), str(config.sysroot), str(config.gcc)])

    def test_real_cmake_configuration_matches_python_in_both_modes(self):
        env = dict(self.env, CHROMIUM_CLANG='/fixture/clang', CHROMIUM_CLANGXX='/fixture/clang++',
            CHROMIUM_MEDIA_SYSROOT=str(self.root/'media sysroot'), CHROMIUM_MEDIA_GCC=str(self.root/'media gcc'))
        for media in (False, True):
            config = SDKConfig(media=media, environ=env)
            output = self.root/'cmake-output'
            script = self.root/'fixture.cmake'
            toolchain = PROJECT/'chromium'/('media-toolchain.cmake' if media else 'toolchain.cmake')
            script.write_text('include("'+str(toolchain)+'")\nfile(WRITE "'+str(output)+'" '
                '"${CMAKE_SYSROOT}\\n${CMAKE_CXX_COMPILER_EXTERNAL_TOOLCHAIN}\\n'
                '${CMAKE_C_COMPILER}\\n${CMAKE_CXX_COMPILER}\\n")\n')
            subprocess.run(['cmake', '-P', str(script)], check=True, env=env, timeout=10)
            self.assertEqual(output.read_text().splitlines(),
                [str(config.sysroot), str(config.gcc), config.clang, config.clangxx])

    def test_generated_cross_file_is_parsed_by_real_meson(self):
        python = Path('/usr/bin/python3')
        if not python.is_file() or not shutil.which('meson'):
            self.skipTest('Meson parser unavailable')
        config = SDKConfig(environ=self.env)
        cross = self.root/'cross.ini'
        cross.write_text(config.meson_cross(device_cxx=self.root/'device cxx'))
        result = subprocess.check_output([str(python), '-c',
            'from mesonbuild.machinefile import parse_machine_files; import json,sys; '
            'print(json.dumps(parse_machine_files([sys.argv[1]],sys.argv[2])))',
            str(cross), str(self.root)], text=True, timeout=10)
        parsed = json.loads(result)
        self.assertIn('--sysroot='+str(config.sysroot), parsed['binaries']['cpp'])
        self.assertIn('--gcc-toolchain='+str(config.gcc), parsed['binaries']['c'])
        self.assertEqual(parsed['built-in options']['cpp_link_args'],
            ['-fuse-ld=lld-18', '-L'+str(self.root/'device cxx')])
        self.assertTrue(parsed['properties']['needs_exe_wrapper'])

    def test_direct_cmake_rejects_legacy_input_and_symlink_alias(self):
        old = Path('/srv')/'wpe-build'
        alias = self.root/'retired-root'
        alias.symlink_to(old, target_is_directory=True)
        script = self.root/'reject.cmake'
        script.write_text('include("'+str(PROJECT/'chromium/toolchain.cmake')+'")\n')
        for name, value in (('CHROMIUM_WORK_ROOT',old), ('DEB_SYSROOT',old/'sdk'),
                ('BR_TOOLCHAIN',alias), ('CHROMIUM_SDK_ROOT',PROJECT.parent/'web_browser')):
            env = dict(self.env, **{name:str(value)})
            result = subprocess.run(['cmake','-P',str(script)],env=env,
                text=True,capture_output=True,timeout=10)
            with self.subTest(name=name, value=value):
                self.assertNotEqual(result.returncode,0)
                self.assertIn('Legacy WPE',result.stderr)

    def test_compiler_record_preserves_cpp_driver_symlink_and_fails_missing_tool(self):
        compiler = self.root/'compiler'
        compiler.write_text('#!/bin/sh\nprintf "fixture compiler\\n"\n')
        compiler.chmod(0o755)
        alias = self.root/'clang++'
        alias.symlink_to(compiler)
        config = SDKConfig(environ=dict(self.env, CHROMIUM_CLANGXX=str(alias)))
        record = config.record(cxx=True)
        self.assertEqual(record['compiler']['path'], str(alias))
        self.assertEqual(record['compiler']['sha256'], pm.sha(compiler))
        self.assertEqual(record['compiler']['version'], 'fixture compiler\n')
        self.assertEqual(record['target_sysroot'], str(config.sysroot))
        self.assertEqual(record['gcc_toolchain'], str(config.gcc))
        with self.assertRaisesRegex(FileNotFoundError, 'Missing configured compiler'):
            SDKConfig(environ={'CHROMIUM_CLANGXX':str(self.root/'missing')}).compiler(cxx=True)

    def test_pm_actor_uses_native_not_media_overrides(self):
        env = dict(self.env, CHROMIUM_CLANGXX='/fixture/clang++', CHROMIUM_MEDIA_SYSROOT='/wrong/media')
        with patch.dict(os.environ, env, clear=True):
            command = pm.actor_command(PROJECT, self.root/'pm-device-test')
        config = SDKConfig(environ=env)
        self.assertEqual(command[0], config.clangxx)
        self.assertIn('--sysroot='+str(config.sysroot), command)
        self.assertIn('--gcc-toolchain='+str(config.gcc), command)
        self.assertNotIn('--sysroot=/wrong/media', command)

    def test_actual_direct_builder_records_selected_inputs_before_any_compilation(self):
        compiler = self.root/'clang'
        compiler.write_text('#!/bin/sh\nprintf "fixture compiler\\n"\n');compiler.chmod(0o755)
        env = dict(self.env, CHROMIUM_CLANG=str(compiler), CHROMIUM_CLANGXX=str(compiler),
            CHROMIUM_MEDIA_SYSROOT=str(self.root/'media sysroot'),
            CHROMIUM_MEDIA_GCC=str(self.root/'media gcc'))
        config = SDKConfig(media=True, environ=env)
        config.root.mkdir(parents=True)
        original_run = subprocess.run
        original_open = Path.open
        calls = []

        class StopBeforeBuild(Exception):
            pass

        def external(command, **options):
            if command == [str(compiler), '--version']:
                return original_run(command, **options)
            calls.append((command, options))
            raise StopBeforeBuild()

        def fixture_open(path, *args, **options):
            stream = original_open(path, *args, **options)
            if path == config.root/'build.lock':
                self.addCleanup(stream.close)
            return stream

        with patch.dict(os.environ, env, clear=True), patch('media_source.verify_checkout', return_value='a'*40), \
                patch('media_source.stage_mpp') as stage, \
                patch.object(Path, 'open', fixture_open), \
                patch.object(subprocess, 'run', side_effect=external), self.assertRaises(StopBeforeBuild):
            runpy.run_path(str(PROJECT/'chromium/build_direct_mpp.py'), run_name='__main__')
        records = list((config.root/'build').glob('direct-mpp-*/inputs.json'))
        self.assertEqual(len(records), 1)
        stage.assert_called_once_with(config.root/'sources/mpp', records[0].parent/'mpp-source')
        record = json.loads(records[0].read_text())
        self.assertEqual(record['sdk'], str(config.sysroot))
        self.assertEqual(record['gcc'], str(config.gcc))
        self.assertEqual(record['toolchain']['compiler']['path'], str(compiler))
        for name in ('sdk_config.py', 'toolchain.cmake', 'media-toolchain.cmake'):
            self.assertEqual(record['sources'][name], pm.sha(PROJECT/'chromium'/name))
        self.assertEqual(calls[0][0][0], 'cmake')
        self.assertEqual(calls[0][1]['env']['CHROMIUM_MEDIA_SYSROOT'], record['sdk'])
        self.assertEqual(calls[0][1]['env']['CHROMIUM_MEDIA_GCC'], record['gcc'])
        self.assertFalse(config.sdk.exists())

    def test_actual_pm_producer_and_admission_share_configured_command(self):
        from native_gpu_owner_trial import build_pm_actor
        compiler = self.root/'clang++'
        compiler.write_text('#!/bin/sh\nprintf "fixture compiler\\n"\n');compiler.chmod(0o755)
        env = dict(self.env, CHROMIUM_CLANGXX=str(compiler))
        output = Path(env['CHROMIUM_WORK_ROOT'])/'pm actor'
        output.mkdir(parents=True)
        original_run = subprocess.run
        calls = []

        def external(command, **options):
            if command == [str(compiler), '--version']:
                return original_run(command, **options)
            calls.append(command)
            if '-o' in command:
                Path(command[-1]).write_bytes(b'fixture external ELF inspection boundary')
            return subprocess.CompletedProcess(command, 0)

        with patch.dict(os.environ, env, clear=True), patch.object(subprocess, 'run', side_effect=external), \
                patch('shutil.disk_usage', return_value=shutil._ntuple_diskusage(100*1024**3, 0, 100*1024**3)):
            binary, record = build_pm_actor(output)
            self.assertEqual(record['command'], pm.actor_command(PROJECT, binary))
        self.assertEqual(record['command'], calls[0])
        self.assertEqual(record['compiler']['sha256'], pm.sha(compiler))
        self.assertEqual(record['compiler']['path'], str(compiler))
        self.assertEqual(record['inputs'], {str(PROJECT/name):pm.sha(PROJECT/name) for name in pm.SOURCES})
        self.assertFalse(SDKConfig(environ=env).sdk.exists())

    def test_existing_sdk_is_rejected_before_preflight_or_any_mutation(self):
        sdk = Path(self.env['CHROMIUM_SDK_ROOT'])
        sdk.mkdir()
        sentinel = sdk/'keep';sentinel.write_bytes(b'unchanged')
        result = subprocess.run(['bash', str(PROJECT/'scripts/prepare_sdk.sh')],
            env=self.env, text=True, capture_output=True, timeout=10)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Preserving existing SDK', result.stderr)
        self.assertEqual(list(sdk.iterdir()), [sentinel])
        self.assertEqual(sentinel.read_bytes(), b'unchanged')
        self.assertFalse(Path(self.env['CHROMIUM_WORK_ROOT']).exists())

    def test_native_owner_records_actual_configured_command_and_module(self):
        spec = importlib.util.spec_from_file_location('sdk_owner_builder',
            PROJECT/'chromium/scripts/build_native_gpu_owner.py')
        module = importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        compiler = self.root/'clang++'
        compiler.write_text('#!/bin/sh\nprintf "fixture compiler\\n"\n');compiler.chmod(0o755)
        env = dict(self.env, CHROMIUM_CLANGXX=str(compiler))
        commands = []
        original_run = subprocess.run

        def external(command, **options):
            if command == [str(compiler), '--version']:
                return original_run(command, **options)
            commands.append(command)
            if '-o' in command:
                Path(command[-1]).write_bytes(b'fixture ELF inspection boundary')
            return subprocess.CompletedProcess(command, 0)

        with patch.dict(os.environ, env, clear=True), patch.object(sys, 'argv', ['builder']), \
                patch.object(module.subprocess, 'run', side_effect=external), \
                contextlib.redirect_stdout(io.StringIO()):
            module.main()
        config = SDKConfig(environ=env)
        records = list((config.root/'native-gpu-owner').glob('*/build-manifest.json'))
        self.assertEqual(len(records), 1)
        record = json.loads(records[0].read_text())
        self.assertEqual(record['outcome'], 'built')
        self.assertEqual(record['command'], commands[0])
        self.assertIn('--sysroot='+str(config.sysroot), record['command'])
        self.assertEqual(record['sdk_inputs']['compiler']['path'], str(compiler))
        self.assertEqual(record['sources']['chromium/sdk_config.py'], pm.sha(PROJECT/'chromium/sdk_config.py'))
        self.assertFalse(config.sdk.exists())

    def test_webkit_only_packages_are_not_direct_sdk_requests(self):
        source = (PROJECT/'scripts/prepare_sdk.sh').read_text()
        for package in ('libsoup-3.0-dev', 'libenchant-2-dev', 'libwoff-dev', 'libsecret-1-dev',
                'libgcrypt20-dev', 'libtasn1-6-dev', 'libxml2-dev', 'libxslt1-dev', 'libopenjp2-7-dev', 'libepoxy-dev'):
            self.assertNotIn(package, source)
        for package in ('libglib2.0-dev', 'libdrm-dev', 'libgbm-dev', 'libwayland-dev',
                'libpixman-1-dev', 'wayland-protocols', 'libsqlite3-dev', 'libasound2-dev', 'libfreetype-dev'):
            self.assertIn(package, source)

    def test_shell_helper_uses_the_selected_buildroot_target(self):
        source = PROJECT/'chromium/assemble_runtime.py'
        calls = [node for node in ast.walk(ast.parse(source.read_text()))
                 if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                 and node.func.id == 'run_helper'
                 and any(isinstance(child, ast.Constant)
                         and child.value == 'chromium/runtime/pen-shell.c'
                         for child in ast.walk(node))]
        self.assertEqual(len(calls), 1)
        config = SDKConfig(environ=self.env)
        command = eval(compile(ast.Expression(calls[0].args[0]), str(source), 'eval'),
            dict(clang='/fixture/clang', sdk=config.sysroot, br=config.gcc,
                 project=PROJECT, temporary=self.root, weston_headers=config.weston_headers))
        self.assertIn('--target=aarch64-buildroot-linux-gnu', command)
        self.assertIn('--gcc-toolchain='+str(config.gcc), command)
        self.assertIn('--sysroot='+str(config.sysroot), command)


if __name__ == '__main__':
    unittest.main()
