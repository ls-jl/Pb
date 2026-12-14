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
"""Real store operations and competing SQLite writers under sanitizers."""
import os
from pathlib import Path
import subprocess
import tempfile

project=Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory() as temporary:
    root=Path(temporary);binary=root/'shutdown-budget'
    libraries=subprocess.check_output(['pkg-config','--cflags','--libs','sqlite3','glib-2.0'],text=True).split()
    subprocess.run(['c++','-std=c++17','-O1','-Wall','-Wextra','-Werror',
        '-fsanitize=address,undefined','-fno-pie','-no-pie','-pthread',
        '-I'+str(project/'chromium/embedder'),str(project/'chromium/tests/browser_shutdown_budget_test.cc'),
        str(project/'chromium/embedder/pen_browser_store.cc'),*libraries,'-o',str(binary)],check=True)
    for mode in ('held','released','ordinary'):
        subprocess.run([str(binary),str(root/mode),mode],check=True,timeout=8,
            env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
print('Production browser store: shared shutdown deadline, rollback and early release passed')
