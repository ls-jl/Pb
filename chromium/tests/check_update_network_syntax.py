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
"""Real update downloader/network headers and pinned flags; never Ninja or staging."""
import argparse
from pathlib import Path
import shlex
import subprocess
import tempfile
from check_application_chromium_syntax import flags

ROOT = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--source', type=Path, default=Path('/srv/Pb-build/research/chromium/chromium-150'))
parser.add_argument('--out', default='out/dictpen-arm64')
args = parser.parse_args()
source = args.source.resolve()
output = source / args.out
values = flags(output / 'obj/pen_browser/pen_browser.ninja')
with tempfile.TemporaryDirectory(prefix='pen-update-network-syntax-') as temporary:
    include = Path(temporary)
    (include / 'pen_browser').symlink_to(ROOT / 'chromium/embedder', target_is_directory=True)
    arguments = ['-I' + temporary, '-I' + str(include / 'pen_browser')]
    for key in ('defines', 'include_dirs', 'cflags', 'cflags_cc', 'module_deps'):
        arguments.extend(shlex.split(values.get(key, '')))
    arguments = [arg for arg in arguments if not arg.startswith('-fcrash-diagnostics-dir=')]
    arguments += ['-fcrash-diagnostics-dir=' + temporary, '-fsyntax-only',
                  '-fmodule-name=' + values['cc_module_name'] + '_Private']
    for name in ('pen_service_network.cc', 'pen_update_download.cc', 'pen_update_sources.cc'):
        subprocess.run([str(source / 'third_party/llvm-build/Release+Asserts/bin/clang++'),
            *arguments, str(ROOT / 'chromium/embedder' / name)], cwd=output, check=True, timeout=120)
        print('Real Chromium syntax OK:', name, flush=True)
