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
#ifndef PEN_BROWSER_CATALOG_H_
#define PEN_BROWSER_CATALOG_H_
#include <deque>
#include <map>
#include <memory>
#include <set>
#include "pen_catalog_network.h"
#include "pen_extension_catalog.h"
#include "base/functional/callback.h"
#include "base/memory/ref_counted_memory.h"
#include "base/memory/weak_ptr.h"

namespace pen::catalog {
struct Source {std::string id;GURL root;};
std::vector<Source> Sources(const std::string& json);
std::string EncodeSources(const std::vector<Source>&);
Source MakeSource(const GURL&);
struct Artwork {
  scoped_refptr<base::RefCountedString> bytes;
  std::string mime;
  std::string key;
};
class Catalog {
 public:
  explicit Catalog(base::RepeatingClosure changed,
      std::shared_ptr<net::ProxyConfigService> proxy = nullptr);
  ~Catalog();
  void Select(Source,bool reload=false);
  void Open(std::string id);
  void Images(const std::vector<GURL>& urls,bool retry=false);
  void Stop();
  const Source& source() const {return source_;}
  const std::optional<Index>& index() const {return index_;}
  const std::optional<Detail>& detail() const {return detail_;}
  const std::string& selected() const {return selected_;}
  const std::string& error() const {return error_;}
  bool busy() const {return loading_;}
  Artwork Image(const GURL&) const;
  // The image failed to load (until a retry clears it).
  bool ImageFailed(const GURL& url) const {return image_failed_.contains(url.spec());}
 private:
  void PumpImage();
  void ImageDone(GURL,std::string,std::string,bool);
  void Changed();
  Source source_;
  std::string selected_,error_;
  std::optional<Index> index_;
  std::optional<Detail> detail_;
  Network network_;
  std::map<std::string,Artwork> images_;
  std::deque<std::string> image_lru_;
  std::set<std::string> image_failed_;
  std::deque<GURL> image_queue_;
  base::RepeatingClosure changed_;
  size_t image_bytes_=0;
  bool loading_=false,image_busy_=false,stopped_=false;
  bool notification_pending_=false;
  bool index_loading_=false;
  uint64_t detail_generation_=0;
  base::WeakPtrFactory<Catalog> weak_{this};
};
} // namespace pen::catalog
#endif
