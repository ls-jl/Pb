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
"""Code-generate the real verifier entry point with its own ARM64 GN flags.

The isolated process uses exceptions for its native journal. Chromium itself
keeps its normal no-exceptions/module configuration. Never run Ninja or write
the pinned output tree from this check.
"""
import json
from pathlib import Path
import shlex
import subprocess
import tempfile
from check_application_chromium_syntax import flags

ROOT = Path(__file__).resolve().parents[2]
SOURCE = Path('/srv/Pb-build/research/chromium/chromium-150')
OUTPUT = SOURCE/'out/dictpen-arm64'
values = flags(OUTPUT/'obj/pen_browser/pen-update-verify.ninja')
arguments = []
for key in ('defines', 'include_dirs', 'cflags', 'cflags_cc', 'module_deps'):
    arguments.extend(shlex.split(values.get(key, '')))
assert '-fexceptions' in arguments and '-fmodules' not in arguments, 'Regenerate the actual verifier GN configuration'
with tempfile.TemporaryDirectory(prefix='pen-update-verify-codegen-') as temporary:
    include = Path(temporary)
    for manifest, prefix in [('chromium/embedder/overlay.json', ROOT/'chromium/embedder'),
                             ('chromium/shared/overlay.json', ROOT)]:
        for original, destination in json.loads((ROOT/manifest).read_text()).items():
            path = include/destination
            path.parent.mkdir(parents=True, exist_ok=True)
            path.symlink_to(prefix/original)
    arguments = [a for a in arguments if not a.startswith('-fcrash-diagnostics-dir=')]
    subprocess.run([str(SOURCE/'third_party/llvm-build/Release+Asserts/bin/clang++'),
                    '-I'+temporary, '-I'+str(include/'pen_browser'), *arguments,
                    '-fcrash-diagnostics-dir='+temporary, '-c',
                    str(ROOT/'chromium/embedder/pen_update_verify_main.cc'),
                    '-o', str(include/'verify.o')], cwd=OUTPUT, check=True, timeout=90)
    print('Actual verifier ARM64 GN codegen passed; isolated exception-enabled process, no Ninja')
