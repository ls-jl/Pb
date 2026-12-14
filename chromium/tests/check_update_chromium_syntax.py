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
"""Compile production update changes with pinned ARM64 flags, without Ninja."""
from pathlib import Path
import shlex
import subprocess
import tempfile
from check_diagnostics_chromium_syntax import flags

root=Path(__file__).resolve().parents[2]
source=Path('/srv/Pb-build/research/chromium/chromium-150')
output=source/'out/dictpen-arm64'
values=flags(output/'obj/pen_browser/pen_browser.ninja')
with tempfile.TemporaryDirectory(prefix='pen-update-syntax-') as directory:
    scratch=Path(directory)
    (scratch/'pen_browser').symlink_to(root/'chromium/embedder',target_is_directory=True)
    args=['-I'+str(scratch),'-I'+str(root/'chromium/embedder')]
    for key in ['defines','include_dirs','cflags','cflags_cc','module_deps']:
        args.extend(shlex.split(values.get(key,'')))
    args=[arg for arg in args if not arg.startswith('-fcrash-diagnostics-dir=')]
    args+=['-fcrash-diagnostics-dir='+directory,'-fsyntax-only',
           '-fmodule-name='+values['cc_module_name']+'_Private']
    for name in ['pen_update_resume.cc','pen_update_model.cc','pen_update_sources.cc',
                 'pen_update_download.cc','pen_update_controller.cc']:
        subprocess.run([str(source/'third_party/llvm-build/Release+Asserts/bin/clang++'),
                        *args,str(root/'chromium/embedder'/name)],
                       cwd=output,check=True,timeout=120)
        print('ARM64 Chromium syntax OK:',name,flush=True)
