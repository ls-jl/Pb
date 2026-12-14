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
"""Check diagnostics production/tests against pinned GN flags, without Ninja.

This is a compile-only check, NOT execution of the C++ unit tests or hardware
acceptance. All compiler scratch files remain outside the upstream worktree.
"""
import argparse
from pathlib import Path
import shlex
import subprocess
import tempfile


def flags(path):
    values = {}
    for line in path.read_text().splitlines():
        key, separator, value = line.partition(' = ')
        if separator and not key.startswith(' '):
            values[key] = value.replace('$:', ':').replace('$$', '$')
    return values


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path(
        '/srv/Pb-build/research/chromium/chromium-150'))
    parser.add_argument('--out', default='out/dictpen-arm64')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    source = args.source.resolve()
    output = source / args.out
    values = flags(output / 'obj/pen_browser/pen_browser.ninja')
    with tempfile.TemporaryDirectory(prefix='pen-diagnostics-syntax-') as scratch:
        arguments = ['-I' + str(root / 'chromium/embedder'),
                     '-I' + str(source / 'third_party/googletest/src/googletest/include')]
        for key in ['defines', 'include_dirs', 'cflags', 'cflags_cc', 'module_deps']:
            arguments.extend(shlex.split(values.get(key, '')))
        arguments = [arg for arg in arguments if not arg.startswith('-fcrash-diagnostics-dir=')]
        arguments += ['-fcrash-diagnostics-dir=' + scratch, '-fsyntax-only',
                      '-fmodule-name=' + values['cc_module_name'] + '_Private']
        for name in ['chromium/embedder/pen_diagnostics.cc',
                     'chromium/tests/pen_diagnostics_unittest.cc']:
            subprocess.run([str(source / 'third_party/llvm-build/Release+Asserts/bin/clang++'),
                            *arguments, str(root / name)], cwd=output,
                           check=True, timeout=120)
            print('Pinned Chromium syntax OK:', name, flush=True)


if __name__ == '__main__':
    main()
