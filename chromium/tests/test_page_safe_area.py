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
"""Exercise the patched root extent and TouchHandle implementations on the host."""
import json
import os
from pathlib import Path
import subprocess
import tempfile

from test_local_keyboard_press import block_end

PROJECT = Path(__file__).resolve().parents[2]
SOURCE = Path(os.environ.get(
    'CHROMIUM_SOURCE', '/srv/Pb-build/research/chromium/chromium-150'))
TARGETS = {
    'third_party/blink/renderer/core/paint/paint_layer_scrollable_area.cc':
        'void PaintLayerScrollableArea::UpdateScrollDimensions()',
    'ui/touch_selection/touch_handle.cc': 'bool TouchHandle::WillHandleTouchEvent(',
    'ui/views/touchui/touch_selection_menu_views.cc':
        'void TouchSelectionMenuViews::ButtonPressed(',
}

with tempfile.TemporaryDirectory(prefix='pen-safe-area-') as path:
    root = Path(path)
    revision = json.loads((PROJECT/'chromium/sources.json').read_bytes())['chromium']['revision']
    for name in TARGETS:
        dest = root/name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(subprocess.check_output(
            ['git', '-C', str(SOURCE), 'show', revision+':'+name], timeout=30,
            env=dict(os.environ, GIT_NO_LAZY_FETCH='1')))
    patch_dir = PROJECT/'chromium/patches'
    for entry in (patch_dir/'series').read_text().splitlines():
        subprocess.run(['git', 'apply', *('--include='+name for name in TARGETS),
                        str(patch_dir/entry)], cwd=root, check=True, timeout=30)
    methods = []
    for name, signature in TARGETS.items():
        source = (root/name).read_text()
        pos = source.index(signature)
        methods.append(source[pos:block_end(source, source.index('{', pos))])
    (root/'page-safe-methods.inc').write_text('\n\n'.join(methods))
    canvas = (PROJECT/'chromium/embedder/pen_window.cc').read_text()
    canvas_methods = []
    for signature in ('void SetCapsuleClearance(', 'int capsule_clearance()', 'int viewport_top()',
                      'int page_origin_y()', 'void SetHeadRevealed(', 'void SetKeyboardDocked(',
                      'void CommitHeadClearance(', 'void ApplyTopClearance('):
        pos = canvas.index(signature)
        canvas_methods.append(canvas[pos:block_end(canvas, canvas.index('{', pos))])
    (root/'page-canvas-clearance.inc').write_text('\n'.join(canvas_methods))
    keyboard = (PROJECT/'chromium/embedder/pen_native_keyboard_local.cc').read_text()
    keyboard_methods = []
    for name in ('ApplyPhoneInsets', 'UpdateDockedInsets', 'OnViewportPresented'):
        pos = keyboard.index('void NativeKeyboard::'+name+'(')
        keyboard_methods.append(keyboard[pos:block_end(keyboard, keyboard.index('{', pos))])
    (root/'page-docked-insets.inc').write_text('\n'.join(keyboard_methods))
    binary = root/'safe-area'
    subprocess.run(['c++', '-std=c++20', '-Wall', '-Wextra', '-Werror', '-O1',
                    '-g', '-fno-pie', '-no-pie', '-fsanitize=address,undefined',
                    '-I'+str(root), str(PROJECT/'chromium/tests/page_safe_area_fixture.cc'),
                    '-o', str(binary)], check=True, timeout=60)
    subprocess.run([binary], check=True, timeout=15,
                   env=dict(os.environ, ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',
                            UBSAN_OPTIONS='halt_on_error=1'))
print('Patched scroll extent and handle ownership passed; layout and events mocked.')
