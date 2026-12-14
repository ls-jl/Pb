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
// Linked into the host supervisor fixture only. Production has no such override.
#include <cstdarg>
#include <cstdlib>
#include <cstring>
#include <dirent.h>
#include <fcntl.h>
#include <linux/videodev2.h>
#include <string>
#include <unistd.h>
namespace { int camera_fd = -1; }
extern "C" {
int __real_open(const char*, int, ...);
int __real_close(int);
int __real_ioctl(int, unsigned long, ...);
DIR* __real_opendir(const char*);
int __wrap_open(const char* path, int flags, ...) {
  mode_t mode=0;
  if(flags&O_CREAT) {va_list args;va_start(args,flags);mode=va_arg(args,int);va_end(args);}
  const char* root=getenv("CAPTURE_DISCOVERY_FIXTURE");
  if(root) {
    if(!std::strcmp(path,"/proc/device-tree/compatible"))
      return __real_open((std::string(root)+"/compatible").c_str(),flags,mode);
    if(!std::strcmp(path,"/proc/asound/pcm"))
      return __real_open((std::string(root)+"/pcm").c_str(),flags,mode);
    if(!std::strcmp(path,"/dev/video42")) {
      camera_fd=__real_open("/dev/null",flags,mode);return camera_fd;
    }
  }
  return __real_open(path,flags,mode);
}
int __wrap_close(int fd) {if(fd==camera_fd)camera_fd=-1;return __real_close(fd);}
DIR* __wrap_opendir(const char* path) {
  const char* root=getenv("CAPTURE_DISCOVERY_FIXTURE");
  if(root && !std::strcmp(path,"/sys/class/video4linux"))
    return __real_opendir((std::string(root)+"/video").c_str());
  return __real_opendir(path);
}
int __wrap_ioctl(int fd,unsigned long request,...) {
  va_list args;va_start(args,request);void* data=va_arg(args,void*);va_end(args);
  if(fd!=camera_fd || fd<0)return __real_ioctl(fd,request,data);
  if(request==VIDIOC_QUERYCAP) {
    auto* cap=static_cast<v4l2_capability*>(data);*cap={};
    std::strcpy(reinterpret_cast<char*>(cap->driver),"rkisp_v8");
    std::strcpy(reinterpret_cast<char*>(cap->card),"rkisp_selfpath");
    std::strcpy(reinterpret_cast<char*>(cap->bus_info),"platform:rkisp-vir1");
    cap->capabilities=V4L2_CAP_DEVICE_CAPS;
    cap->device_caps=V4L2_CAP_VIDEO_CAPTURE_MPLANE|V4L2_CAP_STREAMING;
    return 0;
  }
  if(request==VIDIOC_G_FMT) {
    auto* format=static_cast<v4l2_format*>(data);*format={};
    format->type=V4L2_BUF_TYPE_VIDEO_CAPTURE_MPLANE;auto& image=format->fmt.pix_mp;
    image.width=960;image.height=720;image.pixelformat=V4L2_PIX_FMT_NV12;
    image.field=V4L2_FIELD_NONE;image.num_planes=1;
    image.plane_fmt[0].bytesperline=960;image.plane_fmt[0].sizeimage=1036800;
    return 0;
  }
  // The actual production discovery must never allocate, stream or set controls.
  std::abort();
}
}
