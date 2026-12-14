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
"""Application regressions against production code; no device or engine build.

Content/Views painting is mocked for the extracted, otherwise unmodified panel
methods. Supervisor children are host scripts. No URL-parser double is used.
Real GURL preference/IPv4 tests live in pen_session_restore_test.cc and require
the Chromium test target; the standalone GLib tests cannot certify that parser.
"""
import fcntl
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_mpp_video_encoder_rates import method
from supervisor_runtime_fixture import stage_runtime_boundary

PROJECT = Path(__file__).resolve().parents[2]
FLAGS = ['-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
         '-fsanitize=address,undefined', '-fno-pie', '-no-pie']
ENV = dict(os.environ, ASAN_OPTIONS='halt_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1')

PANEL = Path(__file__).with_name('panel_lifecycle_fixture.cc').read_text()

WESTON = '''#!/usr/bin/python3
import os, signal, socket, time
from pathlib import Path
server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
server.bind(str(Path(os.environ['XDG_RUNTIME_DIR']) / 'pen-chromium'))
signal.signal(signal.SIGTERM, lambda *_: exit(0))
while True: time.sleep(.01)
'''

BROWSER = '''#!/usr/bin/python3
import json, os, sys
from pathlib import Path
var = Path(os.environ['CHROMIUM_VAR_DIR'])
counter = var / 'attempts'
attempt = int(counter.read_text()) + 1 if counter.exists() else 1
counter.write_text(str(attempt))
(var / 'arguments').write_text(json.dumps(sys.argv[1:]))
case = os.environ['APP_TEST_CASE']
if case in ('ready-exit', 'ready-restart-fail') and attempt == 1:
    generation = next(arg.split('=', 1)[1] for arg in sys.argv
                      if arg.startswith('--pen-control-generation='))
    receipt = Path(os.environ['XDG_RUNTIME_DIR']) / 'browser-ready'
    receipt.write_text('\\n'.join((os.environ['CHROMIUM_SESSION_ID'], generation, str(os.getpid()))))
    receipt.chmod(0o600)
if case == 'stale-ready-marker':
    (var / 'browser-ready').write_text(os.environ['CHROMIUM_SESSION_ID'])
if case == 'ready-restart-fail' and attempt == 1: raise SystemExit(73)
raise SystemExit(0 if case in ('exit-zero', 'ready-exit', 'stale-ready-marker') else 42)
'''


class ApplicationRegressions(unittest.TestCase):
    def test_keyboard_rotation_lease_uses_actual_writer(self):
        code = r'''
#include "pen_exit.h"
#include "pen-orientation.h"
#include <cassert>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <string>
#include <sys/stat.h>
#include <unistd.h>
int main(int argc,char** argv) {
  assert(argc==2);
  const std::string directory=argv[1],session(32,'a');
  assert(!mkdir(directory.c_str(),0700));
  const auto file=directory+"/orientation-keyboard.v1";
  pen_orientation_keyboard value{};
  value.magic=PEN_ORIENTATION_MAGIC;value.version=1;value.generation=7;
  value.observed_ns=123456789;
  std::memcpy(value.session,session.data(),session.size());
  for(unsigned opened:{0u,1u,0u}) {
    value.open=opened;
    const std::string bytes(reinterpret_cast<const char*>(&value),sizeof(value));
    assert(pen::WriteSessionFile(directory,PEN_ORIENTATION_KEYBOARD_FILE,bytes));
    struct stat st{};assert(!lstat(file.c_str(),&st) && S_ISREG(st.st_mode));
    assert((st.st_mode&0777)==0600 && st.st_uid==geteuid() && st.st_nlink==1);
    std::ifstream input(file,std::ios::binary);
    const std::string saved{std::istreambuf_iterator<char>(input),{}};
    assert(saved==bytes && saved.size()==sizeof(value));
    pen_orientation_keyboard read{};std::memcpy(&read,saved.data(),sizeof(read));
    assert(pen_orientation_keyboard_valid(&read,std::span<const char,32>(session.data(),32),7,value.observed_ns+1));
    assert(!pen_orientation_keyboard_valid(&read,std::span<const char,32>(session.data(),32),8,value.observed_ns+1));
    assert(!pen_orientation_keyboard_valid(&read,std::span<const char,32>(session.data(),32),7,
        value.observed_ns+PEN_ORIENTATION_KEYBOARD_LEASE_NS));
  }
  assert(!pen::WriteSessionFile(directory,"orientation-keyboard.v2","bad"));
  assert(!pen::WriteSessionFile(directory,"../orientation-keyboard.v1","bad"));
  assert(!pen::WriteSessionFile(directory,"arbitrary-file","bad"));
  assert(!pen::WriteSessionFile(directory,PEN_ORIENTATION_KEYBOARD_FILE,std::string(4097,'a')));
  assert(!chmod(directory.c_str(),0755));
  assert(!pen::WriteSessionFile(directory,PEN_ORIENTATION_KEYBOARD_FILE,"bad"));
  assert(!chmod(directory.c_str(),0700));
  assert(std::filesystem::remove_all(directory)==2);
}
'''
        with tempfile.TemporaryDirectory(prefix='app-keyboard-lease-') as temporary:
            path = Path(temporary) / 'lease.cc'
            path.write_text(code)
            binary = path.with_suffix('')
            subprocess.run(['c++', *FLAGS, '-I' + str(PROJECT / 'chromium/embedder'),
                            '-I' + str(PROJECT / 'chromium/shared'), str(path),
                            str(PROJECT / 'chromium/embedder/pen_exit.cc'), '-o', str(binary)],
                           check=True, timeout=45)
            subprocess.run([str(binary), str(Path(temporary) / 'ipc')], env=ENV, check=True, timeout=10)

    def test_capsule_address_returns_to_the_displayed_page(self):
        source = (PROJECT / 'chromium/embedder/pen_window.cc').read_text()
        fixture = Path(__file__).with_name('capsule_address_fixture.cc').read_text()
        code = fixture.replace('PRODUCTION_METHODS', method(source, 'void Window::UpdateCapsuleAddress('))
        with tempfile.TemporaryDirectory(prefix='app-capsule-address-') as temporary:
            path = Path(temporary) / 'address.cc'
            path.write_text(code)
            binary = path.with_suffix('')
            subprocess.run(['c++', *FLAGS, str(path), '-o', str(binary)], check=True, timeout=45)
            subprocess.run([str(binary)], env=ENV, check=True, timeout=10)

    def test_content_focus_handoff_executes_actual_guards(self):
        source = (PROJECT / 'chromium/embedder/pen_window.cc').read_text()
        implementation = method(source, 'void Window::RestoreContentInputFocus(')
        fixture = Path(__file__).with_name('content_focus_fixture.cc').read_text()
        with tempfile.TemporaryDirectory(prefix='app-content-focus-') as temporary:
            path = Path(temporary) / 'focus.cc'
            path.write_text(fixture.replace('PRODUCTION_METHODS', implementation))
            binary = path.with_suffix('')
            subprocess.run(['c++', *FLAGS, str(path), '-o', str(binary)], check=True, timeout=45)
            subprocess.run([str(binary)], env=ENV, check=True, timeout=10)

    def test_panel_stack_executes_actual_show_back_and_close(self):
        source = (PROJECT / 'chromium/embedder/pen_window_menus.cc').read_text() + (PROJECT/'chromium/embedder/pen_window_toolbar.cc').read_text() + (PROJECT/'chromium/embedder/pen_window_gestures.cc').read_text() + (PROJECT/'chromium/embedder/pen_window_internal.cc').read_text()
        methods = '\n'.join(method(source, result + ' Window::' + name + '(')
            for result, name in (('void', 'CancelToolbarVisibility'), ('void', 'ShowPanel'),
                ('void', 'BackPanel'), ('void', 'ClosePanel'), ('void', 'DismissPanel'),
                ('bool', 'CanNavigateChrome'), ('void', 'NavigateChrome'), ('bool', 'CanSwipeBack')))
        with tempfile.TemporaryDirectory(prefix='app-panels-') as temporary:
            root = Path(temporary)
            path = root / 'panel.cc'
            path.write_text(PANEL.replace('PRODUCTION_METHODS', methods))
            history = PROJECT / 'chromium/embedder/pen_internal_history.cc'
            binary = root / 'panel'
            subprocess.run(['c++', *FLAGS, str(history), '-I' + str(PROJECT / 'chromium/embedder'),
                            str(path), '-o', str(binary)], check=True, timeout=45)
            subprocess.run([str(binary)], env=ENV, check=True, timeout=10)

    def test_drm_fallback_executes_actual_resolver(self):
        with tempfile.TemporaryDirectory(prefix='app-drm-') as temporary:
            binary = Path(temporary) / 'drm'
            subprocess.run(['c++', *FLAGS, '-I' + str(PROJECT / 'jsapi/src/jsapi_browser'),
                            str(PROJECT / 'jsapi/src/jsapi_browser/BrowserDisplayConfig.cpp'),
                            str(PROJECT / 'jsapi/tests/browser_display_config_test.cpp'),
                            '-o', str(binary)], check=True, timeout=45)
            subprocess.run([str(binary)], env=ENV, check=True, timeout=10)

    def test_supervisor_preflight_and_session_readiness(self):
        with tempfile.TemporaryDirectory(prefix='app-supervisor-') as temporary:
            root = Path(temporary)
            binary = root / 'supervisor'
            subprocess.run(['c++', *FLAGS, '-DPEN_SUPERVISOR_HOST_TEST', '-pthread',
                            '-I' + str(PROJECT / 'chromium/embedder'),
                            str(PROJECT / 'chromium/runtime/pen-supervisor.cc'),
                            str(PROJECT / 'chromium/embedder/pen_exit.cc'), '-lsqlite3',
                            '-o', str(binary)], check=True, timeout=60)
            for name, text in [('weston', WESTON), ('pen_browser', BROWSER)]:
                path = root / name
                path.write_text(text)
                path.chmod(0o755)
            stage_runtime_boundary(root)
            session = 'a' * 32
            environment = {key: value for key, value in ENV.items() if not key.startswith('CHROMIUM_')}
            environment.update(CHROMIUM_SESSION_ID=session, CHROMIUM_GPU_MODE='off',
                CHROMIUM_MPP_MODE='off', CHROMIUM_DRM_DEVICE='/dev/dri/card2', CHROMIUM_OUTPUT_MODE='cooperative',
                CHROMIUM_PEN_GPU_LIBRARY_SCOPE='scoped', CHROMIUM_DIAGNOSTIC_NO_SANDBOX='1',
                CHROMIUM_TEST_TIMEOUT='15', CHROMIUM_PANEL_WIDTH='960', CHROMIUM_PANEL_HEIGHT='266',
                CHROMIUM_PANEL_ROTATION='270', CHROMIUM_SCANOUT_X='107', CHROMIUM_SCANOUT_Y='0',
                APP_TEST_CASE='early-error')
            index = 0

            def run(url='about:blank', **changes):
                nonlocal index
                index += 1
                var = root / str(index)
                var.mkdir(mode=0o700)
                (var / 'browser-session').write_text(session)
                (var / 'browser-session').chmod(0o600)
                env = dict(environment, CHROMIUM_VAR_DIR=str(var), **changes)
                result = subprocess.run([str(binary), url], env=env, capture_output=True, text=True, timeout=25)
                self.assertNotIn('AddressSanitizer', result.stderr)
                self.assertNotIn('runtime error:', result.stderr)
                receipt = json.loads((var / 'browser-exit.json').read_text())
                self.assertEqual(receipt['session'], session)
                self.assertEqual(receipt['code'], result.returncode, result.stderr)
                self.assertEqual((var / 'browser-exit.json').stat().st_mode & 0o777, 0o600)
                return result, receipt, var

            for changes, phase in [({'CHROMIUM_PANEL_WIDTH': 'bad'}, 'display_or_timeout_configuration'),
                    ({'CHROMIUM_AUDIO_MIXER': 'bad'}, 'audio_or_gpu_configuration'),
                    ({'CHROMIUM_OUTPUT_MODE': 'bad'}, 'preflight'),
                    ({'CHROMIUM_TEST_TIMEOUT': '0'}, 'parent_death_guard'),
                    ({'CHROMIUM_RESUME_SESSION': 'bad'}, 'restore_configuration')]:
                result, receipt, var = run(**changes)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(receipt['reason'], 'start_failed')
                self.assertFalse(receipt['everReady'])
                self.assertEqual(receipt['phase'], phase, result.stderr)
                self.assertFalse((var / 'attempts').exists())
            module = root/'modules/pen-shell.so'
            module.unlink()
            result, receipt, var = run()
            self.assertEqual(receipt['phase'], 'runtime_directories_or_shared_memory')
            self.assertIn('missing bundled Weston module pen-shell.so', result.stderr)
            self.assertFalse((var/'attempts').exists())
            module.touch()
            marker = root / 'runtime-capabilities'
            marker.write_text('invalid\n')
            result, receipt, var = run()
            self.assertEqual(result.returncode, 2)
            self.assertEqual(receipt['phase'], 'runtime_capabilities')
            self.assertFalse((var / 'attempts').exists())
            marker.unlink()
            for url in ['javascript:alert(1)', 'httpsx://x', 'https:/x']:
                result, receipt, var = run(url)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(receipt['phase'], 'launch_url_scheme')
                self.assertFalse((var / 'attempts').exists())
            # This is a scheme gate, not URL/IPv4 parser acceptance.
            for url in ['HTTPS://example.test/?q=a%26admin%3D1', 'HtTp://example.test/',
                        'FiLe:///tmp/fixture.html', 'ABOUT:blank']:
                result, receipt, var = run(url)
                self.assertEqual(result.returncode, 42, result.stderr)
                self.assertEqual(receipt['reason'], 'start_failed')
                self.assertFalse(receipt['everReady'])
                self.assertIn(url, json.loads((var / 'arguments').read_text()))
            for case, reason, ready in [('exit-zero', 'start_failed', False),
                    ('stale-ready-marker', 'start_failed', False),
                    ('ready-exit', 'user_shutdown', True), ('ready-restart-fail', 'crash', True)]:
                result, receipt, var = run(APP_TEST_CASE=case)
                self.assertEqual(receipt['reason'], reason, result.stderr)
                self.assertEqual(receipt['everReady'], ready)
                self.assertEqual((var / 'attempts').read_text(), '2' if 'restart' in case else '1')
            # A competing supervisor cannot write a failure over the real owner.
            with (var / 'session.lock').open('r+') as lock:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                before = (var / 'browser-exit.json').read_bytes()
                result = subprocess.run([str(binary), 'about:blank'], env=dict(environment,
                    CHROMIUM_VAR_DIR=str(var)), capture_output=True, text=True, timeout=10)
                self.assertEqual(result.returncode, 2)
                self.assertEqual((var / 'browser-exit.json').read_bytes(), before)
            self.assertFalse(list(root.glob('ipc-*')), 'Owned fixture IPC was not released')


if __name__ == '__main__':
    unittest.main()
