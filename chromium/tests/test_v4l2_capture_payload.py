# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Exercise the patched production capture-layout validator, not a copy."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
TEST=r'''
#include "media/capture/video/linux/v4l2_capture_payload.h"
#include <cassert>
#include <limits>
using namespace media;
int main() {
  v4l2_format format{};format.type=V4L2_BUF_TYPE_VIDEO_CAPTURE_MPLANE;
  auto& image=format.fmt.pix_mp;image.width=image.height=4;image.field=V4L2_FIELD_NONE;
  image.pixelformat=V4L2_PIX_FMT_NV12;image.num_planes=1;
  image.plane_fmt[0].bytesperline=8;image.plane_fmt[0].sizeimage=48;
  assert(V4L2CaptureFormatValid(format));
  std::array<V4L2CapturePayload,VIDEO_MAX_PLANES> payload{};
  payload[0]={56,49,1};auto plan=V4L2CapturePlan(format,payload,1);
  assert(plan && plan->size==24 && !plan->contiguous && plan->count==2);
  assert(plan->components[0].offset==1 && plan->components[1].offset==33);
  assert(plan->components[1].rows==2 && plan->components[1].bytes==4);
  for(auto invalid:{V4L2CapturePayload{56,57,0},V4L2CapturePayload{56,49,50},
      V4L2CapturePayload{0,0,0},V4L2CapturePayload{56,43,0}}) {
    payload[0]=invalid;assert(!V4L2CapturePlan(format,payload,1));
  }
  payload[0]={56,49,1};assert(!V4L2CapturePlan(format,payload,2));
  image.pixelformat=V4L2_PIX_FMT_NV12M;image.num_planes=2;
  image.plane_fmt[0].sizeimage=32;
  image.plane_fmt[1].bytesperline=8;image.plane_fmt[1].sizeimage=16;
  payload[0]={40,33,1};payload[1]={24,18,2};
  plan=V4L2CapturePlan(format,payload,2);assert(plan && plan->size==24 && !plan->contiguous);
  assert(plan->components[1].plane==1 && plan->components[1].offset==2);
  image.plane_fmt[1].bytesperline=3;assert(!V4L2CapturePlan(format,payload,2));
  image.plane_fmt[1].bytesperline=8;
  assert(V4L2CaptureFormatValid(format));
  auto original=format;assert(V4L2CaptureSameFormat(original,format));
  image.plane_fmt[1].sizeimage=17;assert(!V4L2CaptureSameFormat(original,format));
  image.plane_fmt[1].sizeimage=16;
  image.pixelformat=V4L2_PIX_FMT_YUV420M;image.num_planes=3;
  image.plane_fmt[1].bytesperline=image.plane_fmt[2].bytesperline=4;
  image.plane_fmt[1].sizeimage=image.plane_fmt[2].sizeimage=8;
  payload[1]={16,9,1};payload[2]={16,10,2};
  plan=V4L2CapturePlan(format,payload,3);assert(plan && plan->size==24 && plan->count==3);
  assert(plan->components[2].plane==2 && plan->components[2].rows==2);
  image.num_planes=0;assert(!V4L2CaptureFormatValid(format));
  image.num_planes=VIDEO_MAX_PLANES+1;assert(!V4L2CaptureFormatValid(format));
  format={};format.type=V4L2_BUF_TYPE_VIDEO_CAPTURE;
  auto& single=format.fmt.pix;single.width=single.height=4;
  single.pixelformat=V4L2_PIX_FMT_NV12;single.bytesperline=4;single.sizeimage=24;
  payload[0]={24,24,0};plan=V4L2CapturePlan(format,payload,1);
  assert(plan && plan->contiguous && plan->size==24);
  single.bytesperline=std::numeric_limits<uint32_t>::max();assert(!V4L2CaptureFormatValid(format));
  single.bytesperline=4;single.width=3;assert(!V4L2CaptureFormatValid(format));
  single.pixelformat=V4L2_PIX_FMT_YUYV;single.bytesperline=6;assert(!V4L2CaptureFormatValid(format));
  single.width=4;single.pixelformat=V4L2_PIX_FMT_MJPEG;single.bytesperline=0;single.sizeimage=24;
  payload[0]={40,33,3};plan=V4L2CapturePlan(format,payload,1);
  assert(plan && plan->contiguous && plan->size==30 && plan->components[0].offset==3);
  payload[0].offset=33;assert(!V4L2CapturePlan(format,payload,1));
  single.pixelformat=0;assert(!V4L2CaptureFormatValid(format));
}
'''

class V4L2CapturePayloadTests(unittest.TestCase):
    def test_production_offsets_strides_planes_and_limits_under_sanitizers(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)
            for name,header in (
                ('0280-native-v4l2-camera-discovery.patch','v4l2_capture_capabilities.h'),
                ('0290-native-v4l2-multiplanar-streaming.patch','v4l2_capture_payload.h')):
                subprocess.run(['git','apply','--include=media/capture/video/linux/'+header,
                    str(ROOT/'patches'/name)],cwd=path,check=True)
            source=path/'test.cc';source.write_text(TEST)
            binary=path/'test'
            subprocess.run(['c++','-std=c++17','-O1','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(path),
                str(source),'-o',str(binary)],check=True,timeout=30)
            subprocess.run([str(binary)],check=True,timeout=10,env=dict(os.environ,
                ASAN_OPTIONS='abort_on_error=1:handle_segv=0:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))

if __name__=='__main__':unittest.main()
