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
"""Run actual native controller reply/privacy branches under ASan/UBSan."""
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
source = (ROOT/'chromium/embedder/pen_native_keyboard_local.cc').read_text()

def block(start, end):
    first = source.index(start)
    return source[first:source.index(end, first)]

with tempfile.TemporaryDirectory(prefix='pen-local-controller-') as temporary:
    root = Path(temporary)
    (root/'local-keyboard-controller.inc').write_text(
        block('bool Sensitive(', '}  // namespace') +
        block('void NativeKeyboard::LocalQueryReady(', 'void NativeKeyboard::InsertLocal('))
    binary = root/'controller'
    subprocess.run(['c++', '-std=c++17', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
        '-fsanitize=address,undefined', '-fno-pie', '-no-pie', '-I'+str(root),
        '-I'+str(ROOT/'chromium/input-method'),
        '-I'+str(ROOT/'chromium/embedder'),
        str(ROOT/'chromium/tests/local_keyboard_controller_test.cc'), '-o', str(binary)],
        check=True, timeout=60)
    subprocess.run([str(binary)], check=True, timeout=15,
        env=dict(os.environ, ASAN_OPTIONS='detect_leaks=1:halt_on_error=1', UBSAN_OPTIONS='halt_on_error=1'))
print('Production local keyboard replies: stale-job, previous-session, coalescing, close and password-history guards passed')
