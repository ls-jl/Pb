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
"""Check a standalone source candidate without Git, npm, SDKs or device access.

Reference-only exemptions (never payload exemptions): documentation, notices,
patch context/deletions, source-origins.json, the named project-history data fixture, this policy
and its injection tests, and the exact negative-test literals below. Tests and
fixtures in general are NOT exempt. In particular, optional tests that still
read a removed runtime fail even if they would skip on a source-only checkout.

Trace input should be captured with strace -f -yy -s 4096 -e trace=file. Only
open/openat/openat2/creat path operands are dependency opens, not diagnostic
strings or execve arguments. Failed and unfinished opens count too. Relative
dirfds must be annotated by -yy or resolvable from prior successful opens.
"""

import argparse
import ast
import json
import os
from pathlib import Path, PurePosixPath
import re
import shlex
import stat
import sys


APP_ID = '8001237796221269'
DELETED_TREES = ('wpe-drm', 'assets/wpe-runtime')
CACHE_DIRS = {'.git', 'node_modules', '__pycache__', '.cache', '.pytest_cache',
              '.mypy_cache', '.ruff_cache', '.playwright-cli'}
OUTPUT_DIRS = {'build', 'build-jsapi-host', 'dist', 'out', 'coverage',
               '.falcon_', '.falcon_tmp', '.rollback', 'chromium/.build',
               'chromium/.private', 'assets/browser-runtime'}
REFERENCE_DATA = {'chromium/tests/fixtures/project-history-baselines.json',
                  'scripts/check_standalone.py', 'scripts/test_standalone_policy.py'}
SOURCE_SUFFIXES = {'.c', '.h', '.cc', '.cpp', '.cxx', '.hpp', '.hh', '.m', '.mm',
                   '.js', '.mjs', '.cjs', '.ts', '.tsx', '.jsx', '.vue', '.py',
                   '.sh', '.bash', '.json', '.gn', '.gni', '.cmake', '.meson',
                   '.yaml', '.yml', '.toml', '.ini', '.cfg', '.conf', '.html', '.css'}
SOURCE_NAMES = {'CMakeLists.txt', 'Makefile', 'GNUmakefile', 'meson.build',
                'meson_options.txt', 'BUILD', 'WORKSPACE'}
LEGACY_PATH = re.compile(r'(?<![\w.-])(?:wpe-drm|assets/wpe-runtime|web_browser)'
                         r'(?=/|[\s\x27\x22),:;]|$)|'
                         r'(?<![\w.-])(?:web_browser_v2|WPE4YDPv2)(?=/)|'
                         r'/srv/wpe-build(?=/|[\s\x27\x22),:;]|$)')
LEGACY_ENV = re.compile(r'\bWPE_[A-Z0-9_]*\b')
IMPORT_OPTION = re.compile(r'\b(?:importWpeData|browser_import_wpe_data|import_wpe_data|'
                           r'CHROMIUM_WPE_IMPORT_MODE|WPE_IMPORT_MODE)\b|'
                           r'(?:--)?\b(?:import-wpe-data|pen-import-wpe-db|migration-actions)\b', re.I)
WPE_DEFAULT = re.compile(r'(?:\|\||\?\?|\bor\b|[\x27\x22]engine[\x27\x22]\s*,|'
                         r'\b(?:default_)?engine\s*=(?!=)|\bdefault\s*[=:])'
                         r'\s*[\x27\x22]wpe[\x27\x22]', re.I)
OVERLAYS = ('embedder', 'media', 'encoder', 'shared', 'input-method')
# Exact reviewed rejection/isolation statements, not a test-file exemption.
# A trailing Python continuation is stripped before comparison.
NEGATIVE_IMPORT_LINES = {
    'chromium/package_launch.py': {
        "'importWpeData', 'browser_import_wpe_data', 'import_wpe_data',",
        "'CHROMIUM_WPE_IMPORT_MODE', 'WPE_IMPORT_MODE',",
    },
    'chromium/embedder/pen_update_archive.cc': {
        'if (item.first == "importWpeData" || item.first == "browser_import_wpe_data" ||',
        'item.first == "import_wpe_data" || item.first == "CHROMIUM_WPE_IMPORT_MODE" ||',
        'item.first == "WPE_IMPORT_MODE" || Obsolete(item.second)) return true;',
    },
    'chromium/tests/test_update_archive.py': {
        "entries = fixture(); change(entries, 'manifest.json', lambda v: v.update(nested=[{'browser_import_wpe_data': False}]))",
    },
    'chromium/tests/test_package_launch.py': {
        "receipt['import_wpe_data'] = True",
        "manifest = json.loads(entries['manifest.json']);manifest['props']['browser_import_wpe_data'] = True",
    },
    'chromium/embedder/pen_browser_main_parts.cc': {
        'if (command->HasSwitch("pen-import-wpe-db")) {',
        'startup_error_ = "--pen-import-wpe-db is no longer supported; WPE database import was removed";',
    },
    'chromium/tests/test_production_embedder.py': {
        'gate = source.index(\'if (command->HasSwitch("pen-import-wpe-db"))\')',
        "self.assertIn('--pen-import-wpe-db is no longer supported', source)",
        'self.assertNotIn(\'GetSwitchValuePath("pen-import-wpe-db")\', source)',
    },
    'chromium/tests/ordinary_package_trial.py': {
        "assert 'import_wpe_data' not in receipt and 'browser_import_wpe_data' not in props,",
    },
    'chromium/tests/test_ordinary_package_trial.py': {
        "for target,key in (('receipt','import_wpe_data'),('props','browser_import_wpe_data')):",
        "for flag in ('--import-wpe-data','--import-wpe-data=false','--migration-actions',",
        "'--pen-import-wpe-db=/unused-legacy-database'):",
    },
    'chromium/tests/test_session_lifetime.py': {
        "for index,option in enumerate(('--pen-import-wpe-db=/unused-legacy-database','--import-wpe-data')):",
    },
    'chromium/tests/test_native_supervisor.py': {
        "'--pen-import-wpe-db=/unused-legacy-database',",
        "isolated_env = dict(env, CHROMIUM_VAR_DIR=str(isolated_var), CHROMIUM_WPE_IMPORT_MODE='auto')",
        "assert all(not any(arg.startswith('--pen-import-wpe-db') for arg in row) for row in rows)",
    },
    'chromium/tests/test_profile_trial_preflight.py': {
        "'--migration-actions','--touch-actions','--rounds','2','--require-orderly-stop','--media-fixture-directory',str(root)],",
        "assert result.returncode==2 and 'unrecognized arguments: --migration-actions' in result.stderr,result.stderr",
    },
}

NEGATIVE_PATH_LINES = {
    'chromium/toolchain.cmake': {
        'set(_retired_work "/srv/wpe-build")',
        'get_filename_component(_retired_project "${CMAKE_CURRENT_LIST_DIR}/../../web_browser" ABSOLUTE)',
    },
    'chromium/scripts/compile_g17_candidate.py': {
        "forbidden = (Path('/srv')/'wpe-build', PROJECT.parent/'web_browser')",
    },
    'scripts/build-env.sh': {
        '_chromium_legacy_source="$(dirname -- "$PROJECT_ROOT")/web_browser"',
        '/srv/wpe-build/*|"$_chromium_legacy_source/"*)',
    },
    'chromium/sdk_config.py': {
        "old_project = Path(__file__).resolve().parents[2] / 'web_browser'",
    },
    'scripts/test_build_environment.mjs': {
        "['CHROMIUM_SOURCE', path.join(path.dirname(root), 'web_browser/chromium')],",
    },
    'chromium/tests/test_sdk_inputs.py': {
        "('CHROMIUM_SOURCE', PROJECT.parent/'web_browser/chromium')]:",
        "('BR_TOOLCHAIN',alias), ('CHROMIUM_SDK_ROOT',PROJECT.parent/'web_browser')):",
    },
}


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate JSON key: ' + key)
        result[key] = value
    return result


def load_json(path):
    return json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=unique_object)


def safe_relative(value):
    return (isinstance(value, str) and bool(value) and '\\' not in value and
            '\x00' not in value and not PurePosixPath(value).is_absolute() and
            all(part not in ('', '.', '..') for part in value.split('/')))


def inside(path, root):
    return path.resolve().is_relative_to(root)


def reference_exempt(name):
    path = PurePosixPath(name)
    return (name in REFERENCE_DATA or path.name == 'source-origins.json' or
            path.suffix in {'.md', '.rst', '.patch', '.diff'} or
            any(part in {'licenses', 'patches', 'dependency-patches'} for part in path.parts) or
            bool(re.match(r'^(?:LICENSE|LICENCE|NOTICE|COPYING|COPYRIGHT)(?:[._-].*)?$', path.name, re.I)))


def negative_literal(name, line, rule):
    # These describe rejected inputs; none is a production fallback or read.
    if rule == 'DB import option' and line.strip().removesuffix('\\').rstrip() in NEGATIVE_IMPORT_LINES.get(name, set()):
        return True
    if rule == 'legacy path' and line.strip() in NEGATIVE_PATH_LINES.get(name, set()):
        return True
    if rule == 'legacy environment':
        if name == 'chromium/package_launch.py':
            return line.strip() == "'CHROMIUM_WPE_IMPORT_MODE', 'WPE_IMPORT_MODE',"
        if name == 'chromium/embedder/pen_update_archive.cc':
            return line.strip() in NEGATIVE_IMPORT_LINES[name]
    if rule == 'legacy path' and re.fullmatch(
            r'\s*assert not \(?[\w.]+\s*/\s*[\x27\x22](?:wpe-drm|assets/wpe-runtime)'
            r'[\x27\x22]\)?\.exists\(\)\s*', line):
        return True
    if rule == 'legacy environment' and name == 'scripts/test_build_environment.mjs':
        return bool(re.fullmatch(r'\s*(?:[\x27\x22](?:WPE_[A-Z_]+|WEBKIT_[A-Z_]+)[\x27\x22],?\s*)+', line))
    if rule == 'legacy path' and name == 'scripts/test_public_archive.mjs':
        return bool(re.fullmatch(r"\s*const blob = 'assets/wpe-runtime/gpu/mali/lib/libmali\.so\.1';?", line))
    if rule == 'legacy path' and name == 'scripts/test_public_archive_policy.py':
        return bool(re.fullmatch(r"\s*'assets/wpe-runtime/gpu/(?:modules/bifrost_kbase\.ko|mali/lib/libmali\.so\.1)',?", line))
    if rule == 'DB import option' and name == 'scripts/test_display_resolver.mjs':
        return line.strip() in {
            "assert.equal(Object.hasOwn(chromium, 'importWpeData'), false)",
            "}), { engine:'chromium',browserMode:'rotate90',resumeSession:true,importWpeData:false,diagnostics:true,gpuStartupOverride:'off',diagnosticTimeoutSeconds:0,",
            "assert.equal(Object.hasOwn(resumedChromium, 'importWpeData'),false,'removed options must not reach native launch')",
        }
    if rule == 'WPE default' and name == 'scripts/test_page_lifecycle.mjs':
        return line.strip() == "frame.$page.options.engine='wpe'"
    if rule == 'DB import option' and name == 'chromium/tests/test_package_gpu_default.py':
        return (line.strip() == "for flag in ('--import-wpe-data', '--import-wpe-data=false'):" or
                line.strip() == "self.assertFalse(hasattr(args, 'import_wpe_data'))")
    return False


def check_references(name, text, errors):
    if reference_exempt(name):
        return
    for number, line in enumerate(text.splitlines(), 1):
        stripped = line.lstrip()
        if stripped.startswith(('//', '/*', '* ', '# ')):
            continue
        for rule, pattern in (('legacy path', LEGACY_PATH), ('legacy environment', LEGACY_ENV),
                              ('DB import option', IMPORT_OPTION), ('WPE default', WPE_DEFAULT)):
            match = pattern.search(line)
            if match and not negative_literal(name, line, rule):
                errors.append(f'{name}:{number}: {rule}: {match.group(0)}')


def check_patch_references(name, text, errors):
    """Inspect added upstream code without treating historical diff context as input."""
    target = None
    in_hunk = False
    old_left = new_left = 0
    for number, line in enumerate(text.splitlines(), 1):
        if line.startswith('diff --git ') or (not in_hunk and line.startswith('--- ')):
            target = None
            in_hunk = False
        elif not in_hunk and line.startswith('+++ '):
            target = line[4:].split('\t', 1)[0]
            if target.startswith('"'):
                try:
                    target = ast.literal_eval(target)
                    if not isinstance(target, str) or '\x00' in target:
                        raise ValueError('invalid path')
                except (ValueError, SyntaxError):
                    errors.append(f'{name}:{number}: cannot parse quoted patch destination')
                    target = None
                    continue
            if target == '/dev/null':
                target = None
                continue
            if target.startswith('b/'):
                target = target[2:]
            if LEGACY_PATH.search(target):
                errors.append(f'{name}:{number}: legacy patch destination: {target}')
        elif line.startswith('@@ '):
            hunk = re.match(r'^@@ -\d+(?:,(\d+))? \+\d+(?:,(\d+))? @@', line)
            if hunk:
                old_left, new_left = (int(value) if value is not None else 1 for value in hunk.groups())
                in_hunk = bool(old_left or new_left)
        elif in_hunk:
            if target and line.startswith('+'):
                path = PurePosixPath(target)
                if path.suffix in SOURCE_SUFFIXES or path.name in SOURCE_NAMES or not path.suffix:
                    findings = []
                    check_references(target, line[1:], findings)
                    errors.extend(f'{name}:{number}: added patch source {finding}' for finding in findings)
            if line.startswith((' ', '-')):
                old_left -= 1
            if line.startswith((' ', '+')):
                new_left -= 1
            if not old_left and not new_left:
                in_hunk = False


def check_tree(root, errors):
    for name in DELETED_TREES:
        if os.path.lexists(root / name):
            errors.append(f'{name}: removed tree still exists (including empty directories or symlinks)')

    def walk(directory):
        try:
            entries = sorted(directory.iterdir())
        except OSError as error:
            errors.append(f'{directory.relative_to(root)}: cannot enumerate: {error}')
            return
        for path in entries:
            name = path.relative_to(root).as_posix()
            # Existence already fails the gate. Do not open a removed runtime
            # merely to diagnose the source-only candidate that contains it.
            if name in DELETED_TREES:
                continue
            if path.name in CACHE_DIRS or name in OUTPUT_DIRS:
                continue
            try:
                info = path.lstat()
                if stat.S_ISLNK(info.st_mode):
                    target = os.readlink(path)
                    if LEGACY_PATH.search(target) or not inside(path, root):
                        errors.append(f'{name}: external or legacy symlink: {target}')
                        continue
                    if not path.is_file():
                        errors.append(f'{name}: dangling or directory symlink is not a source file')
                        continue
                elif stat.S_ISDIR(info.st_mode):
                    yield from walk(path)
                    continue
                elif not stat.S_ISREG(info.st_mode):
                    errors.append(f'{name}: nonregular source candidate')
                    continue
                if re.search(r'\.(?:amr|ko)(?:\.(?:gz|xz|zst))?$', name, re.I):
                    errors.append(f'{name}: packaged AMR/kernel payload in source candidate')
                with path.open('rb') as stream:
                    magic = stream.read(4)
                if magic == b'\x7fELF':
                    errors.append(f'{name}: ELF payload in source candidate')
                    continue
                yield name, path
            except (OSError, RuntimeError) as error:
                errors.append(f'{name}: cannot inspect source: {error}')

    count = 0
    for name, path in walk(root):
        count += 1
        try:
            if path.suffix in {'.patch', '.diff'}:
                check_patch_references(name, path.read_text(encoding='utf-8'), errors)
            elif path.suffix in SOURCE_SUFFIXES or path.name in SOURCE_NAMES:
                check_references(name, path.read_text(encoding='utf-8'), errors)
            elif not path.suffix:
                with path.open('rb') as stream:
                    shebang = stream.read(2) == b'#!'
                if shebang:
                    check_references(name, path.read_text(encoding='utf-8'), errors)
        except (OSError, UnicodeError) as error:
            errors.append(f'{name}: cannot read active source: {error}')
    return count


def local_file(root, name):
    path = root / name
    return inside(path, root) and path.is_file() and not path.is_symlink()


def local_json(root, name):
    if not local_file(root, name):
        raise ValueError('required JSON file is missing, unsafe or nonregular')
    return load_json(root / name)


def check_overlays(root, errors):
    destinations = set()
    for directory in OVERLAYS:
        manifest = f'chromium/{directory}/overlay.json'
        try:
            entries = local_json(root, manifest)
            if not isinstance(entries, dict) or not entries:
                raise ValueError('overlay must be a nonempty source/destination object')
            for source, destination in entries.items():
                base = '' if directory == 'shared' else f'chromium/{directory}/'
                if not safe_relative(source) or not local_file(root, base + source):
                    raise ValueError(f'overlay source is missing, unsafe or nonregular: {source}')
                if not safe_relative(destination) or not destination.startswith('pen_browser/'):
                    raise ValueError(f'unsafe overlay destination: {destination}')
                if any(destination == old or destination.startswith(old + '/') or
                       old.startswith(destination + '/') for old in destinations):
                    raise ValueError(f'duplicate or colliding overlay destination: {destination}')
                destinations.add(destination)
        except (OSError, ValueError, TypeError, RuntimeError) as error:
            errors.append(f'{manifest}: {error}')


def npm_file_references(command):
    tokens = shlex.split(command)
    references = set()
    for index, token in enumerate(tokens):
        value = token[2:] if token.startswith('./') else token
        if (value.startswith(('scripts/', 'chromium/', 'src/', 'jsapi/', 'tools/', 'tests/')) or
                re.search(r'\.(?:sh|bash|py|mjs|cjs|js)$', value)):
            references.add(value)
        if token in {'node', 'nodejs', 'python', 'python3', 'bash', 'sh'}:
            for argument in tokens[index + 1:]:
                if argument in {'-c', '-e', '--eval', '-m'}:
                    break
                if argument.startswith('-'):
                    continue
                references.add(argument.removeprefix('./'))
                break
    return tokens, references


def check_package(root, errors):
    try:
        package = local_json(root, 'package.json')
        if not isinstance(package, dict) or package.get('appid') != APP_ID:
            raise ValueError(f'package appid must be {APP_ID}')
        scripts = package.get('scripts')
        if not isinstance(scripts, dict) or not scripts:
            raise ValueError('npm scripts must be a nonempty object')
        for name, command in scripts.items():
            if not isinstance(command, str) or not command.strip():
                errors.append(f'package.json scripts.{name}: expected a nonempty command')
                continue
            try:
                tokens, references = npm_file_references(command)
                for reference in sorted(references):
                    if not safe_relative(reference) or not local_file(root, reference):
                        errors.append(f'package.json scripts.{name}: missing/unsafe script: {reference}')
                for index, token in enumerate(tokens[:-2]):
                    if token == 'npm' and tokens[index + 1] in {'run', 'run-script'}:
                        target = tokens[index + 2]
                        if target not in scripts:
                            errors.append(f'package.json scripts.{name}: absent npm script: {target}')
            except ValueError as error:
                errors.append(f'package.json scripts.{name}: invalid shell command: {error}')
    except (OSError, ValueError, TypeError) as error:
        errors.append(f'package.json: {error}')
    try:
        app = local_json(root, 'src/app.json')
        if not isinstance(app, dict) or not isinstance(app.get('props'), dict):
            raise ValueError('expected app props object')
        if app['props'].get('browser_engine', 'chromium') != 'chromium':
            raise ValueError('default browser engine must be chromium')
        if 'appid' in app and app['appid'] != APP_ID:
            raise ValueError(f'app appid must be {APP_ID}')
    except (OSError, ValueError, TypeError) as error:
        errors.append(f'src/app.json: {error}')


def split_arguments(text):
    result, start, depth, quoted, escaped = [], 0, 0, False, False
    for index, char in enumerate(text):
        if escaped:
            escaped = False
        elif char == '\\' and quoted:
            escaped = True
        elif char == '"':
            quoted = not quoted
        elif not quoted:
            if char in '([{':
                depth += 1
            elif char in ')]}':
                depth -= 1
            elif char == ',' and depth == 0:
                result.append(text[start:index].strip())
                start = index + 1
    result.append(text[start:].strip())
    return result


def quoted_path(value):
    match = re.match(r'("(?:[^"\\]|\\.)*")(.*)', value)
    if not match or match[2].lstrip().startswith('...'):
        raise ValueError('missing or truncated pathname; capture strace with -s 4096')
    result = ast.literal_eval(match[1])
    if not isinstance(result, str) or '\x00' in result:
        raise ValueError('invalid traced pathname')
    return result


def forbidden_open(path):
    normalized = os.path.normpath(path).replace(os.sep, '/')
    return bool(re.search(r'^/(?:srv/wpe-build|home/pve|Users/me)(?:/|$)|'
                          r'(?:^|/)(?:miniapp-projects|projects)/web_browser(?:_v2)?(?:/|$)|'
                          r'(?:^|/)WPE4YDPv2(?:/|$)|'
                          r'(?:^|/)wpe-drm(?:/|$)|(?:^|/)assets/wpe-runtime(?:/|$)', normalized))


def check_trace(path, root, errors):
    opened, cwd, descriptors = 0, {}, {}
    prefix = re.compile(r'^(?:\[pid\s+(\d+)\]\s+|(\d+)\s+)?'
                        r'(?:(?:\d+:\d+:\d+|\d+\.\d+)(?:\.\d+)?\s+)?(\w+)\((.*)')
    with path.open(encoding='utf-8') as stream:
        for number, line in enumerate(stream, 1):
            match = prefix.match(line.strip())
            if not match:
                continue
            pid = match[1] or match[2] or 'main'
            call, body = match[3], match[4]
            if call not in {'open', 'openat', 'openat2', 'creat', 'chdir', 'fchdir',
                            'close', 'dup', 'dup2', 'dup3', 'clone', 'clone3', 'fork', 'vfork'}:
                continue
            argument_text = re.split(r'\)\s+=\s+', body, maxsplit=1)[0]
            arguments = split_arguments(argument_text)
            returned = re.search(r'\)\s+=\s+(-?\d+)', body)
            result = int(returned[1]) if returned else None
            fs = cwd.setdefault(pid, [str(root)])
            current = fs[0]
            fds = descriptors.setdefault(pid, {})
            try:
                if call in {'clone', 'clone3', 'fork', 'vfork'}:
                    if result is not None and result > 0:
                        flags = set(re.findall(r'\bCLONE_\w+\b', argument_text))
                        cwd[str(result)] = fs if 'CLONE_FS' in flags else [current]
                        descriptors[str(result)] = fds if 'CLONE_FILES' in flags else dict(fds)
                    continue
                if call == 'close':
                    if result == 0:
                        fds.pop(int(arguments[0].split('<', 1)[0]), None)
                    continue
                if call.startswith('dup'):
                    if result is not None and result >= 0:
                        source = int(arguments[0].split('<', 1)[0])
                        original = fds.get(source)
                        fds.pop(result, None)
                        if original is not None:
                            fds[result] = original
                    continue
                if call == 'fchdir':
                    if result == 0:
                        annotation = re.search(r'<(.*)>', arguments[0])
                        fd = int(arguments[0].split('<', 1)[0])
                        if annotation:
                            fs[0] = annotation[1]
                        elif fd not in fds:
                            raise ValueError('unresolved fchdir; capture dirfds with strace -yy')
                        else:
                            fs[0] = fds[fd]
                    continue
                relative = quoted_path(arguments[1] if call in {'openat', 'openat2'} else arguments[0])
                base = current
                if not os.path.isabs(relative) and call in {'openat', 'openat2'}:
                    descriptor = arguments[0]
                    annotation = re.search(r'<(.*)>', descriptor)
                    if annotation:
                        base = annotation[1]
                    elif descriptor != 'AT_FDCWD':
                        if not descriptor.isdigit() or int(descriptor) not in fds:
                            raise ValueError('unresolved openat dirfd; capture with strace -yy')
                        base = fds[int(descriptor)]
                joined = os.path.join(base, relative)
                absolute = os.path.normpath(joined)
                if call == 'chdir':
                    if result == 0:
                        fs[0] = absolute
                    continue
                opened += 1
                resolved = re.search(r'\)\s+=\s+\d+<([^>]+)>', body)
                actual = resolved[1].removesuffix(' (deleted)') if resolved else absolute
                if forbidden_open(joined) or forbidden_open(actual):
                    errors.append(f'{path}:{number}: forbidden dependency open ({call}): {absolute}')
                if result is not None and result >= 0:
                    fds[result] = actual
            except (ValueError, SyntaxError, IndexError) as error:
                errors.append(f'{path}:{number}: cannot resolve traced {call}: {error}')
    if not opened:
        errors.append(f'{path}: trace contains no resolvable file opens')
    return opened


def check(root, trace_log=None):
    root = root.resolve()
    errors = []
    if not root.is_dir():
        return {'passed': False, 'errors': [f'{root}: candidate directory missing'], 'files': 0, 'opens': 0}
    count = check_tree(root, errors)
    check_package(root, errors)
    check_overlays(root, errors)
    opens = 0
    if trace_log is not None:
        try:
            opens = check_trace(trace_log, root, errors)
        except (OSError, UnicodeError) as error:
            errors.append(f'{trace_log}: cannot read trace: {error}')
    return {'passed': not errors, 'errors': errors, 'files': count, 'opens': opens}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', nargs='?', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--trace-log', type=Path)
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args()
    result = check(args.root, args.trace_log)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        for error in result['errors']:
            print(error, file=sys.stderr)
        print(f"Standalone source: {'PASS' if result['passed'] else 'FAIL'}; "
              f"{result['files']} files, {result['opens']} traced opens, {len(result['errors'])} errors")
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
