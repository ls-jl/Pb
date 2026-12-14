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
"""Read existing GN flags and syntax-check current sources, without Ninja/staging.

No compilation outputs or depfiles are written to the Chromium build directory.
This checks the real GURL-facing branch, not parser/runtime behavior.
"""
import argparse
import json
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile

PROJECT = Path(__file__).resolve().parents[2]


def flags(path):
    values = {}
    for line in path.read_text().splitlines():
        key, separator, value = line.partition(' = ')
        if separator and not key.startswith(' '):
            values[key] = value.replace('$:', ':').replace('$$', '$')
    return values


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path('/srv/Pb-build/research/chromium/chromium-150'))
    parser.add_argument('--out', default='out/dictpen-arm64')
    parser.add_argument('--only', action='append', default=[], help='Check only named embedder translation units')
    parser.add_argument('--codegen', action='store_true', help='Compile isolated temporary objects, including code-generation safety checks')
    args = parser.parse_args()
    source = args.source.resolve()
    output = source / args.out
    compiler = source / 'third_party/llvm-build/Release+Asserts/bin/clang++'
    with tempfile.TemporaryDirectory(prefix='app-chromium-syntax-') as temporary:
        include = Path(temporary)
        for manifest, prefix in [('chromium/embedder/overlay.json', PROJECT / 'chromium/embedder'),
                                 ('chromium/shared/overlay.json', PROJECT),
                                 ('chromium/media/overlay.json', PROJECT / 'chromium/media'),
                                 ('chromium/encoder/overlay.json', PROJECT / 'chromium/encoder')]:
            for original, destination in json.loads((PROJECT / manifest).read_text()).items():
                path = include / destination
                path.parent.mkdir(parents=True, exist_ok=True)
                path.symlink_to(prefix / original)
        # The shared checkout can be unpatched. Reconstruct the public download
        # interface in scratch from HEAD + the canonical series, never in place.
        relative = 'content/public/browser/download_manager_delegate.h'
        header = include / relative
        header.parent.mkdir(parents=True, exist_ok=True)
        header.write_bytes(subprocess.check_output(['git', 'show', 'HEAD:' + relative], cwd=source))
        series = PROJECT / 'chromium/patches/series'
        for name in series.read_text().splitlines():
            if not name.strip() or name.startswith('#'):
                continue
            subprocess.run(['git', 'apply', '--include=' + relative, str(series.parent / name)],
                           cwd=include, check=True, timeout=30)
        if (include / 'pen_browser/pen_centered_ime.mojom').is_file():
            subprocess.run(['git', 'apply', '--include=third_party/blink/public/web/web_pen_internal_page.h',
                            str(PROJECT / 'chromium/patches/0820-native-internal-page-presentation.patch')],
                           cwd=include, check=True, timeout=30)
            subprocess.run(['git', 'apply', '--include=third_party/blink/public/web/web_pen_internal_page.h',
                            str(PROJECT / 'chromium/patches/0890-document-bound-internal-images.patch')],
                           cwd=include, check=True, timeout=30)
            subprocess.run(['git', 'apply', '--include=third_party/blink/public/web/web_pen_internal_page.h',
                            str(PROJECT / 'chromium/patches/0930-native-orientation-calibration-diagram.patch')],
                           cwd=include, check=True, timeout=30)
            generated = include / 'gen'
            mojom = include / 'pen_browser/pen_centered_ime.mojom'
            subprocess.run([sys.executable, str(source / 'mojo/public/tools/mojom/mojom_parser.py'),
                            '--input-root', temporary, '--output-root', str(generated),
                            '--mojoms', str(mojom)], check=True, timeout=60)
            generator = [sys.executable, str(source / 'mojo/public/tools/bindings/mojom_bindings_generator.py'),
                         '--use_bundled_pylibs', '-o', str(generated), 'generate', '-d', temporary,
                         '-I', temporary, '--bytecode_path', str(output / 'gen/mojo/public/tools/bindings'),
                         '-g', 'c++', str(mojom)]
            for extra in ([], ['--generate_non_variant_code'],
                          ['--generate_non_variant_code', '--generate_message_ids']):
                subprocess.run(generator + extra, check=True, timeout=60)
        for target, names in [
            ('pen_session_restore_test', ['pen_preferences.cc', 'tests/pen_session_restore_test.cc']),
            ('pen_browser', ['pen_window.cc', 'pen_window_menus.cc', 'pen_tab_lifecycle.cc',
                             'pen_window_internal.cc', 'pen_window_page_tools.cc',
                             'pen_window_tabs.cc', 'pen_window_session.cc',
                             'pen_window_toolbar.cc', 'pen_window_gestures.cc',
                             'pen_local_keyboard_view.cc', 'pen_local_keyboard_preview.cc',
                             'pen_native_keyboard.cc', 'pen_native_keyboard_local.cc',
                             'pen_local_keyboard_modes.cc']),
            ('mpp_encoder', ['pen_mpp_video_encoder.cc']),
        ]:
            if target == 'pen_browser':
                names += ['pen_service_network.cc']
                if args.only:
                    names += [name for name in args.only if name not in names]
            if args.only:
                names = [name for name in names if name in args.only]
            if not names:
                continue
            values = flags(output / 'obj/pen_browser' / (target + '.ninja'))
            arguments = ['-I' + temporary, '-I' + str(include / 'pen_browser')]
            if (include / 'gen').exists():
                arguments.insert(0, '-I' + str(include / 'gen'))
            for key in ['defines', 'include_dirs', 'cflags', 'cflags_cc', 'module_deps']:
                arguments.extend(shlex.split(values.get(key, '')))
            arguments = [arg for arg in arguments if not arg.startswith('-fcrash-diagnostics-dir=')]
            arguments += ['-fcrash-diagnostics-dir=' + temporary,
                          '-c' if args.codegen else '-fsyntax-only',
                          '-fmodule-name=' + values['cc_module_name'] + '_Private']
            for name in names:
                path = PROJECT / 'chromium/embedder' / name
                object_args = ['-o', str(include / (Path(name).name + '.o'))] if args.codegen else []
                subprocess.run([str(compiler), *arguments, str(path), *object_args], cwd=output, check=True, timeout=90)
                print('Real Chromium headers/flags ' + ('codegen' if args.codegen else 'syntax') + ' OK:', name, flush=True)


if __name__ == '__main__':
    main()
