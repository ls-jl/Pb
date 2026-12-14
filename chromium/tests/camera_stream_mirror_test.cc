// Copyright (c) 2026 ls-jl.
// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
//
// 本文件是 Pb 项目的一部分。
// 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
//
// This file is part of Pb.
// Choose GNU AGPL version 3 only, or separate written authorization
// from the applicable rightsholder(s), limited to the rights expressly granted.
//
// 第三方材料仍适用其原有许可。
// Third-party materials remain under their respective licenses.
#include "pen_camera_orientation.h"
#include "media/capture/video/linux/v4l2_camera_stream_orientation.h"
#include <algorithm>
#include <cassert>
#include <climits>
#include <cstring>

#ifndef PEN_REAL_LIBYUV
// Explicit dependency boundary: the separate pinned-source run below exercises
// actual libyuv pixels. This run also injects a converter failure.
namespace libyuv {
bool fail_conversion = false;
int NV12Mirror(const uint8_t* y, int ys, const uint8_t* uv, int uvs,
    uint8_t* dy, int dys, uint8_t* duv, int duvs, int w, int h) {
  assert(w > 0 && h > 0 && ys == w && uvs == w && dys == w && duvs == w);
  assert(uv == y + w*h && duv == dy + w*h && dy != y);
  if (fail_conversion) return -1;
  for (int row=0;row<h;++row) for (int x=0;x<w;++x) dy[row*w+x]=y[row*w+w-1-x];
  for (int row=0;row<h/2;++row) for (int x=0;x<w;x+=2) {
    duv[row*w+x]=uv[row*w+w-2-x]; duv[row*w+x+1]=uv[row*w+w-1-x];
  }
  return 0;
}
}
#endif

int main() {
  using namespace pen;
  CameraOrientationProfile orange{960,266,270,270,113,0,"/dev/input/by-path/hyn_ts"};
  CameraOrientationProfile y02{936,280,270,270,0,0,"/dev/input/by-path/sitronix_ts_spi"};
  assert(std::string_view(CameraStreamMirrorProfile(orange))=="orange");
  assert(std::string_view(CameraStreamMirrorProfile(y02))=="y02");
  assert(!CameraStreamMirrorProfile({568,1210,180,180,0,0,"/dev/input/by-path/hyn_ts"}));
  for (auto p : {orange,y02}) {
    auto q=p; q.width.reset(); assert(!CameraStreamMirrorProfile(q));
    q=p; q.direction=0; assert(!CameraStreamMirrorProfile(q));
    q=p; q.touch_direction=180; assert(!CameraStreamMirrorProfile(q));
    q=p; q.touch_y=1; assert(!CameraStreamMirrorProfile(q));
    q=p; q.touch_x.reset(); assert(!CameraStreamMirrorProfile(q));
    q=p; q.touch="/dev/input/event5"; assert(!CameraStreamMirrorProfile(q));
    q=p; std::swap(q.width,q.height); assert(!CameraStreamMirrorProfile(q));
    q=p; q.touch_x=0; if (p.width==960) assert(!CameraStreamMirrorProfile(q));
  }
  using namespace media;
  v4l2_capability cap{};
  std::memcpy(cap.driver,"rkisp_v8",sizeof("rkisp_v8"));
  std::memcpy(cap.card,"rkisp_selfpath",sizeof("rkisp_selfpath"));
  std::memcpy(cap.bus_info,"platform:rkisp-vir1",sizeof("platform:rkisp-vir1"));
  auto allowed=[&](const v4l2_capability& c,v4l2_buf_type type,bool fixed,
      std::string_view source,std::string_view mirror,uint32_t format) {
    return V4L2CameraStreamMirrorAllowed(c,type,fixed,source,mirror,format);
  };
  constexpr auto type=V4L2_BUF_TYPE_VIDEO_CAPTURE_MPLANE;
  assert(allowed(cap,type,true,"/dev/video30","/dev/video30",V4L2_PIX_FMT_NV12));
  assert(!allowed(cap,type,false,"/dev/video30","/dev/video30",V4L2_PIX_FMT_NV12));
  assert(!allowed(cap,V4L2_BUF_TYPE_VIDEO_CAPTURE,true,"/dev/video30","/dev/video30",V4L2_PIX_FMT_NV12));
  assert(!allowed(cap,type,true,"/dev/video30","/dev/video23",V4L2_PIX_FMT_NV12));
  assert(!allowed(cap,type,true,"","",V4L2_PIX_FMT_NV12));
  assert(!allowed(cap,type,true,"/dev/video30","/dev/video30",V4L2_PIX_FMT_NV21));
  assert(!allowed(cap,type,true,"/dev/video/../x","/dev/video/../x",V4L2_PIX_FMT_NV12));
  auto other=cap;other.bus_info[sizeof("platform:rkisp-vir1")-2]='0';
  assert(!allowed(other,type,true,"/dev/video30","/dev/video30",V4L2_PIX_FMT_NV12));
  other=cap;other.driver[sizeof("rkisp_v8")-1]='x';
  assert(!allowed(other,type,true,"/dev/video30","/dev/video30",V4L2_PIX_FMT_NV12));
  for (int width : {2,4,6,16,90}) for (int height : {2,4,8}) {
    size_t y=static_cast<size_t>(width)*height;
    std::vector<uint8_t> input(y+y/2);
    for (size_t i=0;i<input.size();++i) input[i]=(i*13+7)%251;
    const auto original=input;
    std::vector<uint8_t> output,roundtrip;
    assert(V4L2MirrorNV12Stream(input.data(),input.size(),width,height,output));
    for (int row=0;row<height;++row) for (int x=0;x<width;++x)
      assert(output[row*width+x]==input[row*width+width-1-x]);
    for (int row=0;row<height/2;++row) for (int x=0;x<width;x+=2) {
      assert(output[y+row*width+x]==input[y+row*width+width-2-x]);
      assert(output[y+row*width+x+1]==input[y+row*width+width-1-x]);
    }
    auto* buffer=output.data();size_t capacity=output.capacity();
    assert(V4L2MirrorNV12Stream(input.data(),input.size(),width,height,output));
    assert(output.data()==buffer && output.capacity()==capacity);
    assert(input==original); // Still-image source is never written.
    assert(V4L2MirrorNV12Stream(output.data(),output.size(),width,height,roundtrip));
    assert(roundtrip==original);
    assert(!V4L2MirrorNV12Stream(output.data(),output.size(),width,height,output));
    assert(!V4L2MirrorNV12Stream(input.data(),input.size()-1,width,height,output));
  }
  std::vector<uint8_t> unchanged{1,2,3};
  for (auto dimensions : {std::pair{0,4},std::pair{-2,4},std::pair{3,4},
        std::pair{4,3},std::pair{8192,8192},std::pair{INT_MAX,4}}) {
    uint8_t input[24]{};
    assert(!V4L2MirrorNV12Stream(input,sizeof(input),dimensions.first,dimensions.second,unchanged));
    assert((unchanged==std::vector<uint8_t>{1,2,3}));
  }
  assert(!V4L2MirrorNV12Stream(nullptr,24,4,4,unchanged));
#ifndef PEN_REAL_LIBYUV
  uint8_t valid[24]{};libyuv::fail_conversion=true;
  assert(!V4L2MirrorNV12Stream(valid,sizeof(valid),4,4,unchanged));
#endif
}
