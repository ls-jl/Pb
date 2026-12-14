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
"""Real download directory syscalls and ownership checks under sanitizers."""
import os
from pathlib import Path
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory(prefix='download-files-test-') as folder:
    output=Path(folder)/'test'
    subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
        '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(ROOT/'chromium/embedder'),
        str(ROOT/'chromium/embedder/pen_download_files.cc'),str(ROOT/'chromium/tests/download_files_test.cc'),
        '-o',str(output)],check=True,timeout=60)
    subprocess.run([str(output)],check=True,timeout=15,env=dict(os.environ,
        ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
print('Real download files: confinement, links, inode swaps, locks, collision and deletion passed')
