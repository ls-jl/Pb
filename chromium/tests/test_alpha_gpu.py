# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Actual GPU reduction resource owner, mocked GL boundaries, no GPU claims."""
from pathlib import Path
import os
import subprocess
import tempfile

project = Path(__file__).resolve().parents[2]
sdk = Path(os.environ.get('CHROMIUM_SDK_ROOT', '/srv/Pb-build/sdk')) / 'debian12-arm64'
if not (sdk / 'usr/include/GLES3/gl31.h').is_file():
    print('SKIP GPU owner API-boundary test: local ARM64 SDK headers unavailable')
else:
    with tempfile.TemporaryDirectory(prefix='pen-alpha-gpu-test-') as directory:
        for name in ('alpha_gpu_test','alpha_context_test'):
            binary = Path(directory) / name
            subprocess.run(['cc', '-std=c11', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                '-fsanitize=address,undefined', '-fno-pie', '-no-pie', '-idirafter', str(sdk/'usr/include'),
                '-I'+str(sdk/'usr/include/libdrm'), str(project/'chromium/tests'/ (name+'.c')), '-o', str(binary)], check=True)
            subprocess.run([str(binary)], check=True, timeout=20,
                env={**os.environ, 'ASAN_OPTIONS': 'abort_on_error=1:detect_leaks=1', 'UBSAN_OPTIONS': 'halt_on_error=1'})
