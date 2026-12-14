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
"""Execute the actual native canvas view with bounded Views/animation seams."""
from pathlib import Path
import os
import subprocess
import tempfile
from test_local_keyboard_press import block_end

ROOT=Path(__file__).resolve().parents[2]
source=(ROOT/'chromium/embedder/pen_window.cc').read_text()
start=source.index('class PageCanvasView final')
body=source[start:block_end(source,source.index('{',start))]+';\n'
with tempfile.TemporaryDirectory(prefix='pb-page-canvas-view-') as temporary:
    directory=Path(temporary)
    (directory/'actual-canvas.inc').write_text(body)
    binary=directory/'test'
    subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
        '-fsanitize=address,undefined','-fno-pie','-no-pie',
        '-I'+str(directory),'-I'+str(ROOT/'chromium/embedder'),'-I'+str(ROOT/'chromium/shared'),
        str(ROOT/'chromium/tests/page_canvas_view_fixture.cc'),'-o',str(binary)],check=True,timeout=60)
    subprocess.run([str(binary)],check=True,timeout=15,env=dict(os.environ,
        ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
