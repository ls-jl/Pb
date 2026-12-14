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
#include "../platform/media/pen-capture-discovery.h"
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
int main(int argc, char** argv) {
  if (argc == 2 && std::string_view(argv[1]) == "--read-only-device-probe") {
    const auto sources=pen::SystemCaptureSources();
    std::printf("supported=%d microphone=%s camera=%s ambiguous_audio=%d ambiguous_camera=%d\n",
        sources.supported,sources.audio.c_str(),sources.camera.c_str(),
        sources.ambiguous_audio,sources.ambiguous_camera);
    return 0;
  }
  assert(argc == 1);
  assert(pen::CapturePDMController(pcm(1,0),1,0)=="ff830000");
  assert(pen::CapturePDMController("01-00: dummy-codec : capture 1\n",1,0).empty());
  assert(pen::CapturePDMController("01-00: 12ab.pdm-dai : playback 1 : capture 1\n",1,0).empty());
  assert(pen::CapturePDMController("01-00: 12ab.pdm-dai : capture 1\n",1,0)=="12ab");
  assert(pen::CapturePDMController(pcm(1,0)+pcm(1,0),1,0).empty());
  std::vector<media_v2_entity> entities(4);
  for (size_t n=0;n<entities.size();++n) entities[n].id=n+1;
  entities[0].function=entities[3].function=MEDIA_ENT_F_CAM_SENSOR;
  entities[1].function=MEDIA_ENT_F_BASE+0x4009;
  std::vector<media_v2_interface> interfaces(1);
  interfaces[0].id=20;interfaces[0].intf_type=MEDIA_INTF_T_V4L_VIDEO;
  interfaces[0].devnode.major=81;interfaces[0].devnode.minor=42;
  std::vector<media_v2_pad> pads(5);
  unsigned owners[]={1,2,2,3,4};
  for (size_t n=0;n<pads.size();++n) {pads[n].id=n+10;pads[n].entity_id=owners[n];}
  std::vector<media_v2_link> links(3);
  auto link=[](unsigned source,unsigned sink,unsigned type){
    media_v2_link value{};value.source_id=source;value.sink_id=sink;
    value.flags=type|MEDIA_LNK_FL_ENABLED;return value;
  };
  links[0]=link(20,3,MEDIA_LNK_FL_INTERFACE_LINK);
  links[1]=link(12,13,MEDIA_LNK_FL_DATA_LINK);
  links[2]=link(10,11,MEDIA_LNK_FL_DATA_LINK);
  assert(pen::MediaCaptureEndpoints(entities,interfaces,pads,links)==std::set<dev_t>{makedev(81,42)});
  links.push_back(link(14,11,MEDIA_LNK_FL_DATA_LINK));
  assert(pen::MediaCaptureEndpoints(entities,interfaces,pads,links).empty());
  links.pop_back();links[2].flags=0;
  assert(pen::MediaCaptureEndpoints(entities,interfaces,pads,links).empty());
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
