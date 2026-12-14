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
"""Replay current patches and check keyboard producers with pinned ARM64 flags.

Only private indexes, objects and selected source/header files are generated.
No upstream worktree/index/object mutation, Ninja, engine link or device IO.
Mojo generation/serialization and execution of Blink SimTests remain separate
acceptance; checking a test translation unit is not running its cases.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import tempfile

from check_application_chromium_syntax import flags

PROJECT = Path(__file__).resolve().parents[2]
HEADERS = (
    'third_party/blink/public/platform/web_text_input_info.h',
    'third_party/blink/public/platform/web_text_input_type.h',
    'third_party/blink/renderer/core/dom/document.h',
    'third_party/blink/renderer/core/frame/local_frame_view.h',
    'third_party/blink/renderer/core/frame/web_frame_widget_impl.h',
)
UNITS = (
    'exported/web_input_method_controller_impl.cc',
    'frame/web_local_frame_impl.cc',
    'frame/web_frame_widget_impl.cc', 'paint/paint_layer_scrollable_area.cc',
    'dom/document.cc', 'dom/element.cc',
    'editing/ime/input_method_controller.cc',
)
PREFIX = 'third_party/blink/renderer/core/'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path(
        '/srv/Pb-build/research/chromium/chromium-150'))
    parser.add_argument('--out', default='out/dictpen-arm64')
    parser.add_argument('--selection-only', action='store_true',
        help='Check the IME selection implementation and its WebView regression only')
    args = parser.parse_args()
    source = args.source.resolve(strict=True)
    output = source / args.out
    series = PROJECT / 'chromium/patches/series'
    spec_path = PROJECT / 'chromium/sources.json'
    patches = [series.parent / name for name in series.read_text().splitlines()]
    tracked = (series, spec_path, *patches)
    fingerprints = {path: hashlib.sha256(path.read_bytes()).hexdigest() for path in tracked}
    revision = json.loads(spec_path.read_text())['chromium']['revision']
    objects = subprocess.check_output(['git', '-C', str(source), 'rev-parse',
        '--path-format=absolute', '--git-path', 'objects'], text=True).strip()
    with tempfile.TemporaryDirectory(prefix='pen-blink-syntax-') as temporary:
        root = Path(temporary)
        (root / 'objects').mkdir()
        env = dict(os.environ, GIT_INDEX_FILE=str(root / 'index'),
            GIT_OBJECT_DIRECTORY=str(root / 'objects'),
            GIT_ALTERNATE_OBJECT_DIRECTORIES=objects)
        subprocess.run(['git', '-C', str(source), 'read-tree', revision], env=env, check=True)
        for path in patches:
            subprocess.run(['git', '-C', str(source), 'apply', '--cached', str(path)], env=env, check=True)
        producers = ('frame/web_local_frame_impl.cc',) if args.selection_only else UNITS
        tests = ('exported/web_view_test.cc',) if args.selection_only else (
            'frame/web_frame_widget_test.cc','exported/web_view_test.cc')
        names = (*HEADERS, *(PREFIX + name for name in (*producers, *tests)))
        for name in names:
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(subprocess.check_output(
                ['git', '-C', str(source), 'show', ':' + name], env=env))
        compiler = source / 'third_party/llvm-build/Release+Asserts/bin/clang++'
        for target, units in (('core', producers), ('unit_tests', tests)):
            values = flags(output / 'obj/third_party/blink/renderer/core' / (target + '.ninja'))
            arguments = ['-I' + temporary]
            for key in ('defines', 'include_dirs', 'cflags', 'cflags_cc', 'module_deps'):
                arguments.extend(shlex.split(values.get(key, '')))
            arguments = [arg for arg in arguments if not arg.startswith('-fcrash-diagnostics-dir=')]
            arguments += ['-fsyntax-only', '-fcrash-diagnostics-dir=' + temporary,
                '-fmodule-name=' + values['cc_module_name'] + '_Private']
            for name in units:
                subprocess.run([str(compiler), *arguments, str(root / PREFIX / name)],
                    cwd=output, check=True, timeout=180)
                print('Pinned ARM64 Blink producer syntax OK:', name, flush=True)
    assert all(hashlib.sha256(path.read_bytes()).hexdigest() == digest
        for path, digest in fingerprints.items()), 'Patch inputs changed during syntax checks'
    print('Current patch/header inputs unchanged; no engine or device acceptance claimed.')


if __name__ == '__main__':
    main()
