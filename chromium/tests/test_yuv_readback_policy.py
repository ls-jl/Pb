#!/usr/bin/env python3
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Compile the delivered selector itself; matrix/pixel correctness needs GPU tests."""
from pathlib import Path
import re
import subprocess
import tempfile

project=Path(__file__).resolve().parents[2]
patch=(project/'chromium/patches/0170-pen-rtc-yuv-readback-color.patch').read_text()
added='\n'.join(line[1:] for line in patch.splitlines() if line.startswith('+') and not line.startswith('+++'))
function=re.search(r'SkYUVColorSpace PenYuvReadbackColorSpace\(\) \{.*?\n\}',added,re.S)
assert function,'Delivered production color selector missing'
with tempfile.TemporaryDirectory() as temporary:
    root=Path(temporary)
    source=root/'test.cc'
    source.write_text('''#include <cassert>
#include <string>
enum SkYUVColorSpace { kJPEG_Full_SkYUVColorSpace, kRec601_Limited_SkYUVColorSpace };
namespace base {
class CommandLine {
 public:
  static CommandLine* ForCurrentProcess() { static CommandLine line; return &line; }
  bool HasSwitch(const char* name) { assert(std::string(name)=="pen-runtime"); return enabled; }
  bool enabled=false;
};
}
'''+function.group(0)+'''
int main() {
  assert(PenYuvReadbackColorSpace()==kJPEG_Full_SkYUVColorSpace);
  base::CommandLine::ForCurrentProcess()->enabled=true;
  assert(PenYuvReadbackColorSpace()==kRec601_Limited_SkYUVColorSpace);
  base::CommandLine::ForCurrentProcess()->enabled=false;
  assert(PenYuvReadbackColorSpace()==kJPEG_Full_SkYUVColorSpace);
}
''')
    binary=root/'test'
    subprocess.run(['c++','-std=c++17','-O1','-Wall','-Wextra','-Werror',
        '-fsanitize=address,undefined','-fno-pie','-no-pie',str(source),'-o',str(binary)],check=True)
    subprocess.run([str(binary)],check=True,timeout=10)
print('Production YUV selector ASan/UBSan: Pen limited/ordinary full; not pixel acceptance')
