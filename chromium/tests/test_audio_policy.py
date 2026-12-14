# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Sanitize the same native audio policy used by the production service."""
import os
from pathlib import Path
import subprocess
import tempfile

with tempfile.TemporaryDirectory() as directory:
    binary=Path(directory)/'audio-policy-test'
    subprocess.run([os.environ.get('HOST_CXX','c++'),'-std=c++17','-O1','-g',
        '-Wall','-Wextra','-Werror','-fsanitize=address,undefined','-fno-pie','-no-pie',
        str(Path(__file__).with_name('audio_policy_test.cc')),'-o',str(binary)],check=True,timeout=30)
    subprocess.run([str(binary)],check=True,timeout=10,stdin=subprocess.DEVNULL,
        env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:handle_segv=0:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
print('Production single-output audio policy ASan/UBSan passed')
