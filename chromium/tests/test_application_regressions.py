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

PANEL = r'''
#include "pen_ui_model.h"
#include <cassert>
#include <cstdint>
#include <map>
#include <optional>
#include <string>
#include <vector>
struct Log { template<class T> Log& operator<<(const T&) { return *this; } };
#define LOG(level) Log()
namespace base {
struct CommandLine {
  static CommandLine* ForCurrentProcess() { static CommandLine command; return &command; }
  bool HasSwitch(const char*) { return false; }
};
}
namespace views { void* CreateSolidBackground(int) { return nullptr; } }
int Background(bool) { return 0; }
struct View {
  struct Rect { int y() const { return 37; } };
  Rect GetVisibleRect() { return {}; }
  void SetVisible(bool) {}
  void SetBackground(void*) {}
};
struct Keyboard {
  void ClearEditor() {}
  bool blocked=false;
  void SetWebInputBlocked(bool value) { blocked=value; }
};
struct Timer {int stops=0;void Stop(){++stops;}};
namespace pen {
struct Window {
  bool exiting_=false,pending_restart_=false,tabs_open_=false,pages_has_next_=true,dark_=false;
  int* editor_=nullptr;
  View view;
  View *tabs_scroll_=&view,*dismiss_=&view,*panel_header_=&view;
  Keyboard keyboard;
  Keyboard* keyboard_=&keyboard;
  Panel panel_=Panel::kNone;
  std::map<Panel,int> panel_offsets_;
  std::vector<Panel> panel_stack_;
  std::vector<int> pages_{1};
  int page_offset_=99,panel_epoch_=0,last_offset=-1,refreshes=0;
  std::string status_;
  Timer toolbar_timer_;
  std::optional<bool> pending_toolbar_visibility_=false;
  bool scroll_tracking_=false,scroll_confirmed_top_=false;
  uint64_t toolbar_visibility_epoch_=0;
  void RebuildPanel(int offset) { last_offset=offset; }
  void UpdateToolbar() {}
  void RefreshPages() { ++refreshes; }
  void RefreshProfiles() {}
  void RefreshExtensions() {}
  void ShowPanel(Panel,bool=false);
  void BackPanel();
  void ClosePanel();
  void CancelToolbarVisibility();
};
PRODUCTION_METHODS
}
int main() {
  using namespace pen;
  for (Panel leaf : {Panel::kHistory,Panel::kBookmarks}) {
    Window w;
    w.ShowPanel(Panel::kMenu);
    assert(!w.pending_toolbar_visibility_ && w.toolbar_visibility_epoch_==1 && w.toolbar_timer_.stops==1);
    w.ShowPanel(leaf);
    assert(w.panel_stack_==std::vector<Panel>{Panel::kMenu});
    assert(w.pages_.empty() && w.page_offset_==0 && !w.pages_has_next_ && w.refreshes==1);
    w.pages_={5};w.page_offset_=2;
    w.ShowPanel(Panel::kEdit);
    assert(w.panel_stack_==std::vector<Panel>({Panel::kMenu,leaf}));
    w.BackPanel();
    assert(w.panel_==leaf && w.last_offset==37 && w.pages_==std::vector<int>{5} && w.page_offset_==2);
    w.BackPanel();
    assert(w.panel_==Panel::kMenu && w.panel_stack_.empty() && w.last_offset==37 && w.keyboard.blocked);
    w.BackPanel();
    assert(w.panel_==Panel::kNone && !w.keyboard.blocked);
    w.ShowPanel(leaf);
    w.ShowPanel(Panel::kTabs);
    assert(w.panel_stack_.empty());
    w.BackPanel();assert(w.panel_==Panel::kNone);
    w.ShowPanel(leaf);w.ShowPanel(Panel::kMenu);
    assert(w.panel_stack_.empty());
    w.BackPanel();assert(w.panel_==Panel::kNone);
    w.exiting_=true;w.ShowPanel(leaf);assert(w.panel_==Panel::kNone);
  }
}
'''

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
    receipt = Path(os.environ['XDG_RUNTIME_DIR']) / 'browser-ready'
    epoch = next(a.split('=', 1)[1] for a in sys.argv if a.startswith('--pen-control-generation='))
    receipt.write_text('\\n'.join((os.environ['CHROMIUM_SESSION_ID'], epoch, str(os.getpid()))))
    receipt.chmod(0o600)
if case == 'ready-restart-fail' and attempt == 1: raise SystemExit(73)
raise SystemExit(0 if case in ('exit-zero', 'ready-exit') else 42)
'''


class ApplicationRegressions(unittest.TestCase):
    def test_panel_stack_executes_actual_show_back_and_close(self):
        source = (PROJECT / 'chromium/embedder/pen_window_menus.cc').read_text()
        methods = '\n'.join(method(source, 'void Window::' + name + '(')
                            for name in ('CancelToolbarVisibility', 'ShowPanel', 'BackPanel', 'ClosePanel'))
        with tempfile.TemporaryDirectory(prefix='app-panels-') as temporary:
            root = Path(temporary)
            path = root / 'panel.cc'
            path.write_text(PANEL.replace('PRODUCTION_METHODS', methods))
            binary = root / 'panel'
            subprocess.run(['c++', *FLAGS, '-I' + str(PROJECT / 'chromium/embedder'),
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
