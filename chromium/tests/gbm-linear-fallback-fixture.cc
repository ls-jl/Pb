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
// Actual Chromium allocation methods; only public GBM/FD/type boundaries mocked.
#include <algorithm>
#include <cassert>
#include <cerrno>
#include <cstdint>
#include <cstdio>
#include <fcntl.h>
#include <memory>
#include <set>
#include <string>
#include <tuple>
#include <unordered_map>
#include <utility>
#include <vector>
#include <unistd.h>
#include <gbm.h>
#include <drm_fourcc.h>

#define IS_LINUX 1
#define BUILDFLAG(x) x
#define UNSAFE_TODO(x) x
struct NullLog { template<class T> NullLog& operator<<(const T&) {return *this;} };
#define PLOG_IF(level, condition) if (!(condition)) {} else NullLog()

static std::string scenario;
static constexpr uint32_t kFormat=0x34324241,kFlags=5;
struct gbm_device {};
struct gbm_bo {unsigned refs;uint32_t width,height;uint64_t modifier;int planes;};
static gbm_device device;
static std::set<gbm_bo*> live;
static std::unordered_map<int,gbm_bo*> exports;
static unsigned calls,imports,opened,closed;
static std::vector<std::vector<uint64_t>> requests;
namespace base {
template<class T,class U>T checked_cast(U value) {assert(value>=0);return static_cast<T>(value);}
class ScopedFD {
 public:
  explicit ScopedFD(int fd=-1):fd_(fd){}
  ScopedFD(ScopedFD&& other) noexcept:fd_(std::exchange(other.fd_,-1)){}
  ScopedFD(const ScopedFD&)=delete;
  ~ScopedFD(){if(fd_>=0){assert(exports.erase(fd_)==1);assert(!close(fd_));++closed;}}
  int get() const{return fd_;}bool is_valid() const{return fd_>=0;}
 private:int fd_;
};
}
namespace gfx {
struct Size {
 int w,h;Size(int width,int height):w(width),h(height){}
 int width() const{return w;}int height() const{return h;}
 bool operator==(const Size&) const=default;
};
}
static gbm_bo* make_bo(uint32_t w,uint32_t h,uint64_t modifier,int planes) {
 auto* b=new gbm_bo{1,w,h,modifier,planes};assert(live.insert(b).second);return b;
}
struct gbm_bo* gbm_bo_create_with_modifiers(gbm_device* d,uint32_t w,uint32_t h,uint32_t format,
 const uint64_t* mods,const unsigned count) {
 assert(d==&device && format==kFormat && count);
 ++calls;requests.emplace_back(mods,mods+count);
 if(scenario=="mixed_success")return make_bo(w,h,mods[0],1);
 if(count>1 || scenario=="singleton_reject")return nullptr;
 assert(mods[0]==DRM_FORMAT_MOD_LINEAR);
 if(scenario=="fullsize_fail" && (w!=1 || h!=1))return nullptr;
 int planes=scenario=="bad_planes"?5:scenario=="zero_planes"?0:
     scenario=="max_planes"?4:scenario=="second_fd_fail"?2:1;
 return make_bo(w,h,scenario=="reported_other"?7:0,planes);
}
int gbm_bo_get_plane_count(gbm_bo* b){assert(live.contains(b));return b->planes;}
uint64_t gbm_bo_get_modifier(gbm_bo* b){assert(live.contains(b));return b->modifier;}
uint32_t gbm_bo_get_stride_for_plane(gbm_bo* b,int plane){assert(live.contains(b) && plane>=0 && plane<b->planes);return b->width*4+64;}
uint32_t gbm_bo_get_offset(gbm_bo* b,int plane){assert(live.contains(b) && plane>=0 && plane<b->planes);return 0;}
void gbm_bo_destroy(gbm_bo* b){assert(live.contains(b) && b->refs);if(!--b->refs){live.erase(b);delete b;}}
static base::ScopedFD GetPlaneFdForBo(gbm_bo* b,size_t plane) {
 assert(live.contains(b) && plane<static_cast<size_t>(b->planes));
 if(scenario=="fd_fail" || (scenario=="second_fd_fail" && plane==1))return base::ScopedFD();
 int fd=open("/dev/null",O_RDWR|O_CLOEXEC);assert(fd>=0 && !exports.contains(fd));
 exports[fd]=b;++opened;return base::ScopedFD(fd);
}
gbm_bo* gbm_bo_import(gbm_device* d,uint32_t type,void* data,uint32_t flags) {
 assert(d==&device && type==GBM_BO_IMPORT_FD_MODIFIER && flags==kFlags);++imports;
 auto* p=static_cast<gbm_import_fd_modifier_data*>(data);
 if(!p->num_fds || p->num_fds>GBM_MAX_PLANES)return nullptr;
 for(unsigned i=0;i<p->num_fds;++i)if(p->fds[i]<0)return nullptr;else assert(exports.contains(p->fds[i]) && fcntl(p->fds[i],F_GETFD)>=0);
 if(scenario=="import_fail")return nullptr;
 if(scenario=="alias_import") {auto* b=exports.at(p->fds[0]);++b->refs;return b;}
 return make_bo(p->width,p->height,p->modifier,static_cast<int>(p->num_fds));
}
namespace ui {
struct GbmBuffer {
 gbm_bo* bo;uint32_t flags;gfx::Size size;
 GbmBuffer(gbm_bo* value,uint32_t usage,const gfx::Size& dimensions):bo(value),flags(usage),size(dimensions){}
 ~GbmBuffer(){gbm_bo_destroy(bo);}
 uint64_t modifier() const{return gbm_bo_get_modifier(bo);}
};
struct GbmDevice {
 virtual ~GbmDevice()=default;
 virtual std::unique_ptr<GbmBuffer> CreateBufferWithModifiers(uint32_t,const gfx::Size&,uint32_t,const std::vector<uint64_t>&)=0;
};
}
static std::unique_ptr<ui::GbmBuffer> CreateBufferForBO(gbm_bo* bo,uint32_t format,const gfx::Size& size,uint32_t flags) {
 assert(format==kFormat && flags==kFlags && bo->width==static_cast<uint32_t>(size.width()) && bo->height==static_cast<uint32_t>(size.height()));
 return std::make_unique<ui::GbmBuffer>(bo,flags,size);
}
class Device final:public ui::GbmDevice {
 public:
  std::unique_ptr<ui::GbmBuffer> CreateBuffer(uint32_t format,const gfx::Size& size,uint32_t flags) {
    assert(format==kFormat && flags==kFlags);return CreateBufferForBO(make_bo(size.width(),size.height(),DRM_FORMAT_MOD_INVALID,1),format,size,flags);
  }
  void block_linear(){AddModifierToBlocklist(kFormat,kFlags,DRM_FORMAT_MOD_LINEAR);}
/* ACTUAL_ALLOCATION_METHOD */
 private:
/* ACTUAL_BLOCKLIST_METHODS */
 struct {gbm_device* get(){return &device;}} device_;
 std::vector<std::tuple<uint32_t,uint32_t,uint64_t>> modifier_blocklist_;
};

int main(int argc,char** argv) {
 assert(argc==2);scenario=argv[1];Device test;
 std::vector<uint64_t> modifiers={7,DRM_FORMAT_MOD_LINEAR,DRM_FORMAT_MOD_INVALID};
 if(scenario=="no_linear")modifiers={7,DRM_FORMAT_MOD_INVALID};
 if(scenario=="singleton_reject" || scenario=="bad_planes" || scenario=="zero_planes" ||
    scenario=="max_planes" || scenario=="fd_fail" || scenario=="second_fd_fail" || scenario=="reported_other")modifiers={DRM_FORMAT_MOD_LINEAR};
 if(scenario=="empty")modifiers.clear();
 if(scenario=="blocked_linear")test.block_linear();
 gfx::Size size=scenario=="reuse_verify"?gfx::Size(1,1):gfx::Size(568,1210);
 auto result=test.CreateBufferWithModifiers(kFormat,size,kFlags,modifiers);
 bool expected=scenario=="linear" || scenario=="reuse_verify" || scenario=="mixed_success" || scenario=="empty" ||
   scenario=="max_planes" || scenario=="reported_other" || scenario=="alias_import";
 bool match=static_cast<bool>(result)==expected;
 if(result) {
   assert(result->flags==kFlags && result->size==size);
   uint64_t modifier=scenario=="mixed_success" || scenario=="reported_other"?7:
      scenario=="empty"?DRM_FORMAT_MOD_INVALID:DRM_FORMAT_MOD_LINEAR;
   assert(result->modifier()==modifier);
 }
 if(scenario=="no_linear" || scenario=="blocked_linear" || scenario=="singleton_reject")assert(calls==1 && imports==0);
 if(scenario=="linear" || scenario=="alias_import") {
   if(result)assert(calls==3 && imports==1 && requests[1]==std::vector<uint64_t>{0} && requests[2]==std::vector<uint64_t>{0});
 }
 if(scenario=="reuse_verify" && result)assert(calls==2 && imports==1);
 if(scenario=="fd_fail" || scenario=="second_fd_fail")match=match && imports==0;
 result.reset();assert(live.empty() && exports.empty() && opened==closed);
 if(!match){fprintf(stderr,"LINEAR_RETRY_OR_GUARD_NOT_REACHED scenario=%s calls=%u imports=%u\n",scenario.c_str(),calls,imports);return 1;}
 printf("Actual GBM method passed scenario=%s calls=%u imports=%u closed=%u\n",scenario.c_str(),calls,imports,closed);
}
