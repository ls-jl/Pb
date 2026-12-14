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
"""Run actual modal close logic against event-targeting/focus boundary doubles."""
import os
from pathlib import Path
import subprocess
import tempfile
from test_mpp_video_encoder_rates import method

ROOT=Path(__file__).resolve().parents[2]
source=(ROOT/'chromium/embedder/pen_web_dialog.cc').read_text()
fixture=r'''
#include <cassert>
#include <memory>
#include <set>
#include <sstream>
#define LOG(level) std::ostringstream()
namespace pen {
struct Keyboard {int cleared=0;void ClearEditor(){++cleared;}};
struct Window {
  Keyboard keyboard;Keyboard* keyboard_=&keyboard;
  bool closing_=false,exiting_=false,dialog_visible=true,interactive=false;
  int updates=0,focus=0;
  std::unique_ptr<int> contents_=std::make_unique<int>(1);
  void UpdateToolbar(){++updates;interactive=!dialog_visible && !closing_ && !exiting_;}
  void RestoreContentInputFocus(){assert(interactive);++focus;}
};
struct WebDialogView {
  Window* window_=nullptr;int serial_=1;bool native_=true,visible=true;
  int *prompt_=nullptr,*accept_=nullptr,*cancel_=nullptr,*message_=nullptr,*origin_=nullptr,*title_=nullptr,*scroll_=nullptr,*card_=nullptr;
  std::set<int> pending_navigation_{1};int* observed=nullptr;
  void SetVisible(bool value){visible=value;if(window_)window_->dialog_visible=value;}
  void RemoveAllChildViews(){}
  void Observe(int* value){observed=value;}
  void CloseSurface();
};
PRODUCTION
}
int main(){
  for(bool native:{false,true}) {
    pen::Window w;pen::WebDialogView v;v.window_=&w;v.native_=native;
    v.CloseSurface();
    assert(!v.visible && !v.native_ && w.interactive && w.updates==1 && w.focus==1);
    if(native)assert(v.pending_navigation_.empty() && v.observed==w.contents_.get());
    // A second native confirmation can acquire input after cancellation.
    w.dialog_visible=true;w.UpdateToolbar();assert(!w.interactive);
    v.visible=true;v.native_=native;v.CloseSurface();assert(w.interactive && w.focus==2);
  }
  for(bool closing:{false,true}) {
    pen::Window w;w.closing_=closing;w.exiting_=!closing;
    pen::WebDialogView v;v.window_=&w;v.CloseSurface();assert(w.updates==0 && w.focus==0);
  }
  pen::WebDialogView orphan;orphan.CloseSurface();assert(!orphan.visible);
}
'''
with tempfile.TemporaryDirectory(prefix='pb-dialog-input-') as folder:
    cpp=Path(folder)/'test.cc';binary=Path(folder)/'test'
    cpp.write_text(fixture.replace('PRODUCTION',method(source,'void WebDialogView::CloseSurface()')))
    subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
        '-fsanitize=address,undefined','-fno-pie','-no-pie',str(cpp),'-o',str(binary)],check=True)
    subprocess.run([str(binary)],check=True,env=dict(os.environ,
        ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
print('Actual modal close restores page targeting before focus; exit does not reopen input')
