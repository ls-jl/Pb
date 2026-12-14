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
#include "pen_catalog_transfer.h"
#include "pen_download_policy.h"
#include <array>
#include <cerrno>
#include <unistd.h>
#include "base/functional/bind.h"
#include "base/strings/string_number_conversions.h"
#include "crypto/hash.h"
#include "services/network/public/mojom/url_response_head.mojom.h"

namespace pen::catalog {
Transfer::Transfer(Network* network,GURL root,Detail detail,std::shared_ptr<downloads::Lease> lease,
    scoped_refptr<base::SequencedTaskRunner> io,std::string etag,Progress progress,Done done)
    :network_(network),root_(std::move(root)),detail_(std::move(detail)),lease_(std::move(lease)),io_(std::move(io)),
     etag_(std::move(etag)),progress_(std::move(progress)),done_(std::move(done)){}
Transfer::~Transfer()=default;
void Transfer::Start() {
  offset_=lease_->bytes;
  // A new request is constructed here, never borrowed from a site context.
  net::HttpRequestHeaders headers;
  if(offset_) {
    if(!downloads::StrongEtag(etag_)){Finish({},"download_restart_required");return;}
    headers.SetHeader("Range","bytes="+base::NumberToString(offset_)+"-");headers.SetHeader("If-Range",etag_);
  }
  loader_=network_->Loader(root_,detail_.package,headers);
  if(!loader_){Finish({},"store_network_error");return;}
  loader_->SetTimeoutDuration(base::Minutes(10));
  loader_->SetOnResponseStartedCallback(base::BindOnce([](base::WeakPtr<Transfer> self,const GURL& url,
      const network::mojom::URLResponseHead& response){
    if(!self)return;
    const auto* headers=response.headers.get();
    if(!headers || url!=self->detail_.package)return;
    auto tag=headers->GetNormalizedHeader("etag").value_or(std::string());
    int64_t first=0,last=0,total=0;
    if(self->offset_) {
      self->response_valid_=headers->GetContentRangeFor206(&first,&last,&total) &&
          downloads::ResumeEntity(self->etag_,tag,headers->response_code(),self->offset_,first,last,total,self->detail_.size);
    } else {
      const auto length=headers->GetContentLength();
      self->response_valid_=headers->response_code()==200 && (!length || length->InBytes()==self->detail_.size);
    }
    if(self->response_valid_)self->etag_=std::move(tag);
  },weak_.GetWeakPtr()));
  loader_->DownloadAsStream(network_->factory(),this);
}
void Transfer::OnDataReceived(std::string_view bytes,base::OnceClosure resume) {
  if(!response_valid_ || bytes.size()>1024*1024){Finish({},"download_entity_changed");return;}
  io_->PostTaskAndReplyWithResult(FROM_HERE,base::BindOnce([](std::shared_ptr<downloads::Lease> lease,
      int64_t maximum,std::string bytes){
    if(!lease->hash || lease->bytes>maximum || static_cast<int64_t>(bytes.size())>maximum-lease->bytes ||
        !lease->directory->HasSpace(bytes.size()))return std::pair(false,lease->bytes);
    size_t wrote=0;
    while(wrote<bytes.size()) {
      const auto remaining=base::as_byte_span(bytes).subspan(wrote);
      const auto n=pwrite(lease->fd.get(),remaining.data(),remaining.size(),lease->bytes);
      if(n<0 && errno==EINTR)continue;
      if(n<=0)return std::pair(false,lease->bytes);
      lease->hash->Update(base::as_byte_span(bytes).subspan(wrote,static_cast<size_t>(n)));
      wrote+=static_cast<size_t>(n);lease->bytes+=n;
    }
    return std::pair(true,lease->bytes);
  },lease_,detail_.size,std::string(bytes)),base::BindOnce([](base::WeakPtr<Transfer> self,base::OnceClosure resume,
      std::pair<bool,int64_t> result){
    if(!self)return;
    if(!result.first){self->Finish({},"download_storage_failed");return;}
    const auto weak=self;self->progress_.Run(result.second,self->etag_);
    if(weak)std::move(resume).Run();
  },weak_.GetWeakPtr(),std::move(resume)));
}
void Transfer::OnComplete(bool success) {
  if(!success || !response_valid_){Finish({},"store_network_error");return;}
  io_->PostTaskAndReplyWithResult(FROM_HERE,base::BindOnce([](std::shared_ptr<downloads::Lease> lease,Detail detail){
    std::array<uint8_t,crypto::hash::kSha256Size> hash{};
    if(!lease->hash || lease->bytes!=detail.size)return std::pair(downloads::FileIdentity(),std::string("store_package_mismatch"));
    lease->hash->Clone()->Finish(hash);
    if(base::HexEncodeLower(hash)!=detail.sha256)return std::pair(downloads::FileIdentity(),std::string("store_package_mismatch"));
    downloads::FileIdentity file;
    const bool ok=lease->directory->Publish(lease->identity,lease->fd.get(),lease->suggested,&file);
    return std::pair(file,ok?std::string():std::string("download_storage_failed"));
  },lease_,detail_),base::BindOnce([](base::WeakPtr<Transfer> self,std::pair<downloads::FileIdentity,std::string> result){
    if(self)self->Finish(std::move(result.first),std::move(result.second));
  },weak_.GetWeakPtr()));
}
void Transfer::OnRetry(base::OnceClosure){Finish({},"store_network_error");}
void Transfer::Finish(downloads::FileIdentity file,std::string error) {
  weak_.InvalidateWeakPtrs();loader_.reset();
  if(done_)std::move(done_).Run(std::move(file),std::move(error));
}
} // namespace pen::catalog
