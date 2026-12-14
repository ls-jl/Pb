#!/usr/bin/env python3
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
"""Exercise the actual CLI against isolated source candidates; never skip gates."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


GATE = Path(__file__).with_name('check_standalone.py').resolve()
APP_ID = '8001237796221269'


class StandalonePolicyTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.root = self.base / 'source candidate'
        self.seed()

    def put(self, name, data):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(data, bytes):
            path.write_bytes(data)
        else:
            path.write_text(data, encoding='utf-8')
        return path

    def seed(self):
        self.package = {'appid': APP_ID, 'scripts': {
            'test': 'python3 scripts/fixture.py',
            'nested': 'npm run test && node "scripts/fixture with spaces.mjs"',
            'external': 'aiot-cli preview',
        }}
        self.put('package.json', json.dumps(self.package))
        self.put('src/app.json', json.dumps({'props': {'browser_engine': 'chromium'}}))
        self.put('scripts/fixture.py', 'print("local source fixture")\n')
        self.put('scripts/fixture with spaces.mjs', 'console.log("fixture")\n')
        for directory in ('embedder', 'media', 'encoder', 'shared', 'input-method'):
            source = f'chromium/{directory}/fixture.h' if directory == 'shared' else 'fixture.h'
            self.put(f'chromium/{directory}/fixture.h', '// source fixture\n')
            self.put(f'chromium/{directory}/overlay.json',
                     json.dumps({source: f'pen_browser/{directory}.h'}))

    def invoke(self, expected=True, contains=None, trace=None, root=None):
        command = [sys.executable, '-B', str(GATE), str(root or self.root), '--json']
        if trace is not None:
            command += ['--trace-log', str(trace)]
        result = subprocess.run(command, text=True, capture_output=True, timeout=15)
        self.assertIn(result.returncode, (0, 1), result.stdout + result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report['passed'], expected, report)
        self.assertEqual(result.returncode, 0 if expected else 1, report)
        if contains:
            self.assertIn(contains, '\n'.join(report['errors']), report)
        return report

    def test_valid_candidate_without_git_npm_sdk_or_runtime(self):
        report = self.invoke()
        self.assertGreater(report['files'], 8)
        self.assertEqual(report['opens'], 0)

    def test_old_host_build_dependency_is_rejected(self):
        for name, text in (
                ('scripts/build.sh', 'SDK=/srv/wpe-build/sdk\n'),
                ('chromium/toolchain.cmake', 'set(SDK /srv/wpe-build/sdk)\n'),
                ('chromium/sdk_config.py', 'root = Path("/srv/wpe-build")\n')):
            with self.subTest(name=name):
                self.put(name, text)
                self.invoke(False, 'legacy path')
                (self.root/name).unlink()

    def test_exact_rejection_line_is_not_a_file_exemption(self):
        line = "old_project = Path(__file__).resolve().parents[2] / 'web_browser'\n"
        self.put('chromium/sdk_config.py', line)
        self.invoke()
        self.put('chromium/sdk_config.py', line + 'sdk = Path("/srv/wpe-build/sdk")\n')
        self.invoke(False, 'legacy path')

    def test_missing_candidate_and_package_fail_not_skip(self):
        self.invoke(False, 'candidate directory missing', root=self.base / 'absent')
        (self.root / 'package.json').unlink()
        self.invoke(False, 'package.json')

    def test_invalid_or_duplicate_json_and_missing_scripts_fail(self):
        for value in ('{bad', '[]', '{"appid":"x","appid":"y"}',
                      json.dumps({'appid': APP_ID}), json.dumps({'appid': APP_ID, 'scripts': {}})):
            with self.subTest(value=value):
                self.put('package.json', value)
                self.invoke(False, 'package.json')

    def test_wrong_app_id_and_nonchromium_config_fail(self):
        self.package['appid'] = '8001779591038449'
        self.put('package.json', json.dumps(self.package))
        self.invoke(False, 'package appid')
        self.package['appid'] = APP_ID
        self.put('package.json', json.dumps(self.package))
        for engine in ('wpe', 'other', '', None):
            with self.subTest(engine=engine):
                self.put('src/app.json', json.dumps({'props': {'browser_engine': engine}}))
                self.invoke(False, 'default browser engine')
        self.put('src/app.json', json.dumps({'props': {}}))
        self.invoke()  # Absent engine is the Chromium-only API default.
        (self.root / 'src/app.json').unlink()
        self.invoke(False, 'src/app.json')

    def test_frontend_and_native_wpe_defaults_fail(self):
        for text in ("const engine = options.engine || 'wpe'\n",
                     'auto engine = getStringProperty(ctx, options, "engine", "wpe");\n',
                     "engine = 'wpe'\n"):
            with self.subTest(text=text):
                self.put('src/launcher.js', text)
                self.invoke(False, 'WPE default')

    def test_update_archive_rejections_do_not_allow_import_or_environment_reads(self):
        reviewed = ('if (item.first == "importWpeData" || item.first == "browser_import_wpe_data" ||\n'
                    'item.first == "import_wpe_data" || item.first == "CHROMIUM_WPE_IMPORT_MODE" ||\n'
                    'item.first == "WPE_IMPORT_MODE" || Obsolete(item.second)) return true;\n')
        path = self.put('chromium/embedder/pen_update_archive.cc', reviewed)
        self.invoke()
        for statement in ('getenv("WPE_IMPORT_MODE");\n',
                          'load_database("importWpeData");\n'):
            with self.subTest(statement=statement):
                path.write_text(reviewed + statement)
                self.invoke(False)

    def test_removed_trees_even_empty_or_symlink_fail(self):
        for name in ('wpe-drm', 'assets/wpe-runtime'):
            path = self.root / name
            path.mkdir(parents=True)
            self.invoke(False, 'removed tree still exists')
            path.rmdir()
            path.symlink_to(self.base / 'absent')
            self.invoke(False, 'removed tree still exists')
            path.unlink()

    def test_active_old_paths_fail_including_tests_and_extensionless_scripts(self):
        for name, text in (
                ('src/legacy.js', 'load("assets/wpe-runtime/run.sh")'),
                ('chromium/tests/test_dependency.py', 'read("../../wpe-drm/source.c")'),
                ('scripts/legacy.sh', '. ../web_browser/scripts/build-env.sh'),
                ('scripts/legacy.py', 'read("../web_browser_v2/WPE4YDPv2/src/app.json")'),
                ('scripts/legacy.py', 'read("/old/WPE4YDPv2/src/app.json")'),
                ('scripts/run', '#!/bin/sh\ncat /home/u/miniapp-projects/web_browser/source.c'),
                ('chromium/BUILD.gn', 'sources = [ "wpe-drm/source.cc" ]')):
            with self.subTest(name=name):
                path = self.put(name, text)
                self.invoke(False, 'legacy path')
                path.unlink()

    def test_legacy_environment_aliases_fail_in_source_and_tests(self):
        for name, text in (
                ('scripts/run.sh', 'export WPE_BUILD_ROOT=/tmp/output'),
                ('chromium/tests/test_input.py', 'sdk = os.getenv("WPE_SDK_ROOT")'),
                ('src/native.cc', 'setenv("WPE_VAR_DIR", workdir, 1);')):
            with self.subTest(name=name):
                path = self.put(name, text)
                self.invoke(False, 'legacy environment')
                path.unlink()

    def test_db_import_options_fail_in_production_and_active_trial_configuration(self):
        for token in ('importWpeData', 'browser_import_wpe_data', 'import_wpe_data',
                      'CHROMIUM_WPE_IMPORT_MODE', '--import-wpe-data'):
            with self.subTest(token=token):
                path = self.put('chromium/tests/ordinary_package_trial.py', f'option = "{token}"\n')
                self.invoke(False, 'DB import option')
                path.unlink()

    def test_historical_notices_patches_and_exact_negative_literals_are_allowed(self):
        evidence = 'wpe-drm/file.c assets/wpe-runtime/run.sh /miniapp-projects/web_browser/a WPE_BUILD_ROOT'
        for name in ('README.md', 'licenses/upstream/NOTICE', 'chromium/patches/change.patch',
                     'chromium/shared/source-origins.json',
                     'chromium/tests/fixtures/project-history-baselines.json'):
            self.put(name, evidence)
        self.put('scripts/test_build_environment.mjs', "    'WPE_WORK_ROOT', 'WPE_SDK_ROOT',\n")
        self.put('scripts/test_public_archive.mjs',
                 "  const blob = 'assets/wpe-runtime/gpu/mali/lib/libmali.so.1'\n")
        self.put('scripts/test_public_archive_policy.py',
                 "  'assets/wpe-runtime/gpu/modules/bifrost_kbase.ko',\n")
        self.put('scripts/test_display_resolver.mjs',
                 "assert.equal(Object.hasOwn(chromium, 'importWpeData'), false)\n")
        self.put('chromium/tests/test_package_gpu_default.py',
                 "for flag in ('--import-wpe-data', '--import-wpe-data=false'):\n"
                 "    self.assertFalse(hasattr(args, 'import_wpe_data'))\n")
        self.put('chromium/check.py', "assert not (root / 'assets/wpe-runtime').exists()\n"
                 "assert not list(runtime.rglob('*WPEWebKit*.so*'))\n")
        self.put('src/native.cc', 'if (engine == "wpe") return false;\n'
                 'if (pathExists(joinPath(runtime, "wpe-drm-minimal"))) return false;\n')
        self.invoke()
        self.put('scripts/test_build_environment.mjs', 'sdk = getenv("WPE_SDK_ROOT")\n')
        self.invoke(False, 'legacy environment')

    def test_optional_legacy_fixture_reads_are_not_forbidden_payload_exemptions(self):
        self.put('scripts/test_public_archive_policy.py',
                 "source = PROJECT / 'assets/wpe-runtime'\n")
        self.invoke(False, 'legacy path')

    def test_patch_added_code_cannot_restore_legacy_dependencies(self):
        for target, added, reason in (
                ('src/launch.cc', 'auto file = read("../web_browser/runtime");', 'legacy path'),
                ('tools/build.py', 'sdk = os.getenv("WPE_SDK_ROOT")', 'legacy environment'),
                ('BUILD.gn', 'sources = [ "wpe-drm/source.cc" ]', 'legacy path'),
                ('scripts/launch', '. ../web_browser/scripts/build-env.sh', 'legacy path'),
                ('wpe-drm/new.cc', 'int value = 0;', 'legacy patch destination')):
            with self.subTest(target=target):
                path = self.put('chromium/patches/new.patch',
                    f'diff --git a/{target} b/{target}\n--- a/{target}\n+++ b/{target}\n'
                    f'@@ -0,0 +1 @@\n+{added}\n')
                self.invoke(False, reason)
                path.unlink()

    def test_patch_context_deletions_notices_and_multiple_files(self):
        self.put('chromium/patches/history.patch',
            '--- a/src/launch.cc\n+++ b/src/launch.cc\n@@ -1,2 +1,2 @@\n'
            ' // Originally wpe-drm/launch.cc\n-read("../web_browser/file");\n'
            '+read("chromium/file");\n'
            '--- a/README.md\n+++ b/README.md\n@@ -0,0 +1 @@\n'
            '+Historical runtime assets/wpe-runtime is no longer used.\n'
            '--- a/licenses/NOTICE\n+++ b/licenses/NOTICE\n@@ -0,0 +1 @@\n'
            '+WPE source attribution: wpe-drm/file.cc\n')
        self.invoke()
        self.put('chromium/patches/multiple.diff',
            '--- a/src/a.cc\n+++ b/src/a.cc\n@@ -1 +1 @@\n--- old code\n+safe();\n'
            '--- a/src/b.cc\n+++ b/src/b.cc\n@@ -0,0 +1 @@\n'
            '+read("assets/wpe-runtime/run.sh");\n')
        self.invoke(False, 'added patch source')

    def test_quoted_patch_paths_are_checked(self):
        self.put('chromium/patches/quoted.patch',
            '--- "a/src/file name.cc"\n+++ "b/src/file name.cc"\n'
            '@@ -0,0 +1 @@\n+read("../web_browser/old.cc");\n')
        self.invoke(False, 'added patch source')
        self.put('chromium/patches/quoted.patch',
            '--- /dev/null\n+++ "b/wpe-drm/new.cc"\n@@ -0,0 +1 @@\n+safe();\n')
        self.invoke(False, 'legacy patch destination')

    def test_reviewed_removed_import_rejections_and_isolation_are_exact_not_file_exemptions(self):
        statements = {
            'chromium/embedder/pen_browser_main_parts.cc': [
                'if (command->HasSwitch("pen-import-wpe-db")) {',
                'startup_error_ = "--pen-import-wpe-db is no longer supported; WPE database import was removed";',
            ],
            'chromium/tests/test_production_embedder.py': [
                'gate = source.index(\'if (command->HasSwitch("pen-import-wpe-db"))\')',
                "self.assertIn('--pen-import-wpe-db is no longer supported', source)",
                'self.assertNotIn(\'GetSwitchValuePath("pen-import-wpe-db")\', source)',
            ],
            'chromium/tests/ordinary_package_trial.py': [
                "assert 'import_wpe_data' not in receipt and 'browser_import_wpe_data' not in props, \\",
            ],
            'chromium/tests/test_ordinary_package_trial.py': [
                "for target,key in (('receipt','import_wpe_data'),('props','browser_import_wpe_data')):",
                "for flag in ('--import-wpe-data','--import-wpe-data=false','--migration-actions',",
                "'--pen-import-wpe-db=/unused-legacy-database'):",
            ],
            'chromium/tests/test_session_lifetime.py': [
                "for index,option in enumerate(('--pen-import-wpe-db=/unused-legacy-database','--import-wpe-data')):",
            ],
            'chromium/tests/test_native_supervisor.py': [
                "'--pen-import-wpe-db=/unused-legacy-database',",
                "isolated_env = dict(env, CHROMIUM_VAR_DIR=str(isolated_var), CHROMIUM_WPE_IMPORT_MODE='auto')",
                "assert all(not any(arg.startswith('--pen-import-wpe-db') for arg in row) for row in rows)",
            ],
            'chromium/tests/test_profile_trial_preflight.py': [
                "'--migration-actions','--touch-actions','--rounds','2','--require-orderly-stop','--media-fixture-directory',str(root)],",
                "assert result.returncode==2 and 'unrecognized arguments: --migration-actions' in result.stderr,result.stderr",
            ],
        }
        for name, lines in statements.items():
            with self.subTest(name=name):
                path = self.put(name, '\n'.join(lines) + '\n')
                self.invoke()
                with path.open('a') as stream:
                    stream.write("defaults = {'import_wpe_data': False}\n")
                self.invoke(False, 'DB import option')
                path.unlink()
        self.put('chromium/embedder/pen_browser_main_parts.cc',
                 'auto database = command->GetSwitchValuePath("pen-import-wpe-db");\n')
        self.invoke(False, 'DB import option')

    def test_overlays_missing_nonobject_and_missing_source_fail(self):
        path = self.root / 'chromium/shared/overlay.json'
        original = path.read_text()
        path.unlink()
        self.invoke(False, 'overlay.json')
        for value in ({}, [], {'chromium/shared/missing.h': 'pen_browser/missing.h'}):
            with self.subTest(value=value):
                path.write_text(json.dumps(value))
                self.invoke(False, 'overlay')
        path.write_text(original)
        self.invoke()

    def test_launch_contract_guard_and_old_archive_rejections_have_only_exact_exemptions(self):
        guard = (
            'OBSOLETE_OPTIONS = frozenset((\n'
            "    'importWpeData', 'browser_import_wpe_data', 'import_wpe_data',\n"
            "    'CHROMIUM_WPE_IMPORT_MODE', 'WPE_IMPORT_MODE',\n"
            '))\n'
            'def reject_obsolete_options(value):\n'
            '    assert not OBSOLETE_OPTIONS.intersection(value)\n'
        )
        fixture = (
            "receipt['import_wpe_data'] = True\n"
            "manifest = json.loads(entries['manifest.json']);manifest['props']['browser_import_wpe_data'] = True\n"
        )
        self.put('chromium/package_launch.py', guard)
        self.put('chromium/tests/test_package_launch.py', fixture)
        self.invoke()
        for name, broken, diagnostic in (
                ('chromium/package_launch.py', "receipt = {'import_wpe_data': False}\n", 'DB import option'),
                ('chromium/package_launch.py', "read_database(options['import_wpe_data'])\n", 'DB import option'),
                ('chromium/package_launch.py', "os.environ['WPE_IMPORT_MODE'] = 'auto'\n", 'legacy environment'),
                ('chromium/tests/test_package_launch.py', "receipt['import_wpe_data'] = False\n", 'DB import option'),
                ('chromium/tests/test_package_launch.py', "receipt = {'import_wpe_data': True}\n", 'DB import option'),
                ('chromium/tests/launch_archive_fixture.py', fixture, 'DB import option'),
                ('src/importer.py', guard, 'DB import option')):
            with self.subTest(name=name, broken=broken):
                original = guard if name == 'chromium/package_launch.py' else (
                    fixture if name == 'chromium/tests/test_package_launch.py' else '')
                self.put(name, original + broken)
                self.invoke(False, diagnostic)
                if name == 'chromium/package_launch.py':
                    self.put(name, guard)
                elif name == 'chromium/tests/test_package_launch.py':
                    self.put(name, fixture)
                else:
                    (self.root / name).unlink()

    def test_overlay_traversal_absolute_duplicate_destination_and_collisions_fail(self):
        for source, destination in (
                ('../outside.h', 'pen_browser/a.h'),
                ('/tmp/outside.h', 'pen_browser/a.h'),
                ('fixture.h', '../escape.h'),
                ('fixture.h', '/pen_browser/escape.h'),
                ('fixture.h', 'pen_browser/../escape.h'),
                ('fixture.h', 'pen_browser/media.h'),
                ('fixture.h', 'pen_browser/media.h/child')):
            with self.subTest(source=source, destination=destination):
                self.put('chromium/embedder/overlay.json', json.dumps({source: destination}))
                self.invoke(False, 'overlay')

    def test_overlay_symlink_source_and_file_directory_confusion_fail(self):
        path = self.root / 'chromium/embedder/fixture.h'
        path.unlink()
        path.symlink_to(self.root / 'chromium/media/fixture.h')
        self.invoke(False, 'overlay source')
        path.unlink()
        path.mkdir()
        self.invoke(False, 'overlay source')

    def test_npm_missing_referenced_files_and_aliases_fail(self):
        for command in ('node scripts/missing.mjs', 'bash scripts/missing',
                        'python3 absent', 'npm run absent', 'node ../escape.js',
                        'node /tmp/external.js', 'node "unclosed'):
            with self.subTest(command=command):
                self.package['scripts']['test'] = command
                self.put('package.json', json.dumps(self.package))
                self.invoke(False, 'package.json scripts.test')

    def test_payloads_fail_even_when_ignored_by_git_or_in_notices(self):
        self.put('.gitignore', '*.ko\n*.so\n*.amr\n')
        for name, data in (('src/payload', b'\x7fELFfixture'), ('driver.ko', b'module'),
                           ('driver.ko.xz', b'compressed'), ('release.amr', b'PKfixture'),
                           ('licenses/driver.so', b'\x7fELFnotice cannot exempt bytes')):
            with self.subTest(name=name):
                path = self.put(name, data)
                self.invoke(False, 'payload')
                path.unlink()

    def test_only_named_caches_and_build_outputs_are_excluded(self):
        for name in ('.git/object', 'node_modules/dep/file', 'scripts/__pycache__/file',
                     'build/helper', 'dist/app.amr', 'assets/browser-runtime/pen_browser',
                     'chromium/.build/helper'):
            self.put(name, b'\x7fELFgenerated output')
        self.invoke()
        self.put('src/build/helper', b'\x7fELFnot a root build output')
        self.invoke(False, 'ELF payload')

    def test_external_symlinks_and_special_files_do_not_hide_dependencies(self):
        outside = self.base / 'external.py'
        outside.write_text('print("foreign source")')
        (self.root / 'src/link.py').symlink_to(outside)
        self.invoke(False, 'external or legacy symlink')

    def trace(self, content):
        path = self.base / 'access.strace'
        path.write_text(content)
        return path

    def test_trace_safe_opens_and_diagnostic_arguments_are_not_dependencies(self):
        log = self.trace('123 openat(AT_FDCWD, "/usr/lib/libc.so.6", O_RDONLY) = 3\n'
                         '123 execve("/usr/bin/echo", ["echo", "/miniapp-projects/web_browser/a"], 0) = 0\n'
                         '123 write(1, "wpe-drm/file", 12) = 12\n')
        report = self.invoke(trace=log)
        self.assertEqual(report['opens'], 1)

    def test_trace_actual_and_failed_legacy_opens_all_fail(self):
        for row in (
                'openat(AT_FDCWD, "/srv/wpe-build/sdk/header.h", O_RDONLY) = -1 ENOENT',
                'open("/home/u/miniapp-projects/web_browser/a", O_RDONLY) = 3',
                'openat(AT_FDCWD, "wpe-drm/missing.c", O_RDONLY) = -1 ENOENT (No such file)',
                '42 openat2(AT_FDCWD, "assets/wpe-runtime/file", {flags=O_RDONLY, resolve=0}, 24) = -1 ENOENT',
                '[pid 42] 12:34:56.123 creat("/miniapp-projects/web_browser/new", 0600) = -1 EACCES',
                'open("/old/projects/web_browser_v2/WPE4YDPv2/src/app.json", O_RDONLY) = 3',
                'open("/old/WPE4YDPv2/src/app.json", O_RDONLY) = -1 ENOENT',
                '42 openat(3</miniapp-projects/web_browser>, "file", O_RDONLY) = 4',
                'openat(AT_FDCWD, "\\x77pe-drm/a", O_RDONLY) = -1 ENOENT',
                'openat(AT_FDCWD, "wpe-drm/a", O_RDONLY <unfinished ...>',
                'openat(AT_FDCWD, "/tmp/alias", O_RDONLY) = 3</miniapp-projects/web_browser/a>'):
            with self.subTest(row=row):
                self.invoke(False, 'forbidden dependency open', trace=self.trace(row + '\n'))

    def test_trace_relative_cwd_fds_inheritance_and_failed_chdir_are_resolved(self):
        prefix = str(self.root.parent / 'miniapp-projects/web_browser')
        log = self.trace(f'10 chdir("{prefix}") = 0\n'
                         '10 clone(child_stack=NULL, flags=SIGCHLD) = 11\n'
                         '11 openat(AT_FDCWD, "source.py", O_RDONLY) = -1 ENOENT\n')
        self.invoke(False, 'forbidden dependency open', trace=log)
        log = self.trace(f'open("{prefix}", O_RDONLY|O_DIRECTORY) = 3\n'
                         'dup(3) = 8\nclose(3) = 0\n'
                         'openat(8, "file", O_RDONLY) = -1 ENOENT\n')
        report = self.invoke(False, 'forbidden dependency open', trace=log)
        self.assertEqual(report['opens'], 2)
        log = self.trace(f'chdir("{prefix}") = -1 ENOENT\n'
                         'openat(AT_FDCWD, "src/app.json", O_RDONLY) = 3\n')
        self.invoke(trace=log)

    def test_trace_missing_empty_truncated_and_unknown_dirfd_fail_not_skip(self):
        self.invoke(False, 'cannot read trace', trace=self.base / 'missing.strace')
        for text, expected in (
                ('', 'no resolvable file opens'),
                ('execve("/usr/bin/true", [], NULL) = 0\n', 'no resolvable file opens'),
                ('openat(AT_FDCWD, "src/ap"..., O_RDONLY) = -1 ENOENT\n', 'truncated pathname'),
                ('openat(99, "file", O_RDONLY) = -1 ENOENT\n', 'unresolved openat dirfd')):
            with self.subTest(text=text):
                self.invoke(False, expected, trace=self.trace(text))

    def test_trace_shared_thread_state_is_visible_to_its_parent(self):
        log = self.trace('10 clone(child_stack=NULL, flags=CLONE_FS|CLONE_FILES|SIGCHLD) = 11\n'
                         '11 chdir("/srv/wpe-build/sdk") = 0\n'
                         '10 openat(AT_FDCWD, "header.h", O_RDONLY) = -1 ENOENT\n')
        self.invoke(False, 'forbidden dependency open', trace=log)
        log = self.trace('10 clone3({flags=CLONE_FS|CLONE_FILES}, 88) = 11\n'
                         '11 open("/srv/wpe-build/sdk", O_RDONLY|O_DIRECTORY) = 4\n'
                         '10 openat(4, "header.h", O_RDONLY) = -1 ENOENT\n')
        report = self.invoke(False, 'forbidden dependency open', trace=log)
        self.assertEqual(report['opens'], 2)


if __name__ == '__main__':
    unittest.main()
