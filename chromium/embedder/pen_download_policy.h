// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#ifndef PEN_BROWSER_DOWNLOAD_POLICY_H_
#define PEN_BROWSER_DOWNLOAD_POLICY_H_
#include <cstdint>
#include <string_view>
namespace pen::downloads {
inline bool StrongEtag(std::string_view tag) {
  if(tag.size()<2 || tag.front()!='"' || tag.back()!='"')return false;
  tag.remove_prefix(1);tag.remove_suffix(1);
  for(char value:tag) {
    const auto c=static_cast<unsigned char>(value);
    if(c<0x21 || c=='"' || c==0x7f)return false;
  }
  return true;
}
inline bool ResumeEntity(std::string_view expected,std::string_view actual,int status,
                         int64_t retained,int64_t first,int64_t last,int64_t total,int64_t known_total) {
  return StrongEtag(expected) && expected==actual && status==206 && retained>0 && first==retained &&
      total>retained && last==total-1 && (known_total<=0 || total==known_total);
}
} // namespace pen::downloads
#endif
