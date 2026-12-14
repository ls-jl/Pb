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
"""Check the bounded production timing accumulator, not device latency."""
from pathlib import Path
import os
import re
import subprocess
import tempfile
from test_mpp_video_encoder_rates import method
P=Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory(prefix='pb-keyboard-performance-') as temporary:
 binary=Path(temporary)/'test'
 subprocess.run(['c++','-std=c++17','-O1','-g','-Wall','-Wextra','-Werror',
  '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(P/'chromium/embedder'),
  str(P/'chromium/tests/keyboard_performance_test.cc'),'-o',str(binary)],check=True)
 subprocess.run([str(binary)],check=True,env=dict(os.environ,
  ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1'))
 actual=method((P/'chromium/embedder/pen_native_keyboard_local.cc').read_text(),
               'void NativeKeyboard::OpenLocal(')
 activation=re.search(r'if \(([^;{}]+) &&\s*!performance_\)\s*performance_=std::make_unique<KeyboardPerformance>\(\);',actual)
 assert activation,'The production keyboard timing activation could not be extracted'
 activation=activation.group(0)
 source=Path(temporary)/'activation.cc'
 source.write_text(r'''
#include <cassert>
#include <cstdlib>
#include <memory>
#include <string_view>
#include "pen_keyboard_performance.h"
namespace base {
class CommandLine {
 public:
  static CommandLine* ForCurrentProcess() { static CommandLine value; return &value; }
  bool HasSwitch(std::string_view key) const { return key=="pen-diagnostics" && diagnostic; }
  bool diagnostic=false;
};
}
int main() {
  using pen::KeyboardPerformance;
  std::unique_ptr<KeyboardPerformance> performance_;
  setenv("CHROMIUM_CAPTURE_SOCKET","/run/ignored-test-socket",1);
  const auto activate=[&] {
''' + activation + r'''
  };
  activate(); assert(!performance_);
  base::CommandLine::ForCurrentProcess()->diagnostic=true;
  unsetenv("CHROMIUM_CAPTURE_SOCKET"); activate(); assert(performance_);
  auto* original=performance_.get();
  performance_->Record(KeyboardPerformance::kCaret,110000);
  activate(); assert(performance_.get()==original);
  assert(performance_->Take()[KeyboardPerformance::kCaret].count==1);
  performance_.reset();base::CommandLine::ForCurrentProcess()->diagnostic=false;
  activate();assert(!performance_);
}
''')
 activation_binary=Path(temporary)/'activation'
 subprocess.run(['c++','-std=c++17','-O1','-g','-Wall','-Wextra','-Werror',
  '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(P/'chromium/embedder'),
  str(source),'-o',str(activation_binary)],check=True)
 subprocess.run([str(activation_binary)],check=True,env=dict(os.environ,
  ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1'))
print('Production keyboard timing histogram/reset/disabled scope passed ASan/UBSan')
print('Production keyboard timing activation follows admitted diagnostics, not inherited environment')
paint=method((P/'chromium/embedder/pen_local_keyboard_preview.cc').read_text(),
             'void LocalKeyboardPreview::OnPaint(')
for name,operation in (('CaretLayout','text_->GetUpdatedCursorBounds()'),
                       ('GlyphPaint','text_->Draw(canvas, false)')):
 marker='TRACE_EVENT0("ui", "LocalKeyboardPreview::'+name+'")'
 assert marker in paint and paint.index(marker)<paint.index(operation)
assert 'TRACE_EVENT1' not in paint and 'TRACE_EVENT2' not in paint
print('Preview trace separates layout and glyph paint without retaining input arguments')
