# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Execute exact production callbacks; host boundaries do not prove GPU output."""
from pathlib import Path
import argparse
import os
import subprocess
import tempfile

PROJECT = Path(__file__).resolve().parents[2]


def callbacks(source):
    # Fixed top-level function boundaries include the complete current body,
    # including the RGA branch (left off in this ordinary-backend host target).
    spans = (
        ('static void cancel_fence_sources(', '\nstatic void presentation_failed('),
        ('static void presentation_failed(', '\nstatic void log_kms_failure('),
        ('static int fence_timeout(', '\nstatic int paint_gl_frame('),
        ('static int fence_ready(', '\nstatic int watch_fence('),
    )
    return '\n'.join(source[source.index(begin):source.index(end, source.index(begin))]
                     for begin, end in spans)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group()
    inputs.add_argument('--baseline', help='Explicit Git revision for a failing old-callback control')
    inputs.add_argument('--source', type=Path, help='Explicit archived production source for a negative control')
    args = parser.parse_args()
    path = PROJECT/'chromium/platform/pen-backend.c'
    source = (subprocess.check_output(['git', 'show', args.baseline+':chromium/platform/pen-backend.c'],
                                     cwd=PROJECT, text=True) if args.baseline else (args.source or path).read_text())
    with tempfile.TemporaryDirectory(prefix='pen-acquire-callbacks-') as directory:
        root = Path(directory)
        (root/'backend-acquire-callbacks.inc').write_text(callbacks(source))
        binary = root/'test'
        sdk = Path(os.environ.get('CHROMIUM_SDK_ROOT','/srv/Pb-build/sdk'))/'debian12-arm64'
        collector = 'static int collect_acquire_fences(' in source
        if collector:
            start = source.index('static int collect_acquire_fences(')
            end = source.index('\nstatic int paint_gl_frame(',start)
            with (root/'backend-acquire-callbacks.inc').open('a') as output:
                output.write(source[start:end])
        subprocess.run(['cc', '-std=c11', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
            '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
            *(['-DPEN_TEST_COLLECTOR'] if collector else []),
            '-idirafter',str(sdk/'usr/include'),'-I'+str(sdk/'usr/include/pixman-1'),
            '-I'+str(PROJECT/'chromium/platform'), '-I'+str(root),
            str(PROJECT/'chromium/tests/backend_acquire_fence_test.c'),
            '-l:libpixman-1.so.0','-l:libwayland-server.so.0','-o', str(binary)], check=True)
        subprocess.run([str(binary)], check=True, timeout=10,
            env={**os.environ, 'ASAN_OPTIONS':'abort_on_error=1:detect_leaks=1',
                 'UBSAN_OPTIONS':'halt_on_error=1'})
