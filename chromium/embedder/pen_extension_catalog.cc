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
#include "pen_extension_catalog.h"
#include <set>
#include <string_view>
#include "base/json/json_reader.h"
#include "base/strings/string_util.h"
#include "base/values.h"
#include "base/version.h"
#include "url/origin.h"

namespace pen::catalog {
namespace {
bool Text(const std::string* text,size_t limit,bool multiline=false) {
  if(!text || text->empty() || text->size()>limit || !base::IsStringUTF8(*text))return false;
  for(char value:*text) {
    const auto c=static_cast<unsigned char>(value);
    if((c<32 && !(multiline && (c=='\n' || c=='\t' || c=='\r'))) || c==127)return false;
  }
  return true;
}
bool Id(const std::string& id) {return id.size()==32 && id.find_first_not_of("abcdefghijklmnop")==std::string::npos;}
bool Relative(std::string_view path) {
  if(path.empty() || path.size()>2048 || path.front()=='/' || path.back()=='/' ||
      path.find_first_not_of("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-._/")!=std::string_view::npos)return false;
  while(!path.empty()) {
    const auto slash=path.find('/');const auto piece=path.substr(0,slash);
    if(piece.empty() || piece=="." || piece=="..")return false;
    if(slash==std::string_view::npos)return true;
    path.remove_prefix(slash+1);
  }
  return false;
}
const std::string* Field(const base::DictValue& value,const char* key,size_t limit) {
  const auto* field=value.FindString(key);return Text(field,limit)?field:nullptr;
}
bool Shape(const base::DictValue& value,std::initializer_list<std::string_view> fields) {
  if(value.size()!=fields.size())return false;
  for(const auto name:fields)if(!value.contains(name))return false;
  return true;
}
}
GURL SourceRoot(const std::string& value) {
  const GURL url(value);
  if(value.size()>2048 || !url.is_valid() || !url.SchemeIsHTTPOrHTTPS() || url.has_username() ||
      url.has_password() || url.has_query() || url.has_ref() || url.host().empty())return {};
  std::string path(url.path());
  if(!path.ends_with('/'))path+='/';
  if(path!="/" && !Relative(std::string_view(path).substr(1,path.size()-2)))return {};
  // Reject path normalization surprises rather than giving two source roots
  // the same apparent identity after resolving dot segments.
  const auto authority=value.find("://");
  if(authority==std::string::npos)return {};
  const auto begin=value.find('/',authority+3);
  if(begin!=std::string::npos) {
    const auto raw=value.substr(begin);
    if(raw!=url.path())return {};
  }
  return url.Resolve(path);
}
GURL Resource(const GURL& root,const std::string& relative) {
  if(SourceRoot(root.spec())!=root || !Relative(relative))return {};
  const auto url=root.Resolve(relative);
  return url.is_valid() && url::Origin::Create(url)==url::Origin::Create(root) &&
      url.path().starts_with(root.path())?url:GURL();
}
bool Version(const std::string& value) {
  const base::Version version(value);
  if(!version.IsValid() || version.components().size()>4)return false;
  bool positive=false;
  for(auto component:version.components()) {if(component>65535)return false;positive|=component!=0;}
  return positive && version.GetString()==value;
}
std::optional<Index> ParseIndex(const GURL& root,const std::string& json) {
  if(json.size()>kJsonLimit || SourceRoot(root.spec())!=root)return {};
  auto value=base::JSONReader::ReadDict(json,base::JSON_PARSE_RFC);
  if(!value || !Shape(*value,{"schema_version","name","extensions"}) || value->FindInt("schema_version")!=1)return {};
  const auto* name=Field(*value,"name",128);const auto* entries=value->FindList("extensions");
  if(!name || !entries || entries->size()>1000)return {};
  Index result{*name,{}};std::set<std::string> ids;
  for(const auto& item:*entries) {
    const auto* row=item.GetIfDict();
    if(!row || !Shape(*row,{"id","name","summary","version","icon","detail"}))return {};
    const auto* id=Field(*row,"id",32);const auto* title=Field(*row,"name",256);
    const auto* summary=Field(*row,"summary",512);const auto* version=Field(*row,"version",64);
    const auto* icon=Field(*row,"icon",2048);const auto* detail=Field(*row,"detail",2048);
    if(!id || !Id(*id) || !ids.insert(*id).second || !title || !summary || !version || !Version(*version) || !icon || !detail)return {};
    const auto image=Resource(root,*icon),data=Resource(root,*detail);
    if(!image.is_valid() || !data.is_valid())return {};
    result.entries.push_back({*id,*title,*summary,*version,image,data});
  }
  return result;
}
std::optional<Detail> ParseDetail(const GURL& root,const Entry& entry,const std::string& json) {
  if(json.size()>kJsonLimit || SourceRoot(root.spec())!=root)return {};
  auto value=base::JSONReader::ReadDict(json,base::JSON_PARSE_RFC);
  if(!value || !Shape(*value,{"schema_version","id","version","description","screenshots","package"}) ||
      value->FindInt("schema_version")!=1)return {};
  const auto* id=value->FindString("id");const auto* version=value->FindString("version");
  const auto* description=value->FindString("description");const auto* images=value->FindList("screenshots");
  const auto* package=value->FindDict("package");
  if(!id || *id!=entry.id || !version || *version!=entry.version || !Text(description,32768,true) ||
      !images || images->empty() || images->size()>6 || !package || !Shape(*package,{"path","format","size","sha256"}))return {};
  const auto* path=Field(*package,"path",2048);const auto* format=Field(*package,"format",4);
  const auto* hash=Field(*package,"sha256",64);const auto size=package->FindInt("size");
  if(!path || !format || (*format!="crx3" && *format!="zip") || !hash || hash->size()!=64 ||
      hash->find_first_not_of("0123456789abcdef")!=std::string::npos || !size || *size<=0 ||
      static_cast<size_t>(*size)>kPackageLimit)return {};
  Detail result{*id,*version,*description,*format,*hash,{},Resource(root,*path),*size};
  if(!result.package.is_valid() || !path->ends_with(*format=="crx3"?".crx":".zip"))return {};
  for(const auto& item:*images) {
    const auto* image=item.GetIfDict();
    if(!image || !Shape(*image,{"path","description"}))return {};
    const auto* image_path=Field(*image,"path",2048);const auto* caption=Field(*image,"description",512);
    if(!image_path || !caption)return {};
    const auto url=Resource(root,*image_path);if(!url.is_valid())return {};
    result.screenshots.push_back({url,*caption});
  }
  return result;
}
} // namespace pen::catalog
