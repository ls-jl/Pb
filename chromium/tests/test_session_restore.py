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
class GURL {
 public:
  explicit GURL(std::string value) : value_(std::move(value)) {}
  bool is_valid() const { return !value_.empty() && value_ != "https:///"; }
  bool SchemeIs(const char* scheme) const { return value_.starts_with(std::string(scheme) + ":"); }
  bool SchemeIsHTTPOrHTTPS() const { return SchemeIs("http") || SchemeIs("https"); }
  bool SchemeIsFile() const { return SchemeIs("file"); }
 private:
  std::string value_;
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
            self.assertIn('127 checks', result.stdout)

    def test_startup_gate_precedes_metadata_and_shader_cache(self):
        text = (PROJECT/'chromium/embedder/pen_browser_main_parts.cc').read_text()
        load = text.index('!store->Load(guest, snapshot.get())')
        gate = text.index('!CanRestoreSession(*snapshot, resume)')
        self.assertLess(load, gate)
        for mutation in ('snapshot->global.find("session_profile_mode")', 'store->SetGlobal(', 'store->DeleteProfile(', 'PrepareShaderCacheRoot('):
            self.assertLess(gate, text.index(mutation))
        self.assertIn('command->HasSwitch("pen-resume-session")),', text)
        self.assertIn('if (!startup_state_) { LOG(ERROR) << "Pen startup state unavailable: " << startup_error_; return 76; }', text)

    def test_diagnostic_target_is_not_a_production_dependency(self):
        text = (PROJECT/'chromium/embedder/BUILD.gn').read_text()
        target = text.split('executable("pen_session_restore_test") {', 1)[1].split('\n}', 1)[0]
        self.assertIn('testonly = true', target)
        production = text.split('executable("pen_browser") {', 1)[1].split('repack("pak")', 1)[0]
        self.assertNotIn(':pen_session_restore_test', production)


if __name__ == '__main__':
    unittest.main()
