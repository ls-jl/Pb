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
"""Run the orientation client against existing host Chromium base archives only."""
import os
from pathlib import Path
import subprocess
import tempfile

from check_application_chromium_syntax import flags
from run_pen_update_catalog_parser_tests import arguments


def main():
    chromium = Path(__file__).resolve().parents[1]
    source = Path(os.environ.get('CHROMIUM_SRC', '/srv/Pb-build/research/chromium/chromium-150'))
    output = source / 'out/dictpen-arm64'
    host = output / 'clang_x64'
    compiler = source / 'third_party/llvm-build/Release+Asserts/bin/clang++'
    if not (host / 'obj/base/libbase.a').is_file():
        raise SystemExit('Existing Chromium host base archive required; no build started.')
    with tempfile.TemporaryDirectory(prefix='pen-orientation-client-') as scratch:
        root = Path(scratch)
        include = root / 'pen_browser'
        include.mkdir()
        for name in ('embedder/pen_orientation_client.h', 'embedder/pen_exit.h',
                     'shared/pen-orientation.h', 'shared/pen-keyboard-region.h'):
            (include / Path(name).name).symlink_to(chromium / name)
        # Use a host consumer of //base, not BASE_IMPLEMENTATION flags.
        args = ['-I' + scratch, *arguments(flags(host / 'obj/url/url.ninja'), scratch),
                '-I' + str(output / 'gen'), '-fno-color-diagnostics']
        sanitize = ['-fsanitize=address,undefined', '-fno-omit-frame-pointer']
        objects = []
        for unit in ('embedder/pen_orientation_client.cc', 'embedder/pen_exit.cc',
                     'tests/orientation_client_test.cc'):
            obj = root / (Path(unit).stem + '.o')
            subprocess.run([compiler, *args, *sanitize, '-c', chromium / unit, '-o', obj],
                           cwd=output, check=True, timeout=90)
            objects.append(obj)
        # Link only existing native dependencies, including GN source sets.
        # ASan needs to own malloc/new instead of the release allocator shim.
        libs = sorted(p for p in host.rglob('*') if p.suffix in ('.a', '.rlib')
                      and p.name != 'liballocator_shim.a')
        third = host / 'obj/third_party'
        sets = [third / 'perfetto', third / 'abseil-cpp', third / 'boringssl/boringssl_asm']
        sets.extend((third / 'zlib').glob('zlib_*_simd'))
        deps = root / 'source_sets.a'
        subprocess.run([compiler.parent / 'llvm-ar', 'qcs', deps,
                        *sorted(p for folder in sets for p in folder.rglob('*.o'))], check=True)
        binary = root / 'client'
        subprocess.run([compiler, *sanitize, '-fuse-ld=lld', '-nostdlib++', '-pthread',
                        '-Wl,--gc-sections,--error-limit=8', *objects, '-Wl,--start-group',
                        *libs, deps, '-Wl,--end-group', '-lglib-2.0', '-ldl', '-lrt', '-lm',
                        '-latomic', '-o', binary], cwd=output, check=True, timeout=90)
        subprocess.run([binary, root / 'ipc'], cwd=root, timeout=20, check=True, env=dict(
            os.environ, ASAN_OPTIONS='detect_leaks=1:halt_on_error=1', UBSAN_OPTIONS='halt_on_error=1'))


if __name__ == '__main__':
    main()
