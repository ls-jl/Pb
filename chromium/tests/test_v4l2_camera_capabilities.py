# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Sanitize the actual engine helper extracted from its only maintained patch."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
HEADER='media/capture/video/linux/v4l2_capture_capabilities.h'

TEST=r'''
#include "media/capture/video/linux/v4l2_capture_capabilities.h"
#include <cassert>
#include <limits>
#include <set>
using namespace media;
int main() {
  v4l2_capability caps{};
  caps.capabilities=V4L2_CAP_DEVICE_CAPS|V4L2_CAP_VIDEO_OUTPUT|V4L2_CAP_VIDEO_CAPTURE;
  caps.device_caps=V4L2_CAP_VIDEO_CAPTURE_MPLANE|V4L2_CAP_STREAMING;
  assert(V4L2CaptureQueue(caps)==V4L2_BUF_TYPE_VIDEO_CAPTURE_MPLANE);
  for(auto bad:{V4L2_CAP_VIDEO_OUTPUT,V4L2_CAP_VIDEO_OUTPUT_MPLANE,V4L2_CAP_VIDEO_M2M,V4L2_CAP_VIDEO_M2M_MPLANE}) {
    caps.device_caps=V4L2_CAP_VIDEO_CAPTURE_MPLANE|V4L2_CAP_STREAMING|bad;
    assert(!V4L2CaptureQueue(caps));
  }
  caps.device_caps=V4L2_CAP_META_CAPTURE|V4L2_CAP_STREAMING;
  assert(!V4L2CaptureQueue(caps));
  caps.device_caps=V4L2_CAP_VIDEO_CAPTURE;
  assert(!V4L2CaptureQueue(caps));
  caps.capabilities=V4L2_CAP_VIDEO_CAPTURE|V4L2_CAP_STREAMING;
  assert(V4L2CaptureQueue(caps)==V4L2_BUF_TYPE_VIDEO_CAPTURE);
  v4l2_frmsizeenum frame{};
  frame.type=V4L2_FRMSIZE_TYPE_DISCRETE;frame.discrete={960,720};
  assert(V4L2CaptureSizes(frame).size()==1);
  frame.discrete.width=0;assert(V4L2CaptureSizes(frame).empty());
  frame.discrete={8192,8192};assert(V4L2CaptureSizes(frame).empty());
  frame.type=V4L2_FRMSIZE_TYPE_STEPWISE;frame.stepwise={33,961,4,17,721,4};
  auto check=[&](const auto& sizes) {
    assert(!sizes.empty() && sizes.size()<=11);
    std::set<std::pair<unsigned,unsigned>> unique;
    for(auto size:sizes) {
      assert(V4L2CaptureSizeValid(size));
      assert(size.width>=frame.stepwise.min_width && size.width<=frame.stepwise.max_width);
      assert(size.height>=frame.stepwise.min_height && size.height<=frame.stepwise.max_height);
      if(frame.type==V4L2_FRMSIZE_TYPE_STEPWISE) {
        assert((size.width-frame.stepwise.min_width)%frame.stepwise.step_width==0);
        assert((size.height-frame.stepwise.min_height)%frame.stepwise.step_height==0);
      }
      assert(unique.emplace(size.width,size.height).second);
    }
  };
  check(V4L2CaptureSizes(frame,V4L2CaptureSize{936,702}));
  frame.stepwise.step_width=0;assert(V4L2CaptureSizes(frame).empty());
  frame.type=V4L2_FRMSIZE_TYPE_CONTINUOUS;check(V4L2CaptureSizes(frame));
  frame.type=V4L2_FRMSIZE_TYPE_STEPWISE;
  const auto max=std::numeric_limits<uint32_t>::max();
  frame.stepwise={32,max,max,16,max,max};check(V4L2CaptureSizes(frame));
  frame.stepwise={33,32,1,17,721,1};assert(V4L2CaptureSizes(frame).empty());
  frame.type=0;assert(V4L2CaptureSizes(frame).empty());
  v4l2_frmivalenum interval{};
  interval.type=V4L2_FRMIVAL_TYPE_DISCRETE;interval.discrete={1001,30000};
  assert(V4L2CaptureFrameRate(interval) && *V4L2CaptureFrameRate(interval)>29.96f);
  interval.discrete.numerator=0;assert(!V4L2CaptureFrameRate(interval));
  interval.discrete={1,1000};assert(!V4L2CaptureFrameRate(interval));
  interval.type=V4L2_FRMIVAL_TYPE_CONTINUOUS;
  interval.stepwise.min={1001,30000};interval.stepwise.max={1,15};
  assert(V4L2CaptureFrameRate(interval));
  interval.stepwise.max={1,60};assert(!V4L2CaptureFrameRate(interval));
  interval.stepwise.min={max,max};interval.stepwise.max={max,max};
  assert(V4L2CaptureFrameRate(interval)==1.f);
  interval.type=V4L2_FRMIVAL_TYPE_STEPWISE;interval.stepwise.step={0,0};
  assert(!V4L2CaptureFrameRate(interval));
  interval.stepwise.step={1,1};assert(V4L2CaptureFrameRate(interval));
}
'''

class V4L2CameraCapabilities(unittest.TestCase):
    def test_exact_production_helper_under_asan_ubsan(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)
            subprocess.run(['git','apply','--include='+HEADER,
                str(ROOT/'patches/0280-native-v4l2-camera-discovery.patch')],cwd=path,check=True)
            source=path/'test.cc';source.write_text(TEST)
            binary=path/'test'
            subprocess.run(['c++','-std=c++17','-O1','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(path),
                str(source),'-o',str(binary)],check=True,timeout=30)
            subprocess.run([str(binary)],check=True,timeout=10,env=dict(os.environ,
                ASAN_OPTIONS='abort_on_error=1:handle_segv=0:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))

if __name__=='__main__':unittest.main()
