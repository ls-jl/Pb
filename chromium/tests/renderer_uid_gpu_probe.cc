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
// Run only the bound GPU probe with the trial Browser's actual credentials.
// No module operations, display submission or changes to device permissions.
#include "../platform/isolation/role-launch.h"
#include <cstdlib>
#include <cstring>
#include <cstdio>
#include <string>
#include <dlfcn.h>
#include <sys/sysmacros.h>

int main() {
  using namespace pen::isolation;
  alarm(12);
  char path[4096];
  if (!realpath("/proc/self/exe",path)) return 2;
  const std::string exe(path);
  if (!exe.starts_with("/userdisk/secondary/pb-isolate-") ||
      !exe.ends_with("/gpu-check")) return 2;
  const std::string root=exe.substr(0,exe.rfind('/'))+"/runtime";
  const Assignment identities{58720,1};
#ifdef PB_TRIAL_GPU_DRM_FD
  const unsigned uid=identities.uid({Role::Worker,3});
  // Use only the trial's already-selected Rockchip device, never a
  // caller-supplied descriptor, path or GPU command.
  int card=open("/dev/dri/card0",O_RDWR|O_CLOEXEC|O_NOFOLLOW);
  struct stat st{};
  if(card<0 || fstat(card,&st) || !S_ISCHR(st.st_mode) || st.st_rdev!=makedev(226,0))return 6;
#else
  const unsigned uid=identities.uid({Role::Browser,0});
#endif
  if (!pen::security::DropIdentity(uid).ok || !pen::security::InspectIdentity(uid).ok ||
      chdir("/") || clearenv()) return 3;
  const std::string lib=root+"/gpu/mali/lib";
  dprintf(2,"trial GPU admission uid=%u gid=%u\n",getuid(),getgid());
#ifndef PB_TRIAL_GPU_DRM_FD
  if (setenv("LD_LIBRARY_PATH",(lib+":"+root+"/lib").c_str(),1) ||
      setenv("LD_PRELOAD",(lib+"/libpen-mali-gbm-compat.so").c_str(),1)) return 4;
  const std::string probe=root+"/libexec/pen-gpu-probe";
  execl(probe.c_str(),probe.c_str(),"/dev/dri/card0",nullptr);
  return 5;
#else
  void* drm=dlopen((root+"/lib/libdrm.so.2").c_str(),RTLD_NOW|RTLD_LOCAL);
  if(!drm) {dprintf(2,"trial libdrm load: %s\n",dlerror());return 7;}
  void* driver=dlopen((lib+"/libmali.so.1").c_str(),RTLD_NOW|RTLD_LOCAL);
  if(!driver) {dprintf(2,"trial driver load: %s\n",dlerror());return 7;}
  struct gbm_device;
  auto create=reinterpret_cast<gbm_device*(*)(int)>(dlsym(driver,"gbm_create_device"));
  auto destroy=reinterpret_cast<void(*)(gbm_device*)>(dlsym(driver,"gbm_device_destroy"));
  if(!create || !destroy)return 8;
  errno=0;
  auto* device=create(card);
  const int error=errno;
  dprintf(2,"trial vendor GBM with delegated DRM fd: created=%d errno=%d\n",device!=nullptr,error);
  if(device)destroy(device);
  close(card);
  dlclose(driver);
  dlclose(drm);
  return device?0:9;
#endif
}
