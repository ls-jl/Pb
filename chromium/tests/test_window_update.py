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
"""Execute real update UI methods, model/version code and localized strings.

Views metrics/rendering, controller/network/storage and WeakPtr are explicit
boundaries. This is host ASan/UBSan logic coverage, not Chromium rendering,
package installation, a rebuilt engine receipt, or device acceptance.
"""
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest
from test_mpp_video_encoder_rates import method

ROOT = Path(__file__).resolve().parents[2]
EMBEDDER = ROOT / 'chromium/embedder'


class WindowUpdate(unittest.TestCase):
    def test_actual_ui_stages_controls_notes_notice_and_lifecycle(self):
        code = Path(__file__).with_name('window_update_fixture.cc').read_text()
        header = (EMBEDDER / 'pen_update_controller.h').read_text()
        download = (EMBEDDER / 'pen_update_download.h').read_text()
        for placeholder, source, signature in [
            ('PRODUCTION_STAGES', header, 'enum class UpdateStage'),
            ('PRODUCTION_PROGRESS', download, 'struct DownloadProgress'),
            ('PRODUCTION_SNAPSHOT', header, 'struct UpdateSnapshot'),
            ('PRODUCTION_UPDATE_CONSENT', (EMBEDDER / 'pen_window.h').read_text(), 'struct UpdateConsent'),
            ('PRODUCTION_DIAGNOSTICS_STATUS', header, 'struct DiagnosticsStatus'),
        ]:
            code = code.replace(placeholder, method(source, signature) + ';')
        source = (EMBEDDER / 'pen_window_update.cc').read_text()
        # Native geometry/GPU acquisition is a separate read-only platform
        # boundary; keep all diagnostics panel/action bodies unchanged.
        source = source.replace(method(source, 'void Window::ConfigureDiagnostics('), '')
        code = code.replace('PRODUCTION_UPDATE_SOURCE', source[source.index('namespace pen {'):])
        menus = (EMBEDDER / 'pen_window_menus.cc').read_text() + (EMBEDDER/'pen_window_toolbar.cc').read_text() + (EMBEDDER/'pen_window_session.cc').read_text()
        code = code.replace('PRODUCTION_CANCEL_TOOLBAR', method(menus, 'void Window::CancelToolbarVisibility('))
        code = code.replace('PRODUCTION_BEGIN_RESTART', method(menus, 'bool Window::BeginRestart('))
        code = code.replace('PRODUCTION_CANCEL_RESTART', method(menus, 'void Window::CancelRestart('))
        with tempfile.TemporaryDirectory(prefix='pen-window-update-') as temporary:
            path = Path(temporary) / 'test.cc'
            binary = path.with_suffix('')
            path.write_text(code)
            subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
                *shlex.split(subprocess.check_output(['pkg-config','--cflags','glib-2.0'],text=True)),
                '-I' + str(EMBEDDER), '-I' + str(ROOT / 'chromium/tests/update_host'), str(path),
                str(EMBEDDER / 'pen_update_model.cc'), str(EMBEDDER / 'pen_strings.cc'),
                str(EMBEDDER / 'pen_preferences.cc'),
                *shlex.split(subprocess.check_output(['pkg-config','--libs','glib-2.0'],text=True)),
                '-o', str(binary)],
                check=True, timeout=60)
            subprocess.run([str(binary)], check=True, timeout=15, env=dict(os.environ,
                ASAN_OPTIONS='abort_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))


if __name__ == '__main__':
    unittest.main()
