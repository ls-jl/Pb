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
#include "pen_catalog.h"
#include <algorithm>
#include "base/functional/bind.h"
#include "base/json/json_reader.h"
#include "base/json/json_writer.h"
#include "base/strings/string_number_conversions.h"
#include "base/values.h"
#include "base/task/sequenced_task_runner.h"
#include "base/task/thread_pool.h"
#include "crypto/hash.h"
#include "net/base/net_errors.h"
#include "services/data_decoder/public/cpp/decode_image.h"
#include "third_party/skia/include/core/SkBitmap.h"
#include "skia/ext/image_operations.h"
#include "ui/gfx/codec/png_codec.h"
#include "ui/gfx/geometry/size.h"

namespace pen::catalog {
Source MakeSource(const GURL& root) {return {base::HexEncodeLower(crypto::hash::Sha256(root.spec())),root};}
std::vector<Source> Sources(const std::string& json) {
  if(json.empty())return {MakeSource(GURL(kDefaultRoot))};
  auto parsed=base::JSONReader::Read(json,base::JSON_PARSE_RFC);
  if(json.size()>128*1024 || !parsed || !parsed->is_list() || parsed->GetList().size()>32)return {};
  std::vector<Source> result;std::set<std::string> seen;
  for(const auto& value:parsed->GetList()) {
    const auto* text=value.GetIfString();if(!text)return {};
    auto root=SourceRoot(*text);if(!root.is_valid() || !seen.insert(root.spec()).second)return {};
    result.push_back(MakeSource(root));
  }
  return result;
}
std::string EncodeSources(const std::vector<Source>& sources) {
  base::ListValue list;for(const auto& source:sources)list.Append(source.root.spec());
  return base::WriteJson(list).value_or(std::string());
}
Catalog::Catalog(base::RepeatingClosure changed,std::shared_ptr<net::ProxyConfigService> proxy)
    :network_(std::move(proxy)),changed_(std::move(changed)){}
Catalog::~Catalog(){Stop();}
void Catalog::Changed() {
  if(stopped_ || !changed_ || notification_pending_)return;
  notification_pending_=true;
  base::SequencedTaskRunner::GetCurrentDefault()->PostTask(FROM_HERE,base::BindOnce([](base::WeakPtr<Catalog> self){
    if(!self)return;self->notification_pending_=false;
    if(!self->stopped_ && self->changed_)self->changed_.Run();
  },weak_.GetWeakPtr()));
}
void Catalog::Stop(){stopped_=true;weak_.InvalidateWeakPtrs();network_.Cancel();image_queue_.clear();images_.clear();}
void Catalog::Select(Source source,bool reload) {
  if(stopped_ || (!reload && source_.id==source.id && (index_ || loading_)))return;
  const bool same=source_.id==source.id;
  weak_.InvalidateWeakPtrs();notification_pending_=false;network_.Cancel();++detail_generation_;
  source_=std::move(source);error_.clear();
  if(!same) {
    index_.reset();detail_.reset();selected_.clear();
    images_.clear();image_lru_.clear();image_bytes_=0;
  }
  image_failed_.clear();image_queue_.clear();image_busy_=false;
  loading_=true;index_loading_=true;Changed();
  network_.Fetch(source_.root,Resource(source_.root,"index.json"),kJsonLimit,
      base::BindOnce([](base::WeakPtr<Catalog> self,int code,std::optional<std::string> body) {
        if(!self)return;
        self->loading_=false;self->index_loading_=false;
        auto parsed=code==net::OK && body?ParseIndex(self->source_.root,*body):std::nullopt;
        const bool fresh=parsed.has_value();
        if(fresh)self->index_=std::move(parsed);
        else self->error_=code==net::OK?"store_invalid_catalog":"store_network_error";
        const auto target=self->selected_;self->Changed();
        if(self && fresh && !target.empty())self->Open(target);
      },weak_.GetWeakPtr()));
}
void Catalog::Open(std::string id) {
  if(stopped_)return;
  const auto generation=++detail_generation_;
  if(selected_!=id)detail_.reset();
  selected_=std::move(id);error_.clear();
  if(!index_ || index_loading_){Changed();return;}
  loading_=false;
  const auto found=std::find_if(index_->entries.begin(),index_->entries.end(),[&](const Entry& item){return item.id==selected_;});
  if(found==index_->entries.end()){detail_.reset();error_="store_not_found";Changed();return;}
  loading_=true;Changed();
  network_.Fetch(source_.root,found->detail,kJsonLimit,
      base::BindOnce([](base::WeakPtr<Catalog> self,uint64_t generation,Entry entry,int code,std::optional<std::string> body){
        if(!self || generation!=self->detail_generation_)return;
        self->loading_=false;
        auto parsed=code==net::OK && body?ParseDetail(self->source_.root,entry,*body):std::nullopt;
        if(parsed)self->detail_=std::move(parsed);
        else self->error_=code==net::OK?"store_invalid_catalog":"store_network_error";
        self->Changed();
      },weak_.GetWeakPtr(),generation,*found));
}
Artwork Catalog::Image(const GURL& url) const {
  auto found=images_.find(url.spec());return found==images_.end()?Artwork():found->second;
}
void Catalog::Images(const std::vector<GURL>& urls,bool retry) {
  if(stopped_)return;
  image_queue_.clear();
  for(const auto& url:urls) {
    if(image_queue_.size()>=24)break;
    if(retry)image_failed_.erase(url.spec());
    if(!images_.contains(url.spec()) && !image_failed_.contains(url.spec()) && WithinRoot(source_.root,url))image_queue_.push_back(url);
  }
  PumpImage();
}
void Catalog::PumpImage() {
  if(stopped_ || image_busy_ || image_queue_.empty())return;
  auto url=image_queue_.front();image_queue_.pop_front();image_busy_=true;
  network_.Fetch(source_.root,url,kImageLimit,
      base::BindOnce([](base::WeakPtr<Catalog> self,GURL url,int code,std::optional<std::string> body){
        if(!self)return;
        std::string mime;
        if(code==net::OK && body) {
          if(body->starts_with(std::string("\x89PNG\r\n\x1a\n",8)))mime="image/png";
          else if(body->starts_with(std::string("\xff\xd8\xff",3)))mime="image/jpeg";
          else if(body->size()>=12 && body->starts_with("RIFF") && body->substr(8,4)=="WEBP")mime="image/webp";
        }
        if(mime.empty()){self->ImageDone(url,{}, {},false);return;}
        const auto data=base::as_byte_span(*body);
        const int maximum=self->index_ && std::ranges::any_of(self->index_->entries,[&](const auto& item){return item.icon==url;})?128:700;
        data_decoder::DecodeImageIsolated(data,data_decoder::mojom::ImageCodec::kDefault,false,32000000,gfx::Size(),
            base::BindOnce([](base::WeakPtr<Catalog> owner,GURL image,int maximum,const SkBitmap& bitmap){
              if(!owner)return;
              if(bitmap.isNull() || bitmap.width()<=0 || bitmap.height()<=0 || static_cast<int64_t>(bitmap.width())*bitmap.height()>8000000) {
                owner->ImageDone(image,{}, {},false);return;
              }
              base::ThreadPool::PostTaskAndReplyWithResult(FROM_HERE,{base::TaskPriority::USER_VISIBLE},
                  base::BindOnce([](SkBitmap bitmap,int maximum) {
                    const double scale=std::min(1.,static_cast<double>(maximum)/std::max(bitmap.width(),bitmap.height()));
                    if(scale<1)bitmap=skia::ImageOperations::Resize(bitmap,skia::ImageOperations::RESIZE_GOOD,
                        std::max(1,static_cast<int>(bitmap.width()*scale)),std::max(1,static_cast<int>(bitmap.height()*scale)));
                    const auto png=gfx::PNGCodec::FastEncodeBGRASkBitmap(bitmap,false);
                    return png && png->size()<=kImageLimit?std::string(png->begin(),png->end()):std::string();
                  },bitmap,maximum),base::BindOnce([](base::WeakPtr<Catalog> target,GURL image,std::string png){
                    if(target){const bool valid=!png.empty();target->ImageDone(image,std::move(png),"image/png",valid);}
                  },owner,image));
            },self,url,maximum));
      },weak_.GetWeakPtr(),url));
}
void Catalog::ImageDone(GURL url,std::string data,std::string mime,bool valid) {
  image_busy_=false;
  if(valid) {
    while(image_bytes_+data.size()>16*1024*1024 && !image_lru_.empty()) {
      auto found=images_.find(image_lru_.front());image_lru_.pop_front();
      if(found!=images_.end()){image_bytes_-=found->second.bytes->size();images_.erase(found);}
    }
    image_bytes_+=data.size();image_lru_.push_back(url.spec());
    const auto key=base::HexEncodeLower(crypto::hash::Sha256(data));
    images_[url.spec()]={base::MakeRefCounted<base::RefCountedString>(std::move(data)),std::move(mime),key};
  } else image_failed_.insert(url.spec());
  const auto weak=weak_.GetWeakPtr();Changed();if(weak)PumpImage();
}
} // namespace pen::catalog
