# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Exercise the shared restore policy and real SQLite under ASan/UBSan.

Host URL methods are an explicit boundary, not Chromium parser coverage. The
separate ARM64 pen_session_restore_test target runs the same cases with GURL.
"""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

PROJECT = Path(__file__).resolve().parents[2]
URL_BOUNDARY = r'''
#include <string>
#include <string_view>
#include <glib.h>
class GURL {
 public:
  explicit GURL(std::string value) : value_(std::move(value)) {
    GUri* uri = g_uri_parse(value_.c_str(), G_URI_FLAGS_NONE, nullptr);
    if (uri) {
      if (const char* host = g_uri_get_host(uri)) host_ = host;
      user_ = g_uri_get_userinfo(uri) != nullptr;
      port_ = g_uri_get_port(uri) >= 0;
      g_uri_unref(uri);
    }
  }
  bool is_valid() const { return !value_.empty() && value_ != "https:///"; }
  bool SchemeIs(const char* scheme) const { return value_.starts_with(std::string(scheme) + ":"); }
  bool SchemeIsHTTPOrHTTPS() const { return SchemeIs("http") || SchemeIs("https"); }
  bool SchemeIsFile() const { return SchemeIs("file"); }
  std::string_view host() const { return host_; }
  bool has_username() const { return user_; }
  bool has_password() const { return user_; }
  bool has_port() const { return port_; }
 private:
  std::string value_, host_;
  bool user_ = false, port_ = false;
};
'''


class RestoreTests(unittest.TestCase):
    def test_shared_policy_real_store_and_retention(self):
        with tempfile.TemporaryDirectory(prefix='pen-restore-policy-') as directory:
            root = Path(directory)
            (root/'pen_browser').symlink_to(PROJECT/'chromium/embedder', target_is_directory=True)
            (root/'url').mkdir()
            (root/'url/gurl.h').write_text(URL_BOUNDARY)
            libraries = subprocess.check_output(['pkg-config', '--cflags', '--libs', 'sqlite3', 'glib-2.0'], text=True).split()
            binary = root/'policy'
            subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                            '-fsanitize=address,undefined', '-fno-pie', '-no-pie', '-pthread',
                            '-I'+str(root), str(PROJECT/'chromium/embedder/tests/pen_session_restore_test.cc'),
                            str(PROJECT/'chromium/embedder/pen_browser_store.cc'),
                            str(PROJECT/'chromium/embedder/pen_preferences.cc'), *libraries, '-o', str(binary)],
                           check=True, timeout=60)
            result = subprocess.run([str(binary), str(root/'data')], text=True, capture_output=True, timeout=15,
                                    env=dict(os.environ, ASAN_OPTIONS='halt_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
            self.assertEqual(result.returncode, 0, result.stdout+result.stderr)
            self.assertFalse(result.stderr, result.stderr)
            self.assertIn('129 checks', result.stdout)

    def test_startup_gate_precedes_metadata_and_shader_cache(self):
        text = (PROJECT/'chromium/embedder/pen_browser_main_parts.cc').read_text()
        load = text.index('!store->Load(guest, snapshot.get())')
        gate = text.index('!CanRestoreSession(*snapshot, resume)')
        self.assertLess(load, gate)
        for mutation in ('snapshot->global.find("session_profile_mode")', 'store->SetGlobal(', 'store->DeleteProfile(', 'PrepareShaderCacheRoot('):
            self.assertLess(gate, text.index(mutation))
        self.assertIn('command->HasSwitch("pen-resume-session")),', text)
        self.assertIn('if (!startup_state_) { LOG(ERROR) << "Pen startup state unavailable: " << startup_error_; return 76; }', text)

    def test_extension_loading_still_requires_the_current_enabled_registry(self):
        text = (PROJECT/'chromium/embedder/pen_window.cc').read_text()
        load = text.split('void Window::Load(const GURL& url) {', 1)[1].split('\n}', 1)[0]
        self.assertIn('RestorableExtensionNavigation(url)', load)
        self.assertIn('extensions_content::IsEnabledExtensionURL(context_.get(), url)', load)
        self.assertNotIn('bilibili', load)

    def test_diagnostic_target_is_not_a_production_dependency(self):
        text = (PROJECT/'chromium/embedder/BUILD.gn').read_text()
        target = text.split('executable("pen_session_restore_test") {', 1)[1].split('\n}', 1)[0]
        self.assertIn('testonly = true', target)
        production = text.split('executable("pen_browser") {', 1)[1].split('repack("pak")', 1)[0]
        self.assertNotIn(':pen_session_restore_test', production)


if __name__ == '__main__':
    unittest.main()
