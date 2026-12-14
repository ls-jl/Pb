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
#include "pen_proxy_test.h"
#include "pen_proxy_endpoint.h"
#include "base/functional/bind.h"
#include "base/json/json_reader.h"
#include "content/public/browser/network_service_instance.h"
#include "net/base/ip_address.h"
#include "net/base/load_flags.h"
#include "net/base/net_errors.h"
#include "net/base/network_anonymization_key.h"
#include "net/base/proxy_string_util.h"
#include "net/proxy_resolution/proxy_config_with_annotation.h"
#include "net/traffic_annotation/network_traffic_annotation.h"
#include "services/cert_verifier/public/mojom/cert_verifier_service_factory.mojom.h"
#include "services/network/public/cpp/resource_request.h"
#include "services/network/public/mojom/url_response_head.mojom.h"

namespace pen {
namespace {
constexpr auto kTraffic=net::DefineNetworkTrafficAnnotation("pb_proxy_test",R"(
semantics {sender:"Pb proxy test"
description:"Checks a user-selected proxy port and requests ipinfo.io through that exact proxy to display its exit IP."
trigger:"User presses Test proxy in settings." data:"Proxy hostname and a public IP lookup, without cookies or credentials."
destination:OTHER destination_other:"User-selected proxy and ipinfo.io"}
policy {cookies_allowed:NO setting:"Runs only on explicit user request."
policy_exception_justification:"Standalone embedded browser."})");
}
ProxyTest::ProxyTest()=default;
ProxyTest::~ProxyTest()=default;
void ProxyTest::Start(const std::string& server,base::RepeatingClosure changed) {
  changed_=std::move(changed);
  const auto endpoint=ParseProxyEndpoint(server);
  if(!endpoint){Finish(net::ERR_INVALID_ARGUMENT);return;}
  const auto proxy=net::ProxyUriToProxyServer(endpoint->uri,net::ProxyServer::SCHEME_HTTP);
  if(!proxy.is_valid()){Finish(net::ERR_INVALID_ARGUMENT);return;}
  auto params=network::mojom::NetworkContextParams::New();
  params->user_agent="Pb-Proxy-Test";params->accept_language="";
  params->http_cache_enabled=false;params->enable_referrers=false;
  params->cert_verifier_params=content::GetCertVerifierParams(cert_verifier::mojom::CertVerifierCreationParams::New());
  net::ProxyConfig config;config.proxy_rules().ParseFromString(endpoint->uri);
  params->initial_proxy_config=net::ProxyConfigWithAnnotation(config,kTraffic);
  content::CreateNetworkContextInNetworkService(context_.BindNewPipeAndPassReceiver(),std::move(params));
  context_.set_disconnect_handler(base::BindOnce(&ProxyTest::Finish,weak_.GetWeakPtr(),net::ERR_FAILED));
  timeout_.Start(FROM_HERE,base::Seconds(7),base::BindOnce(&ProxyTest::Finish,weak_.GetWeakPtr(),net::ERR_TIMED_OUT));
  resolver_=network::SimpleHostResolver::Create(context_.get());
  resolver_->ResolveHost(network::mojom::HostResolverHost::NewHostPortPair(proxy.host_port_pair()),
      net::NetworkAnonymizationKey::CreateTransient(),nullptr,
      base::BindOnce(&ProxyTest::Resolved,weak_.GetWeakPtr()));
  changed_.Run();
}
void ProxyTest::Resolved(int error,const net::ResolveErrorInfo&,const net::AddressList& addresses,
    const net::HostResolverEndpointResults&) {
  if(error!=net::OK || addresses.empty()){Finish(error==net::OK?net::ERR_NAME_NOT_RESOLVED:error);return;}
  result_.phase=Phase::kConnecting;
  context_->CreateTCPConnectedSocket(std::nullopt,addresses,nullptr,net::MutableNetworkTrafficAnnotationTag(kTraffic),
      socket_.BindNewPipeAndPassReceiver(),mojo::NullRemote(),
      base::BindOnce(&ProxyTest::Connected,weak_.GetWeakPtr()));
  changed_.Run();
}
void ProxyTest::Connected(int error,const std::optional<net::IPEndPoint>&,
    const std::optional<net::IPEndPoint>&,mojo::ScopedDataPipeConsumerHandle,
    mojo::ScopedDataPipeProducerHandle) {
  socket_.reset();
  if(error!=net::OK){Finish(error);return;}
  result_.reachable=true;result_.phase=Phase::kFetching;
  timeout_.Start(FROM_HERE,base::Seconds(12),base::BindOnce(&ProxyTest::Finish,weak_.GetWeakPtr(),net::ERR_TIMED_OUT));
  auto spec=network::mojom::URLLoaderFactoryParams::New();
  spec->process_id=network::OriginatingProcessId::browser();
  spec->automatically_assign_isolation_info=true;spec->is_orb_enabled=false;
  context_->CreateURLLoaderFactory(factory_.BindNewPipeAndPassReceiver(),std::move(spec));
  auto request=std::make_unique<network::ResourceRequest>();request->url=GURL("https://ipinfo.io/json");
  request->credentials_mode=network::mojom::CredentialsMode::kOmit;
  request->redirect_mode=network::mojom::RedirectMode::kError;
  request->load_flags=net::LOAD_DISABLE_CACHE;request->do_not_prompt_for_login=true;
  loader_=network::SimpleURLLoader::Create(std::move(request),kTraffic);
  loader_->SetTimeoutDuration(base::Seconds(10));
  loader_->DownloadToString(factory_.get(),base::BindOnce(&ProxyTest::Downloaded,weak_.GetWeakPtr()),16*1024);
  changed_.Run();
}
void ProxyTest::Downloaded(std::optional<std::string> body) {
  int error=loader_->NetError();
  const auto* info=loader_->ResponseInfo();
  if(info && info->headers)result_.http_status=info->headers->response_code();
  if(error==net::OK && (!info || !info->proxy_chain.IsValid() || info->proxy_chain.is_direct()))
    error=net::ERR_PROXY_CONNECTION_FAILED;
  if(error==net::OK && result_.http_status!=200)error=net::ERR_HTTP_RESPONSE_CODE_FAILURE;
  if(error==net::OK) {
    const auto json=body?base::JSONReader::ReadDict(*body,base::JSON_PARSE_RFC):std::nullopt;
    const auto* value=json?json->FindString("ip"):nullptr;
    net::IPAddress ip;
    if(!value || !ip.AssignFromIPLiteral(*value))error=net::ERR_INVALID_RESPONSE;
    else result_.ip=ip.ToString();
  }
  Finish(error);
}
void ProxyTest::Finish(int error) {
  if(result_.phase==Phase::kDone)return;
  result_.error=error;result_.phase=Phase::kDone;
  timeout_.Stop();weak_.InvalidateWeakPtrs();
  loader_.reset();resolver_.reset();socket_.reset();factory_.reset();context_.reset();
  if(changed_)changed_.Run();
}
}  // namespace pen
