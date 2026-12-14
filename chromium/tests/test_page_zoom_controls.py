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
"""Run real zoom/button methods with explicit Views, timer and renderer fakes.

This checks decisions, cancellation and IPC counts under ASan/UBSan, not native
gesture recognition, physical presentation, frame rate or device performance.
"""
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile

from test_local_keyboard_press import block_end


def class_body(source, name):
    start = source.index('class ' + name + ' final :')
    end = block_end(source, source.index('{', start))
    return source[start:end] + ';\n'


def method(source, signature):
    start = source.index(signature)
    return source[start:block_end(source, source.index('{', start))] + '\n'


def main():
    project = Path(__file__).resolve().parents[2]
    menus = (project / 'chromium/embedder/pen_window_menus.cc').read_text() + (project/'chromium/embedder/pen_window_page_tools.cc').read_text()
    window = (project / 'chromium/embedder/pen_window.cc').read_text()
    controls = class_body(menus, 'PageZoomControls')
    production = class_body(menus, 'PageZoomButton')
    for name in ('Preview()', 'Step(int direction)', 'Reset()'):
        signature = 'void ' + name
        production += method(controls, signature).replace(signature, 'void PageZoomControls::' + name, 1)
    for signature in ('bool Window::ApplyPageZoom()', 'void Window::RequestPageZoom(int percent)',
                      'void Window::FlushPageZoom()'):
        production += method(menus, signature)
    production += method(window, 'void Window::ResetPageTools()')
    page_tools = menus.split('case Panel::kPageTools: {', 1)[1].split('case Panel::', 1)[0]
    assert 'make_unique<PageZoomControls>' in page_tools
    assert 'PercentSliderControls' not in page_tools
    assert 'kPageZoomMin,kPageZoomMax' not in page_tools
    assert 'UpdatePermissionStatus' not in method(menus, 'bool Window::ApplyPageZoom()')
    assert 'RebuildPanel' not in method(menus, 'void Window::FlushPageZoom()')
    assert 'make_unique<PercentSliderControls>' in menus  # Audio gain is unchanged.
    with tempfile.TemporaryDirectory(prefix='page-zoom-') as directory:
        root = Path(directory)
        (root / 'page-zoom-production.inc').write_text(production)
        binary = root / 'zoom-tests'
        subprocess.run([*shlex.split(os.environ.get('CXX', 'c++')), '-std=c++20', '-O1', '-g',
            '-Wall', '-Wextra', '-Werror', '-UNDEBUG', '-fsanitize=address,undefined',
            '-fno-sanitize-recover=all', '-fno-omit-frame-pointer', '-fno-pie', '-no-pie',
            '-I' + str(root), '-I' + str(project / 'chromium/shared'),
            '-I' + str(project / 'chromium/embedder'),
            str(project / 'chromium/tests/page_zoom_controls_test.cc'), '-o', str(binary)],
            check=True, timeout=90)
        subprocess.run([str(binary)], check=True, timeout=30, env=dict(os.environ,
            ASAN_OPTIONS='detect_leaks=1:halt_on_error=1', UBSAN_OPTIONS='halt_on_error=1:print_stacktrace=1'))
    print('Production zoom buttons, frame backpressure and reset ASan/UBSan passed')


if __name__ == '__main__':
    main()
