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
"""Execute real diagnostics C++ tests using existing pinned host base archives.

No Ninja, staging, build-directory writes, devices, uploads, or shim base APIs.
Requires the host GN toolchain's already-built base/Rust dependencies. Compiler
and linker outputs are temporary. This does not certify ARM hardware behavior.
"""
import argparse
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile

from check_diagnostics_chromium_syntax import flags


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path(
        '/srv/Pb-build/research/chromium/chromium-150'))
    parser.add_argument('--out', default='out/dictpen-arm64')
    parser.add_argument('--filter', default='DiagnosticsTest.*')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    sys.path.insert(0,str(root/'chromium'))
    from stage_embedder import stage
    source = args.source.resolve()
    output = source / args.out
    host = output / 'clang_x64'
    if not (host / 'obj/base/libbase.a').is_file():
        parser.error('Pinned host base archive is unavailable; no build is started.')
    compiler = source / 'third_party/llvm-build/Release+Asserts/bin/clang++'
    values = flags(host / 'obj/base/base.ninja')
    arguments = ['-I' + str(root / 'chromium/embedder'),
                 '-I' + str(source / 'third_party/googletest/src/googletest/include'),
                 '-I' + str(source / 'third_party/googletest/src/googletest')]
    for key in ['defines', 'include_dirs', 'cflags', 'cflags_cc', 'module_deps']:
        arguments.extend(shlex.split(values.get(key, '')))
    arguments = [arg for arg in arguments if not arg.startswith('-fcrash-diagnostics-dir=')]
    with tempfile.TemporaryDirectory(prefix='pen-diagnostics-native-') as scratch:
        temporary = Path(scratch)
        stage(temporary)
        arguments[:0]=['-I'+str(temporary),'-I'+str(temporary/'pen_browser')]
        arguments += ['-fcrash-diagnostics-dir=' + scratch,
                      '-fmodule-name=' + values['cc_module_name'] + '_Private']
        units = [root / 'chromium/embedder/pen_diagnostics.cc',
                 root / 'chromium/tests/pen_diagnostics_unittest.cc',
                 source / 'third_party/zlib/google/compression_utils.cc',
                 source / 'third_party/zlib/google/compression_utils_portable.cc',
                 source / 'third_party/googletest/src/googletest/src/gtest-all.cc',
                 source / 'third_party/googletest/src/googletest/src/gtest_main.cc']
        objects = []
        for index, unit in enumerate(units):
            obj = temporary / (str(index) + '.o')
            extra = ['-w'] if 'googletest' in str(unit) else []
            if unit.name.endswith('_unittest.cc'):
                # GTest's registration intentionally uses global constructors.
                extra += ['-Wno-global-constructors']
            subprocess.run([str(compiler), *arguments, *extra, '-c', str(unit), '-o', str(obj)],
                           cwd=output, check=True, timeout=120)
            objects.append(str(obj))
        # Existing host dependencies include base's Rust JSON parser and its
        # runtime. Lazy archive extraction avoids pulling unrelated components.
        archives = []
        for p in sorted(p for suffix in ('*.a', '*.rlib') for p in host.rglob(suffix)):
            # Some unrelated, partially cleaned GN targets leave thin archive
            # indexes whose members no longer exist. Never rebuild those.
            with p.open('rb') as stream:
                thin = stream.read(8) == b'!<thin>\n'
            if thin:
                members = subprocess.check_output([
                    str(compiler.parent / 'llvm-ar'), 't', str(p)], text=True).splitlines()
                if any(not (p.parent / name).is_file() for name in members):
                    continue
            archives.append(str(p))
        source_sets = [host / 'obj/third_party/boringssl/boringssl_asm']
        source_sets += [host / 'obj/third_party/zlib' / name for name in (
            'zlib_adler32_simd', 'zlib_crc32_simd', 'zlib_slide_hash_simd', 'zlib_data_chunk_simd')]
        source_sets += [host / 'obj/third_party/perfetto', host / 'obj/third_party/abseil-cpp']
        members = sorted(str(p) for directory in source_sets for p in directory.rglob('*.o'))
        dependencies = temporary / 'source_sets.a'
        subprocess.run([str(compiler.parent / 'llvm-ar'), 'qcs', str(dependencies), *members],
                       check=True, timeout=120)
        archives.append(str(dependencies))
        executable = temporary / 'pen_diagnostics_tests'
        subprocess.run([str(compiler), '-fuse-ld=lld', '-nostdlib++', '-pthread',
                        '-Wl,--gc-sections,--error-limit=8', *objects, '-Wl,--start-group', *archives,
                        '-Wl,--end-group', '-ldl', '-lrt', '-lm', '-latomic',
                        '-o', str(executable)], cwd=output, check=True, timeout=120)
        subprocess.run([str(executable), '--gtest_filter=' + args.filter],
                       check=True, timeout=120)


if __name__ == '__main__':
    try:
        main()
    except subprocess.CalledProcessError as error:
        raise SystemExit(error.returncode) from None
