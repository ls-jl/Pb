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
"""Run the native license reader, routes, history and UI under ASan/UBSan.

Standalone host fixture; no upstream checkout, build output, network or device.
The Chromium JSON/string/hash and task/Views interfaces are adapted in the fixture.
"""
import os
from pathlib import Path
import shlex
import subprocess
import tempfile

from test_mpp_video_encoder_rates import method


def main():
    embedder = Path(__file__).resolve().parents[1] / 'embedder'
    internal = (embedder / 'pen_window_internal.cc').read_text()
    menu = (embedder / 'pen_window_menus.cc').read_text()
    about = menu[menu.index('case Panel::kAbout:\n'):menu.index('case Panel::kUpdate:\n')]
    assert 'navigate("licenses",Panel::kLicenses)' in about
    presentation = (embedder / 'pen_internal_page.cc').read_text()
    assert 'base::EscapeForHTML(base::UTF16ToUTF8(row.text))' in presentation
    assert 'base::EscapeForHTML(base::UTF16ToUTF8(row.detail))' in presentation
    assert 'data-kind=note][data-value=license]' in presentation
    routes = internal[internal.index('namespace {'):internal.index('bool Window::InternalPageVisible(')]
    licenses = internal[internal.index('namespace licenses {'):internal.index('void Window::ClearInternalPage(')]
    assert 'https://' not in licenses.replace('https://github.com/ls-jl', '')
    production = '\n'.join((routes, method(internal, 'bool Window::OpenInternalAddress('),
                            licenses, method(menu, 'bool Window::AcceptPanelReply('),
                            method(menu, 'const char* PanelName(')))
    confirm = method(menu, 'void Window::ConfirmEdit(')
    production += '\n' + confirm[:confirm.index('  if(kind=="store_search")')] + '\n}\n'
    flags = shlex.split(subprocess.check_output(
        ['pkg-config', '--cflags', '--libs', 'glib-2.0', 'sqlite3'], text=True))
    with tempfile.TemporaryDirectory(prefix='pb-license-ui-') as folder:
        root = Path(folder)
        (root / 'license_production.inc').write_text(production)
        fixture = Path(__file__).with_name('test_internal_licenses_fixture.cc')
        binary = root / 'fixture'
        subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                        '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
                        '-I' + folder, '-I' + str(embedder), str(fixture),
                        str(embedder / 'pen_internal_history.cc'), str(embedder / 'pen_strings.cc'),
                        *flags, '-o', str(binary)], check=True, timeout=150)
        subprocess.run([str(binary)], check=True, timeout=35, cwd=root, env=dict(
            os.environ, ASAN_OPTIONS='halt_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
    print('License routes, catalog/text validation, offline search, pagination, '
          'navigation and stale replies passed (host ASan/UBSan, adapted Chromium boundaries).')


if __name__ == '__main__':
    main()
