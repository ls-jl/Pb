// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// WithinRoot, Network::Complete
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include "pen_catalog_network.h"
#include "pen_extension_catalog.h"
#include "base/functional/bind.h"
#include "base/task/sequenced_task_runner.h"
#include "content/public/browser/network_service_instance.h"
#include "net/base/load_flags.h"
#include "net/base/net_errors.h"
#include "net/proxy_resolution/proxy_config_with_annotation.h"
#include "net/traffic_annotation/network_traffic_annotation.h"
#include "services/cert_verifier/public/mojom/cert_verifier_service_factory.mojom.h"
#include "services/network/public/cpp/resource_request.h"
#include "services/network/public/mojom/url_loader_factory.mojom.h"
#include "services/network/public/mojom/url_response_head.mojom.h"
#include "url/origin.h"

namespace pen::catalog {
namespace {
constexpr auto kTraffic=net::DefineNetworkTrafficAnnotation("pb_extension_catalog",R"(
semantics {sender:"Pb extension store" description:"Fetches a selected extension source's catalog, artwork and user-requested packages."
trigger:"User opens or refreshes the store or accepts a package download." data:"Public source resource URL, without site credentials."
destination:WEBSITE}
policy {cookies_allowed:NO setting:"Sources and package installations are controlled by the user."
policy_exception_justification:"Standalone embedded browser."})");
}
bool WithinRoot(const GURL& root,const GURL& url) {
  if(SourceRoot(root.spec())!=root || url::Origin::Create(root)!=url::Origin::Create(url) ||
      !url.path().starts_with(root.path()) || url.has_username() || url.has_password() ||
      url.has_query() || url.has_ref())return false;
  return Resource(root,std::string(url.path().substr(root.path().size())))==url;
}
Network::Network(std::shared_ptr<net::ProxyConfigService> proxy):proxy_service_(std::move(proxy)) {
  if(!proxy_service_)proxy_service_=net::ProxyConfigService::CreateSystemProxyConfigService(base::SequencedTaskRunner::GetCurrentDefault());
  proxy_service_->AddObserver(this);
}
Network::~Network(){Cancel();proxy_service_->RemoveObserver(this);}
network::mojom::URLLoaderFactory* Network::factory() {
  if(context_ && context_.is_connected() && factory_ && factory_.is_connected())return factory_.get();
  factory_.reset();context_.reset();proxy_.reset();
  auto params=network::mojom::NetworkContextParams::New();
  params->user_agent="Pb-Extension-Store";params->accept_language="";
  params->http_cache_enabled=false;params->enable_referrers=false;
  params->cert_verifier_params=content::GetCertVerifierParams(cert_verifier::mojom::CertVerifierCreationParams::New());
  params->proxy_config_client_receiver=proxy_.BindNewPipeAndPassReceiver();
  net::ProxyConfigWithAnnotation config;
  const auto state=proxy_service_->GetLatestProxyConfig(&config);
  if(state!=net::ProxyConfigService::CONFIG_PENDING)params->initial_proxy_config=
      state==net::ProxyConfigService::CONFIG_VALID?config:net::ProxyConfigWithAnnotation::CreateDirect();
  content::CreateNetworkContextInNetworkService(context_.BindNewPipeAndPassReceiver(),std::move(params));
  auto spec=network::mojom::URLLoaderFactoryParams::New();
  spec->process_id=network::OriginatingProcessId::browser();spec->automatically_assign_isolation_info=true;
  spec->is_orb_enabled=false;spec->is_trusted=true;
  context_->CreateURLLoaderFactory(factory_.BindNewPipeAndPassReceiver(),std::move(spec));
  return factory_.get();
}
void Network::OnProxyConfigChanged(const net::ProxyConfigWithAnnotation& value,
    net::ProxyConfigService::ConfigAvailability availability) {
  if(proxy_ && availability!=net::ProxyConfigService::CONFIG_PENDING)
    proxy_->OnProxyConfigUpdated(availability==net::ProxyConfigService::CONFIG_VALID?value:
        net::ProxyConfigWithAnnotation::CreateDirect());
}
std::unique_ptr<network::SimpleURLLoader> Network::Loader(const GURL& root,const GURL& url,const net::HttpRequestHeaders& headers) {
  if(!WithinRoot(root,url))return {};
  auto request=std::make_unique<network::ResourceRequest>();request->url=url;
  request->credentials_mode=network::mojom::CredentialsMode::kOmit;
  // Reject redirects rather than follow a source outside its declared root.
  request->redirect_mode=network::mojom::RedirectMode::kError;
  request->load_flags=net::LOAD_DISABLE_CACHE;request->do_not_prompt_for_login=true;
  request->headers.SetHeader("Accept-Encoding","identity");
  for(const auto& header:headers.GetHeaderVector())
    if(header.key=="Range" || header.key=="If-Range")request->headers.SetHeader(header.key,header.value);
  auto loader=network::SimpleURLLoader::Create(std::move(request),kTraffic);
  loader->SetTimeoutDuration(base::Seconds(30));
  return loader;
}
void Network::Fetch(const GURL& root,const GURL& url,size_t limit,Reply reply) {
  auto loader=limit && limit<=kJsonLimit && pending_.size()<4?Loader(root,url):nullptr;
  if(!loader) {
    base::SequencedTaskRunner::GetCurrentDefault()->PostTask(FROM_HERE,
        base::BindOnce(std::move(reply),net::ERR_INVALID_ARGUMENT,std::nullopt));return;
  }
  const auto id=++sequence_;auto* raw=loader.get();pending_[id]=std::move(loader);
  raw->DownloadToString(factory(),base::BindOnce(&Network::Complete,weak_.GetWeakPtr(),id,std::move(reply)),limit);
}
void Network::Complete(uint64_t id,Reply reply,std::optional<std::string> body) {
  auto found=pending_.find(id);if(found==pending_.end())return;
  int result=found->second->NetError();
  const auto* info=found->second->ResponseInfo();
  if(result==net::OK && (!info || !info->headers || info->headers->response_code()!=200))result=net::ERR_INVALID_RESPONSE;
  pending_.erase(found);std::move(reply).Run(result,std::move(body));
}
void Network::Cancel(){weak_.InvalidateWeakPtrs();pending_.clear();factory_.reset();context_.reset();proxy_.reset();}
} // namespace pen::catalog
