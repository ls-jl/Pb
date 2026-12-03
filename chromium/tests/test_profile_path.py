"""Exercise the Profile spelling used by actual BrowserContext construction."""
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
SOURCE = r'''
#include "pen_profile_path.h"
#include <cassert>
int main() {
  using pen::ProfileDirectory;
  assert(ProfileDirectory("/userdisk/pkg//data//browser/profiles/p2/site-data") ==
         "/userdisk/pkg/data/browser/profiles/p2/site-data");
  assert(ProfileDirectory("//tmp///profile//") == "/tmp/profile");
  assert(ProfileDirectory("/tmp/profile") == "/tmp/profile");
  for (auto path : {"", "/", "////", "relative", "/tmp/../other", "/tmp/./profile"})
    assert(!ProfileDirectory(path));
  assert(!ProfileDirectory(std::string_view("/a\0/b", 5)));
  // Lexical normalization does not follow a possible symlink. Filesystem
  // identity/link checks still belong to each resource owner.
  assert(ProfileDirectory("/possible-link//profile") == "/possible-link/profile");
}
'''
with tempfile.TemporaryDirectory(prefix='pb-profile-spelling-') as folder:
    source = Path(folder)/'test.cc'; binary = Path(folder)/'test'
    source.write_text(SOURCE)
    subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
        '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
        '-I'+str(ROOT/'chromium/embedder'), str(source), '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True, env=dict(os.environ,
        ASAN_OPTIONS='halt_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
print('Profile repeated separators normalized; relative, dot and NUL paths rejected')
