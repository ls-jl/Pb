// Copyright (c) 2026 ls-jl.
// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
//
// 以下双授权仅适用于 ls-jl 的 Pb 原创贡献。
// 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
//
// Only original Pb contributions by ls-jl are covered below.
// Choose GNU AGPL version 3 only, or separate written authorization
// from the applicable rightsholder(s), limited to the rights expressly granted.
//
// 第三方材料仍适用其原有许可。
// Third-party materials remain under their respective licenses.
// Pb: ls-jl's original contributions only. Earlier PenChat Apache-2.0
// grants and third-party terms are unchanged. See docs/licensing/penchat-scope.md.
// Adapted from PenChat dev 3a286ee; see licenses/PenChat-platform-NOTICE.
#pragma once
#include <cerrno>
#include <cctype>
#include <fcntl.h>
#include <string>
#include <sys/stat.h>
#include <unistd.h>

namespace pen { namespace hardware {
enum class Family { Unknown, Rockchip, Cvi, Conflict };
struct Identity {
  Family family=Family::Unknown;
  std::string soc;
  const char* name() const {
    return family==Family::Rockchip?"rockchip":family==Family::Cvi?"cvi":
        family==Family::Conflict?"conflict":"unknown";
  }
};
inline Identity merge(Identity a,const Identity& b) {
  if(a.family==Family::Unknown)return b;
  if(b.family==Family::Unknown)return a;
  if(a.family!=b.family || a.family==Family::Conflict)return {Family::Conflict,{}};
  return a.soc.empty()?b:a;
}
inline bool socToken(const std::string& s,const std::string& prefix) {
  if(s.size()!=prefix.size()+4 && s.size()!=prefix.size()+5)return false;
  for(size_t i=0;i<prefix.size();++i)if(s[i]!=prefix[i])return false;
  for(size_t i=prefix.size();i<prefix.size()+4;++i)if(s[i]<'0'||s[i]>'9')return false;
  return s.size()==prefix.size()+4 || (s.back()>='a'&&s.back()<='z');
}
inline Identity identify(std::string model,std::string compatible) {
  auto lower=[](std::string& s){for(auto& c:s)c=char(std::tolower(static_cast<unsigned char>(c)));};
  lower(model);lower(compatible);
  Identity result;
  for(size_t pos=0;pos<compatible.size();) {
    size_t end=compatible.find('\0',pos);
    auto entry=compatible.substr(pos,end==std::string::npos?end:end-pos);
    const auto first=entry.find_first_not_of(" \t\r\n"),last=entry.find_last_not_of(" \t\r\n");
    if(first!=std::string::npos) {
      entry=entry.substr(first,last-first+1);
      auto comma=entry.find(',');auto part=comma==std::string::npos?entry:entry.substr(comma+1);
      if(entry.compare(0,9,"rockchip,")==0 && !part.empty() &&
          part.find_first_not_of("abcdefghijklmnopqrstuvwxyz0123456789-_.+")==std::string::npos)
        result=merge(result,{Family::Rockchip,socToken(part,"rk")?part:std::string()});
      else if(socToken(part,"cv"))result=merge(result,{Family::Cvi,part});
    }
    if(end==std::string::npos)break;
    pos=end+1;
  }
  for(size_t pos=0;pos<model.size();) {
    if(!std::isalnum(static_cast<unsigned char>(model[pos]))){++pos;continue;}
    size_t end=pos+1;while(end<model.size()&&std::isalnum(static_cast<unsigned char>(model[end])))++end;
    auto token=model.substr(pos,end-pos);
    if(token=="rockchip"||socToken(token,"rk"))result=merge(result,{Family::Rockchip,token=="rockchip"?"":token});
    else if(socToken(token,"cv"))result=merge(result,{Family::Cvi,token});
    pos=end;
  }
  return result;
}
struct Property { const char* status="unchecked";int error=0;std::string value; };
inline Property read(const std::string& path) {
  int fd=open(path.c_str(),O_RDONLY|O_CLOEXEC|O_NONBLOCK|O_NOFOLLOW);
  if(fd<0)return {"open_failed",errno,{}};
  struct Close {int fd;~Close(){close(fd);}} closer{fd};
  struct stat st{};
  if(fstat(fd,&st))return {"stat_failed",errno,{}};
  if(!S_ISREG(st.st_mode))return {"not_regular",0,{}};
  std::string value;
  for(;;) {
    char chunk[512];ssize_t n=::read(fd,chunk,sizeof(chunk));
    if(n<0&&errno==EINTR)continue;
    if(n<0)return {"read_failed",errno,{}};
    if(!n)break;
    if(value.size()+size_t(n)>4096)return {"too_large",0,{}};
    value.append(chunk,size_t(n));
  }
  if(value.find_first_not_of(std::string("\0 \t\r\n",5))==std::string::npos)return {"empty",0,{}};
  return {"read",0,std::move(value)};
}
struct Location {Property model,compatible;};
struct DeviceTree {
  Location proc,sysfs;Identity identity;const char* source="none";
  const std::string& model()const{return std::string(source)=="sysfs"?sysfs.model.value:proc.model.value;}
};
inline DeviceTree probe(const std::string& proc="/proc/device-tree",const std::string& sysfs="/sys/firmware/devicetree/base") {
  DeviceTree result;
  result.proc={read(proc+"/model"),read(proc+"/compatible")};
  result.sysfs={read(sysfs+"/model"),read(sysfs+"/compatible")};
  const auto a=identify(result.proc.model.value,result.proc.compatible.value);
  const auto b=identify(result.sysfs.model.value,result.sysfs.compatible.value);
  result.identity=merge(a,b);
  result.source=result.identity.family==Family::Conflict?"conflict":
      b.family!=Family::Unknown && (a.family==Family::Unknown || (a.soc.empty()&&!b.soc.empty()))?"sysfs":
      a.family!=Family::Unknown?"proc":"none";
  return result;
}
} }
