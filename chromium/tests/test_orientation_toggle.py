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
"""Execute the production toggle handler with sensor/IPC boundaries mocked."""
from pathlib import Path
import os
import subprocess
import tempfile
from test_mpp_video_encoder_rates import method

root = Path(__file__).resolve().parents[2]
actual = method((root / 'chromium/embedder/pen_window.cc').read_text(),
                'void Window::ToggleOrientationLock(')
actual += '\n' + method((root / 'chromium/embedder/pen_window.cc').read_text(),
                         'void Window::RotateOrientation(')
fixture = r'''
#include "pen-orientation.h"
#include <cassert>
#include <optional>
struct Orientation {
  std::optional<pen_orientation_state> value;
  unsigned calls = 0, action = 0,mode = 0;
  const std::optional<pen_orientation_state>& state() { return value; }
  void Request(unsigned v,unsigned target=0) { ++calls; action = v;mode=target; }
};
struct Window { Orientation* orientation_ = nullptr;bool closing_=false,exiting_=false;int pending_restart_=0;
  void ToggleOrientationLock();void RotateOrientation(int); };
PRODUCTION
int main() {
  Window window; window.ToggleOrientationLock();
  Orientation client; window.orientation_ = &client;
  window.ToggleOrientationLock(); assert(!client.calls);
  client.value.emplace();
  for (unsigned sensor = PEN_SENSOR_OK; sensor <= PEN_SENSOR_CHECKING; ++sensor) {
    client.value->sensor = sensor; client.value->automatic = 0; client.calls = 0;
    window.ToggleOrientationLock();
    assert(client.calls == (sensor == PEN_SENSOR_OK ? 1u : 0u));
    if (client.calls) assert(client.action == PEN_ORIENT_AUTO);
    client.value->automatic = 1; client.calls = 0;
    window.ToggleOrientationLock();
    assert(client.calls == 1 && client.action == PEN_ORIENT_LOCK);
  }
  client.value->sensor=PEN_SENSOR_UNAVAILABLE;
  for(unsigned mode=0;mode<4;++mode)for(int direction:{-1,1}) {
    client.value->mode=mode;client.value->phase=PEN_ORIENT_IDLE;client.calls=0;
    window.RotateOrientation(direction);
    assert(client.calls==1 && client.action==PEN_ORIENT_MANUAL &&
           client.mode==(mode+(direction>0?1:3))%4);
  }
  for(unsigned phase:{PEN_ORIENT_PREPARING,PEN_ORIENT_ROLLBACK}) {
    client.value->phase=phase;client.calls=0;
    window.RotateOrientation(1);assert(!client.calls);
  }
  client.value->phase=PEN_ORIENT_IDLE;
  for(int invalid:{-4,0,2,4}){window.RotateOrientation(invalid);assert(!client.calls);}
  window.closing_=true;window.RotateOrientation(1);assert(!client.calls);window.closing_=false;
  window.exiting_=true;window.RotateOrientation(1);assert(!client.calls);window.exiting_=false;
  window.pending_restart_=72;window.RotateOrientation(1);assert(!client.calls);window.pending_restart_=0;
  client.value->mode=4;window.RotateOrientation(1);assert(!client.calls);
  client.value.reset();window.RotateOrientation(1);assert(!client.calls);
  window.orientation_=nullptr;window.RotateOrientation(-1);
}
'''
with tempfile.TemporaryDirectory(prefix='pb-orientation-toggle-') as temporary:
    path = Path(temporary)
    (path / 'test.cc').write_text(fixture.replace('PRODUCTION', actual))
    subprocess.run(['c++', '-std=c++20', '-Wall', '-Wextra', '-Werror', '-O1', '-g',
                    '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
                    '-I' + str(root / 'chromium/shared'), str(path / 'test.cc'),
                    '-o', str(path / 'test')], check=True)
    subprocess.run([str(path / 'test')], check=True, env=dict(os.environ,
        ASAN_OPTIONS='detect_leaks=1:halt_on_error=1', UBSAN_OPTIONS='halt_on_error=1'))
print('Production rotation toggle: unavailable/checking/error blocked, working sensor allowed, lock always allowed')
