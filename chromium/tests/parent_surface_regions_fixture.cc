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
#include <array>
#include <cassert>
#include <cstdint>
#include <vector>
union Arg {int32_t i;uint32_t u;const char* s;void* o;int32_t h;};
struct Wl {
 struct Region {bool alive=false;std::vector<std::array<int,4>> rects;};
 Region regions[2];int creates=0,fail=0,destroys=0;
 int compositor=1,surface=2,interface=3,subsurface=4,parent=5;
 void* region=&interface;
 std::vector<std::array<int,4>> input{{1,2,3,4}},opaque;
 std::vector<unsigned> surface_requests;
 std::vector<unsigned> subsurface_requests;
 std::array<int,2> position{};
 void* stacked_parent=nullptr;
 void* make(void* owner,uint32_t opcode,Arg*,void* type,uint32_t version) {
  assert(owner==&compositor && opcode==1 && type==region && version==1);
  if(++creates==fail)return nullptr;
  auto& value=regions[creates-1];value.alive=true;return &value;
 }
 void send(void* proxy,uint32_t opcode,Arg* args) {
  if(proxy==&subsurface) {
   subsurface_requests.push_back(opcode);
   if(opcode==1)position={args[0].i,args[1].i};
   else if(opcode==3)stacked_parent=args[0].o;
   else assert(opcode==5 && !args);
  } else if(proxy==&surface) {
   auto* value=static_cast<Region*>(args[0].o);assert(value && value->alive);
   assert(opcode==4 || opcode==5);surface_requests.push_back(opcode);
   (opcode==4?opaque:input)=value->rects;
  } else {
   auto* value=static_cast<Region*>(proxy);assert(value->alive && opcode==1);
   value->rects.push_back({args[0].i,args[1].i,args[2].i,args[3].i});
  }
 }
 void dispose(void*& proxy) {
  auto* value=static_cast<Region*>(proxy);assert(value && value->alive);
  value->alive=false;proxy=nullptr;++destroys;
 }
};
PRODUCTION_REGIONS
PRODUCTION_SUBSURFACE
int main() {
 {
  Wl a;configureSubsurface(a,&a.subsurface,&a.parent,0,113);
  assert((a.subsurface_requests==std::vector<unsigned>{1,3,5}));
  assert((a.position==std::array<int,2>{0,113}));
  assert(a.stacked_parent==&a.parent && a.surface_requests.empty());
 }
 for(auto size:{std::array<int,2>{800,254},{254,800},{480,800},{2048,1},{1,2048}}) {
  Wl a;assert(configureSurfaceRegions(a,&a.compositor,&a.surface,size[0],size[1]));
  assert(a.input.empty() && a.opaque.size()==1);
  assert((a.opaque[0]==std::array<int,4>{0,0,size[0],size[1]}));
  assert((a.surface_requests==std::vector<unsigned>{4,5}));
  assert(a.destroys==2 && !a.regions[0].alive && !a.regions[1].alive);
 }
 for(int fail:{1,2}) {
  Wl a;a.fail=fail;
  assert(!configureSurfaceRegions(a,&a.compositor,&a.surface,800,254));
  assert(a.surface_requests.empty() && a.destroys==fail-1);
  assert((a.input==std::vector<std::array<int,4>>{{1,2,3,4}}));
 }
 for(auto size:{std::array<int,2>{0,254},{800,0},{-1,1},{2049,1},{1,2049}}) {
  Wl a;assert(!configureSurfaceRegions(a,&a.compositor,&a.surface,size[0],size[1]));assert(a.creates==0);
 }
 Wl a;
 assert(!configureSurfaceRegions(a,nullptr,&a.surface,800,254));
 assert(!configureSurfaceRegions(a,&a.compositor,nullptr,800,254));assert(a.creates==0);
}
