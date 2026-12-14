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
#include "../shared/pen-device-tree.h"
#include <cassert>
#include <cstdio>
#include <fstream>
#include <iostream>
#include <vector>
using namespace pen::hardware;
int main() {
  constexpr char multiple[]="vendor,p51\0rockchip,rk3562\0";
  assert(identify("P51",std::string(multiple,sizeof(multiple)-1)).soc=="rk3562");
  assert(identify("Rockchip board","").family==Family::Rockchip);
  assert(identify("MELON","").family==Family::Unknown);
  assert(identify("notrockchip rk3562evil","").family==Family::Unknown);
  assert(identify("Cvitek CV1826","rockchip,rk3562").family==Family::Conflict);
  constexpr char conflict[]="rockchip,rk3562\0cvitek,cv1826\0";
  assert(identify("",std::string(conflict,sizeof(conflict)-1)).family==Family::Conflict);
  assert(identify("P5"," ROCKCHIP,unknown-board ").family==Family::Rockchip);
  char pattern[]="/tmp/pb-device-tree-XXXXXX";
  const auto root=std::string(mkdtemp(pattern));
  auto path=[&](const char* name){return root+"/"+name;};
  auto put=[&](const char* name,const std::string& body){std::ofstream stream(path(name),std::ios::binary);stream<<body;assert(stream.good());};
  assert(!mkdir(path("proc").c_str(),0700)&&!mkdir(path("sysfs").c_str(),0700));
  put("sysfs/model","Rockchip P51");put("sysfs/compatible","rockchip,rk3562");
  auto tree=probe(path("proc"),path("sysfs"));
  assert(tree.identity.soc=="rk3562"&&std::string(tree.source)=="sysfs");
  assert(std::string(tree.proc.model.status)=="open_failed");
  put("proc/model","Rockchip");put("proc/compatible","rockchip,generic-board");
  tree=probe(path("proc"),path("sysfs"));
  assert(tree.identity.soc=="rk3562"&&std::string(tree.source)=="sysfs");
  put("proc/model","Cvitek CV1826");
  tree=probe(path("proc"),path("sysfs"));assert(tree.identity.family==Family::Conflict);
  put("proc/model",std::string(4097,'x'));assert(std::string(read(path("proc/model")).status)=="too_large");
  put("proc/model",std::string("\0 \n\t",4));assert(std::string(read(path("proc/model")).status)=="empty");
  assert(!symlink(path("sysfs/model").c_str(),path("alias").c_str()));
  assert(std::string(read(path("alias")).status)=="open_failed");
  assert(std::string(read(path("proc")).status)=="not_regular");
  for(const auto* name:{"proc/model","proc/compatible","sysfs/model","sysfs/compatible","alias"})assert(!unlink(path(name).c_str()));
  assert(!rmdir(path("proc").c_str())&&!rmdir(path("sysfs").c_str())&&!rmdir(root.c_str()));
  std::cout<<"Device tree: alternate paths, bounded reads, NUL identities and conflicts passed\n";
}
