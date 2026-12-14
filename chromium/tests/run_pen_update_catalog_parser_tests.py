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

"""Test actual utility HTML parsing and catalog policy, without GN or Ninja.

Compiles Chromium's real XmlParser, XmlReader, configured libxml sources, parser
policy, and Catalog in a temporary directory. Uses existing host base archives.
Transport is the parser's official mojom C++ interface called in-process, not a
replacement HTML parser. This does NOT exercise Mojo transport or utility
sandbox/process launch. --syntax-only checks production ARM64 flags instead.
No SDK/build-directory writes, source staging, devices, or system libxml fallback.
"""

import argparse
from pathlib import Path
import shlex
import subprocess
import tempfile

from check_application_chromium_syntax import flags


def arguments(values, scratch, language='cc'):
    result = []
    for key in ['defines', 'include_dirs', 'cflags', 'cflags_' + language]:
        result.extend(shlex.split(values.get(key, '')))
    if language == 'cc':
        result.extend(shlex.split(values.get('module_deps', '')))
        result += ['-fmodule-name=' + values['cc_module_name'] + '_Private']
    result = [arg for arg in result
              if not arg.startswith('-fcrash-diagnostics-dir=')]
    return [*result, '-fcrash-diagnostics-dir=' + scratch]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path(
        '/srv/Pb-build/research/chromium/chromium-150'))
    parser.add_argument('--out', default='out/dictpen-arm64')
    parser.add_argument('--syntax-only', action='store_true')
    parser.add_argument('--repeat', type=int, default=1)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    source = args.source.resolve()
    output = source / args.out
    host = output / 'clang_x64'
    compiler = source / 'third_party/llvm-build/Release+Asserts/bin/clang++'
    libxml_ninja = host / 'obj/third_party/libxml/libxml.ninja'
    if not args.syntax_only and not (host / 'obj/base/libbase.a').is_file():
        parser.error('Existing host base archive missing; no build is started.')
    units = [root / 'chromium/embedder/pen_update_catalog_parser.cc',
             root / 'chromium/embedder/pen_update_model.cc',
             root / 'chromium/tests/pen_update_catalog_parser_unittest.cc']
    with tempfile.TemporaryDirectory(prefix='pen-update-catalog-') as scratch:
        temporary = Path(scratch)
        target = (output / 'obj/pen_browser/pen_browser.ninja' if args.syntax_only
                  else host / 'obj/base/base.ninja')
        cpp = arguments(flags(target), scratch)
        cpp += [
            '-I' + str(source / 'third_party/googletest/src/googletest/include'),
            '-I' + str(source / 'third_party/googletest/src/googletest'),
            '-I' + str(source / 'third_party/libxml/src/include'),
            '-I' + str(source / 'third_party/libxml/linux/include'),
            '-I' + str(source / 'net/third_party/quiche/src'),
            '-I' + str(source / 'net/third_party/quiche/overrides'),
            '-I' + str(source / 'net/third_party/quiche/src/quiche/common/platform/default'),
            '-DLIBXML_STATIC=',
        ]
        if args.syntax_only:
            for unit in units:
                subprocess.run([str(compiler), *cpp, '-Wno-global-constructors',
                                '-fsyntax-only', str(unit)],
                               cwd=output, check=True, timeout=120)
                print('Real ARM64 flags syntax OK:', unit.name, flush=True)
            return
        # Reuse architecture-independent mojom declarations already generated
        # for the product, after host-specific generated headers in GN flags.
        cpp += ['-I' + str(output / 'gen')]
        units += [source / 'services/data_decoder/xml_parser.cc',
                  source / 'third_party/libxml/chromium/xml_reader.cc',
                  source / 'third_party/libxml/chromium/libxml_utils.cc',
                  source / 'third_party/googletest/src/googletest/src/gtest-all.cc',
                  source / 'third_party/googletest/src/googletest/src/gtest_main.cc']
        objects = []
        for index, unit in enumerate(units):
            obj = temporary / ('cpp-' + str(index) + '.o')
            extra = ['-w'] if 'googletest' in str(unit) else []
            if unit.name == 'pen_update_model.cc' or unit.is_relative_to(source):
                # //base's host flags add signedness diagnostics not enabled
                # on these existing production/third-party targets.
                extra += ['-Wno-sign-conversion']
            if unit.name.endswith('_unittest.cc'):
                extra += ['-Wno-global-constructors']
            subprocess.run([str(compiler), *cpp, *extra, '-c', str(unit),
                            '-o', str(obj)], cwd=output, check=True, timeout=120)
            objects.append(str(obj))
        xml_flags = flags(libxml_ninja)
        c_sources = []
        for line in libxml_ninja.read_text().splitlines():
            if line.startswith('build ') and '.o: ' in line:
                unit = (output / shlex.split(line.split(': ', 1)[1])[1]).resolve()
                if unit.suffix == '.c':
                    c_sources.append(unit)
        if not c_sources:
            parser.error('Pinned libxml source rules missing; no fallback used.')
        for index, unit in enumerate(c_sources):
            obj = temporary / ('xml-' + str(index) + '.o')
            subprocess.run([str(compiler), *arguments(xml_flags, scratch, 'c'),
                            '-x', 'c', '-c', str(unit), '-o', str(obj)],
                           cwd=output, check=True, timeout=120)
            objects.append(str(obj))
        print('Compiled actual utility XmlParser and pinned libxml:',
              len(c_sources), 'C units', flush=True)

        archives = []
        for path in sorted(p for suffix in ('*.a', '*.rlib')
                           for p in host.rglob(suffix)):
            with path.open('rb') as stream:
                thin = stream.read(8) == b'!<thin>\n'
            if thin:
                members = subprocess.check_output([
                    str(compiler.parent / 'llvm-ar'), 't', str(path)],
                    text=True).splitlines()
                if any(not (path.parent / member).is_file() for member in members):
                    continue
            archives.append(str(path))
        directories = [host / 'obj/third_party/boringssl/boringssl_asm',
                       host / 'obj/third_party/perfetto',
                       host / 'obj/third_party/abseil-cpp']
        directories += [host / 'obj/third_party/zlib' / name for name in (
            'zlib_adler32_simd', 'zlib_crc32_simd', 'zlib_slide_hash_simd',
            'zlib_data_chunk_simd')]
        members = sorted(str(p) for directory in directories
                         for p in directory.rglob('*.o'))
        dependencies = temporary / 'source_sets.a'
        subprocess.run([str(compiler.parent / 'llvm-ar'), 'qcs',
                        str(dependencies), *members], check=True, timeout=120)
        binary = temporary / 'catalog_parser_tests'
        subprocess.run([str(compiler), '-fuse-ld=lld', '-nostdlib++', '-pthread',
                        '-Wl,--gc-sections,--error-limit=10', *objects,
                        '-Wl,--start-group', *archives, str(dependencies),
                        '-Wl,--end-group', '-lglib-2.0',
                        '-ldl', '-lrt', '-lm', '-latomic',
                        '-o', str(binary)], cwd=output, check=True, timeout=120)
        subprocess.run([str(binary), '--gtest_repeat=' + str(args.repeat)],
                       check=True, timeout=120)


if __name__ == '__main__':
    try:
        main()
    except subprocess.CalledProcessError as error:
        raise SystemExit(error.returncode) from None
