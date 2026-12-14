# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 Pb 测试编排、项目参数及结果核对。
# Only Pb test orchestration, project parameters and result checks.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Downloads page rows: the production Window::BuildDownloadRows under ASan/UBSan.

The download service, Views and Content are mocked (download_rows_fixture.cc);
the page's CSS rendering is covered by test_internal_page.py, not here.
"""
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
EMBEDDER = ROOT / 'chromium/embedder'
TESTS = ROOT / 'chromium/tests'

source = (EMBEDDER / 'pen_window_downloads.cc').read_text()
helper_start = source.index('std::u16string Bytes(int64_t bytes) {')
helper_end = source.index('\n}\n', helper_start) + 3
start = source.index('std::vector<InternalPageRow> Window::BuildDownloadRows() {')
end = source.index('\n}\n', start) + 3
with tempfile.TemporaryDirectory(prefix='pb-download-rows-') as folder:
    (Path(folder) / 'download_rows_method.inc').write_text(
        'namespace {\n' + source[helper_start:helper_end] + '}  // namespace\n' + source[start:end])
    binary = Path(folder) / 'test'
    subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                    # Production keeps its one-line guard style (built with clang).
                    '-Wno-misleading-indentation',
                    '-fsanitize=address,undefined', '-fno-pie', '-no-pie', '-I' + folder,
                    str(TESTS / 'download_rows_fixture.cc'), '-o', str(binary)], check=True, timeout=300)
    subprocess.run([str(binary)], check=True, timeout=15, env=dict(
        os.environ, ASAN_OPTIONS='halt_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
