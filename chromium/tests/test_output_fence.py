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
"""Exercise production output-fence fallback without modifying EGL capabilities."""
import os
from pathlib import Path
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parents[2]
sdk=Path(os.environ.get('CHROMIUM_SDK_ROOT','/srv/Pb-build/sdk'))/'debian12-arm64/usr/include'
with tempfile.TemporaryDirectory(prefix='pen-output-fence-') as directory:
    binary=Path(directory)/'test'
    subprocess.run(['cc','-std=c11','-O1','-g','-Wall','-Wextra','-Werror',
        '-idirafter',str(sdk),'-fsanitize=address,undefined','-fno-pie','-no-pie',
        str(ROOT/'chromium/tests/output_fence_test.c'),
        '-Wl,--wrap=ioctl,--wrap=dlopen,--wrap=dlsym,--wrap=dlclose','-ldl','-o',str(binary)],check=True)
    subprocess.run([str(binary)],check=True,timeout=10,env=dict(os.environ,
        ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
print('Actual output fence: context/error guards, pending/success/error sync files and FD/sync cleanup passed')
