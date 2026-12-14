// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// main/redraws
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
// Run the production latch method; rendering/protocol boundaries are mocked.
#include <cassert>
#include <cstdint>
#include <string_view>

namespace gfx {
struct Size {
  int width=936,height=280;
  bool operator==(const Size&) const = default;
};
struct Rect {
  Size value;
  explicit Rect(Size size={}) : value(size) {}
  Size size() const { return value; }
  bool IsEmpty() const { return value.width<=0 || value.height<=0; }
};
}
namespace base {
struct CommandLine {
  bool pen=true;
  static CommandLine* ForCurrentProcess() { static CommandLine value;return &value; }
  bool HasSwitch(std::string_view flag) const { assert(flag=="pen-session");return pen; }
};
}
struct State {
  gfx::Rect bounds_dip;
  gfx::Size size_px;
  int tiled_edges=0,window_state=0;
};
class WaylandWindow {
 public:
  struct StateRequest { State state;int serial=7;int64_t viz_seq=-1; };
  struct Weak { bool* alive;explicit operator bool() const { return *alive; } };
  State latched_state_;
  bool alive=true,visible=true,destroy_on_ack=false,invalidate_on_ack=false;
  bool server_resizing=true,queued_frame=false;
  unsigned acks=0,redraws=0,commits=0;
  StateRequest* request=nullptr;
  WaylandWindow* delegate() { assert(alive);return this; }
  int CalculateInsetsInDIP(int state) const { return state; }
  void SetWindowGeometry(const State&) {}
  void UpdateWindowMask() {}
  Weak AsWeakPtr() { return {&alive}; }
  bool IsVisible() const { assert(alive);return visible; }
  void AckConfigure(int serial) {
    assert(serial==7);++acks;
    if(invalidate_on_ack) { assert(request);request->state.size_px={0,0};request->viz_seq=42; }
    if(destroy_on_ack)alive=false;
  }
  void OnDamageRect(const gfx::Rect& rect) {
    assert(alive && acks && !rect.IsEmpty());++redraws;queued_frame=true;
  }
  void Render() {
    if(!queued_frame)return;
    queued_frame=false;server_resizing=false;++commits;
  }
  void LatchStateRequest(const StateRequest& req);
};
#include "latch.inc"

int main(int argc,char** argv) {
  const bool control=argc==2 && std::string_view(argv[1])=="control";
  WaylandWindow w;
  WaylandWindow::StateRequest req;
  w.LatchStateRequest(req);
  assert(w.acks==1);
  if(control) { assert(!w.redraws && w.server_resizing);return 0; }
  // A static page must not need input/JavaScript to commit the resize release.
  assert(w.redraws==1 && w.server_resizing);
  w.Render();assert(!w.server_resizing);
  for(unsigned turn=0;turn<20;++turn) {
    w.server_resizing=true;
    w.LatchStateRequest(req);w.Render();
    assert(!w.server_resizing && w.redraws==turn+2 && w.commits==turn+2);
  }
  unsigned commits=w.commits;
  for(unsigned idle=0;idle<20;++idle)w.Render();
  assert(w.commits==commits); // No persistent redraw loop.
  for(int mode=0;mode<5;++mode) {
    WaylandWindow ignored;
    auto request=req;
    base::CommandLine::ForCurrentProcess()->pen=mode!=0;
    if(mode==1)request.viz_seq=42; // Real frame already supplies the commit.
    if(mode==2)request.serial=-1; // Client-only request, no compositor ACK.
    if(mode==3)ignored.visible=false;
    if(mode==4)request.state.size_px={0,0};
    ignored.LatchStateRequest(request);assert(!ignored.redraws);
  }
  base::CommandLine::ForCurrentProcess()->pen=true;
  WaylandWindow gone;gone.destroy_on_ack=true;
  gone.LatchStateRequest(req);assert(!gone.alive && !gone.redraws);
  WaylandWindow retired;auto retiring=req;
  retired.invalidate_on_ack=true;retired.request=&retiring;
  retired.LatchStateRequest(retiring);assert(retired.redraws==1);
  retired.Render();assert(!retired.server_resizing);
}
