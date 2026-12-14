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
"""Exercise actual state-color/theme transition methods, with mock Views boundaries."""
import os
from pathlib import Path
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parents[2]
source=(ROOT/'chromium/embedder/pen_local_keyboard_view.cc').read_text()

def method(signature, replacement=None):
    first=source.index(signature)
    brace=source.index('{',first)
    depth=1;end=brace+1
    while depth:
        depth+=(source[end]=='{')-(source[end]=='}');end+=1
    body=source[first:end]
    return body.replace(signature,replacement,1) if replacement else body

with tempfile.TemporaryDirectory(prefix='keyboard-theme-view-') as temporary:
    root=Path(temporary)
    (root/'keyboard-theme-methods.inc').write_text('\n'.join([
        method('void ConfigureColors(bool dark, bool selected, bool primary,bool bare=false)',
               'void LocalKeyboardButton::ConfigureColors(bool dark, bool selected, bool primary,bool bare)'),
        method('void UpdateColors() override', 'void LocalKeyboardButton::UpdateColors()'),
        method('void LocalKeyboardView::StyleAction('),
    ]))
    binary=root/'theme-view'
    subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
        '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(root),
        '-I'+str(ROOT/'chromium/embedder'),str(ROOT/'chromium/tests/local_keyboard_theme_view_test.cc'),
        '-o',str(binary)],check=True,timeout=60)
    subprocess.run([str(binary)],check=True,timeout=20,env=dict(os.environ,
        ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
print('Production color methods: hover/press/focus/disabled/selection and light-dark-light reset passed; Views painter mocked')
