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

"""Check Guest value stores with pinned Chromium flags and host archives.

No GN, Ninja, staging, build-directory writes, or devices. All compiler/linker
outputs are temporary. Tests use real base, value_store, and GTest sources,
never components/value_store:test_support or shim APIs. Host execution does not
certify an ARM binary or Guest ExtensionSystem wiring.
"""

import argparse
from pathlib import Path
import shlex
import subprocess
import tempfile

from check_application_chromium_syntax import flags


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path(
        '/srv/Pb-build/research/chromium/chromium-150'))
    parser.add_argument('--out', default='out/dictpen-arm64')
    parser.add_argument('--syntax-only', action='store_true',
                        help='Use production ARM64 flags without linking/running')
    parser.add_argument('--filter', default='EphemeralExtensionStoreTest.*')
    parser.add_argument('--repeat', type=int, default=1)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    source = args.source.resolve()
    output = source / args.out
    host = output / 'clang_x64'
    if not args.syntax_only and not (host / 'obj/base/libbase.a').is_file():
        parser.error('Pinned host base archive unavailable; no build is started.')
    target = (output / 'obj/pen_browser/pen_browser.ninja' if args.syntax_only
              else host / 'obj/base/base.ninja')
    values = flags(target)
    compiler = source / 'third_party/llvm-build/Release+Asserts/bin/clang++'
    arguments = [
        '-I' + str(source / 'third_party/googletest/src/googletest/include'),
        '-I' + str(source / 'third_party/googletest/src/googletest'),
    ]
    for key in ['defines', 'include_dirs', 'cflags', 'cflags_cc', 'module_deps']:
        arguments.extend(shlex.split(values.get(key, '')))
    arguments = [arg for arg in arguments
                 if not arg.startswith('-fcrash-diagnostics-dir=')]
    units = [root / 'chromium/embedder/pen_extension_value_store.cc',
             root / 'chromium/tests/pen_extension_value_store_unittest.cc']
    with tempfile.TemporaryDirectory(prefix='pen-extension-value-store-') as scratch:
        temporary = Path(scratch)
        arguments += ['-fcrash-diagnostics-dir=' + scratch,
                      '-fmodule-name=' + values['cc_module_name'] + '_Private']
        if args.syntax_only:
            for unit in units:
                subprocess.run([str(compiler), *arguments, '-Wno-global-constructors',
                                '-fsyntax-only', str(unit)],
                               cwd=output, check=True, timeout=120)
                print('Real ARM64 Chromium flags syntax OK:', unit.name, flush=True)
            return

        units += [source / 'components/value_store/value_store.cc',
                  source / 'components/value_store/value_store_change.cc',
                  source / 'third_party/googletest/src/googletest/src/gtest-all.cc',
                  source / 'third_party/googletest/src/googletest/src/gtest_main.cc']
        objects = []
        for index, unit in enumerate(units):
            obj = temporary / (str(index) + '.o')
            extra = ['-w'] if 'googletest' in str(unit) else []
            if unit.name.endswith('_unittest.cc'):
                extra += ['-Wno-global-constructors']
            subprocess.run([str(compiler), *arguments, *extra, '-c', str(unit),
                            '-o', str(obj)], cwd=output, check=True, timeout=120)
            objects.append(str(obj))
        # Base's Rust JSON parser/runtime and C++ dependencies are already built.
        # Skip stale thin archives without rebuilding or modifying their members.
        archives = []
        for path in sorted(p for suffix in ('*.a', '*.rlib') for p in host.rglob(suffix)):
            with path.open('rb') as stream:
                thin = stream.read(8) == b'!<thin>\n'
            if thin:
                members = subprocess.check_output([
                    str(compiler.parent / 'llvm-ar'), 't', str(path)], text=True).splitlines()
                if any(not (path.parent / name).is_file() for name in members):
                    continue
            archives.append(str(path))
        directories = [host / 'obj/third_party/boringssl/boringssl_asm',
                       host / 'obj/third_party/perfetto',
                       host / 'obj/third_party/abseil-cpp']
        directories += [host / 'obj/third_party/zlib' / name for name in (
            'zlib_adler32_simd', 'zlib_crc32_simd', 'zlib_slide_hash_simd',
            'zlib_data_chunk_simd')]
        members = sorted(str(p) for directory in directories for p in directory.rglob('*.o'))
        dependencies = temporary / 'source_sets.a'
        subprocess.run([str(compiler.parent / 'llvm-ar'), 'qcs', str(dependencies), *members],
                       check=True, timeout=120)
        archives.append(str(dependencies))
        executable = temporary / 'pen_extension_value_store_tests'
        subprocess.run([str(compiler), '-fuse-ld=lld', '-nostdlib++', '-pthread',
                        '-Wl,--gc-sections,--error-limit=8', *objects,
                        '-Wl,--start-group', *archives, '-Wl,--end-group',
                        '-ldl', '-lrt', '-lm', '-latomic', '-o', str(executable)],
                       cwd=output, check=True, timeout=120)
        subprocess.run([str(executable), '--gtest_filter=' + args.filter,
                        '--gtest_repeat=' + str(args.repeat)], check=True, timeout=120)


if __name__ == '__main__':
    try:
        main()
    except subprocess.CalledProcessError as error:
        raise SystemExit(error.returncode) from None
