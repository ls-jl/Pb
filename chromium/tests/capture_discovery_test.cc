// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#include "../runtime/pen-capture-discovery.h"
#include <cassert>
#include <cstdio>
#include <limits>

namespace {
std::string compatible() { const char bytes[] = "vendor,board\0rockchip,rk3562\0"; return {bytes, sizeof(bytes)-1}; }
std::string pcm(unsigned card=0, unsigned device=1) {
  char text[512]; std::snprintf(text,sizeof(text),
      "%02u-%02u: ff830000.pdm-rk817-hifi rk817-hifi-1 : ff830000.pdm-rk817-hifi rk817-hifi-1 : capture 1\n",card,device);
  return text;
}
struct Camera {
  v4l2_capability cap{};
  v4l2_format format{};
  unsigned calls = 0, interruptions = 0;
  bool failed = false;
  Camera() {
    std::strcpy(reinterpret_cast<char*>(cap.driver),"rkisp_v8");
    std::strcpy(reinterpret_cast<char*>(cap.card),"rkisp_selfpath");
    std::strcpy(reinterpret_cast<char*>(cap.bus_info),"platform:rkisp-vir1");
    cap.capabilities=V4L2_CAP_DEVICE_CAPS;
    cap.device_caps=V4L2_CAP_VIDEO_CAPTURE_MPLANE|V4L2_CAP_STREAMING;
    format.type=V4L2_BUF_TYPE_VIDEO_CAPTURE_MPLANE;
    auto& image=format.fmt.pix_mp;
    image.width=960; image.height=720; image.pixelformat=V4L2_PIX_FMT_NV12;
    image.field=V4L2_FIELD_NONE; image.num_planes=1;
    image.plane_fmt[0].bytesperline=960; image.plane_fmt[0].sizeimage=1036800;
  }
  int Query(int fd,unsigned long request,void* data) {
    assert(fd==7); ++calls;
    assert(request==VIDIOC_QUERYCAP || request==VIDIOC_G_FMT);
    if(interruptions) {--interruptions;errno=EINTR;return -1;}
    if(failed) {errno=EIO;return -1;}
    if(request==VIDIOC_QUERYCAP) *static_cast<v4l2_capability*>(data)=cap;
    else {
      assert(static_cast<v4l2_format*>(data)->type==V4L2_BUF_TYPE_VIDEO_CAPTURE_MPLANE);
      *static_cast<v4l2_format*>(data)=format;
    }
    return 0;
  }
  bool Probe() {return pen::CaptureCurrentISP(7,[this](int fd,unsigned long request,void* data){return Query(fd,request,data);});}
};
}
int main() {
  Camera camera; assert(camera.Probe() && camera.calls==2);
  camera.interruptions=3; assert(camera.Probe());
  camera.interruptions=4;unsigned before=camera.calls;assert(!camera.Probe() && camera.calls==before+4);
  for(unsigned fault=0;fault<15;++fault) {
    Camera c;
    switch(fault) {
      case 0:c.cap.driver[0]='x';break;
      case 1:c.cap.card[0]='x';break;
      case 2:c.cap.bus_info[0]='x';break;
      case 3:c.cap.device_caps=V4L2_CAP_STREAMING;break;
      case 4:c.cap.device_caps=V4L2_CAP_VIDEO_CAPTURE_MPLANE;break;
      case 5:c.format.fmt.pix_mp.width=4097;break;
      case 6:c.format.fmt.pix_mp.height=1;break;
      case 7:c.format.fmt.pix_mp.num_planes=2;break;
      case 8:c.format.fmt.pix_mp.plane_fmt[0].bytesperline=0;break;
      case 9:c.format.fmt.pix_mp.plane_fmt[0].sizeimage=1024;break;
      case 10:c.format.fmt.pix_mp.plane_fmt[0].sizeimage=std::numeric_limits<uint32_t>::max();break;
      case 11:c.format.fmt.pix_mp.pixelformat=V4L2_PIX_FMT_YUYV;break;
      case 12:c.format.fmt.pix_mp.field=V4L2_FIELD_INTERLACED;break;
      case 13:c.format.type=V4L2_BUF_TYPE_VIDEO_CAPTURE;break;
      case 14:c.failed=true;break;
    }
    assert(!c.Probe());
  }
  Camera y07;y07.format.fmt.pix_mp.width=3264;y07.format.fmt.pix_mp.height=2448;
  y07.format.fmt.pix_mp.plane_fmt[0].bytesperline=3264;
  y07.format.fmt.pix_mp.plane_fmt[0].sizeimage=3264*2448*3/2;assert(y07.Probe());
  auto probe=[&](const std::string& path){return path=="/dev/video42" && camera.Probe();};
  auto sources=pen::DiscoverCaptureSources(compatible(),pcm(),{"video0","video42","video043","statistics"},probe);
  assert(sources.supported && sources.audio=="plughw:0,1" && sources.camera=="/dev/video42");
  sources=pen::DiscoverCaptureSources(compatible(),pcm(1,0),{"video42"},probe);
  assert(sources.audio=="plughw:1,0");
  sources=pen::DiscoverCaptureSources(compatible(),pcm()+pcm(1,0),{"video42"},probe);
  assert(sources.ambiguous_audio && sources.audio.empty() && !sources.camera.empty());
  sources=pen::DiscoverCaptureSources(compatible(),pcm()+pcm(),{"video42"},probe);
  assert(sources.audio.empty());
  sources=pen::DiscoverCaptureSources(compatible(),pcm(),{"video41","video42"},[](const std::string&){return true;});
  assert(sources.ambiguous_camera && sources.camera.empty() && !sources.audio.empty());
  sources=pen::DiscoverCaptureSources(compatible(),pcm(),std::vector<std::string>(65,"video42"),
      [](const std::string&)->bool{assert(false);return false;});
  assert(sources.camera.empty() && !sources.audio.empty());
  for(const std::string& value:{std::string(),std::string("rockchip,rk3562"),std::string("rockchip,rk35620\0",18)}) {
    sources=pen::DiscoverCaptureSources(value,pcm(),{"video42"},[](const std::string&)->bool{assert(false);return false;});
    assert(!sources.supported && sources.audio.empty() && sources.camera.empty());
  }
  for(const auto& source:{"","system","unknown"}) for(bool diagnostic:{false,true})
    for(bool controlled:{false,true}) for(bool probeOnly:{false,true}) {
      assert(pen::CaptureLaunchAllowed(source,diagnostic,probeOnly,true,true,controlled)==
          (std::string(source).empty()?diagnostic:std::string(source)=="system"&&controlled&&!probeOnly));
    }
  assert(!pen::CaptureLaunchAllowed("system",true,false,false,false,true));
  assert(pen::CaptureLaunchAllowed("",false,false,false,false,false));
  puts("Capture discovery: actual metadata queries, unique hardware sources, pool bounds and native launch policy passed");
}
