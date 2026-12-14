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
