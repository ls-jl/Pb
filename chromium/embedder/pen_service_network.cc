// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// ServiceNetwork::ResolveUpdateServers, ServiceNetwork::ServersResolved
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include "pen_browser/pen_service_network.h"
#include "pen_browser/pen_announcement_model.h"
#include <algorithm>
#include "base/functional/bind.h"
#include "base/strings/string_util.h"
#include "base/task/sequenced_task_runner.h"
#include "base/timer/timer.h"
#include "content/public/browser/network_service_instance.h"
#include "mojo/public/cpp/bindings/receiver.h"
#include "net/base/address_list.h"
#include "net/base/host_port_pair.h"
#include "net/base/network_anonymization_key.h"
#include "net/base/load_flags.h"
#include "net/base/net_errors.h"
#include "net/http/http_response_headers.h"
#include "net/proxy_resolution/proxy_config_with_annotation.h"
#include "net/traffic_annotation/network_traffic_annotation.h"
#include "services/cert_verifier/public/mojom/cert_verifier_service_factory.mojom.h"
#include "services/network/public/cpp/resource_request.h"
#include "services/network/public/cpp/resolve_host_client_base.h"
#include "services/network/public/mojom/url_loader_factory.mojom.h"
#include "services/network/public/mojom/url_response_head.mojom.h"

namespace pen {
namespace {
constexpr net::NetworkTrafficAnnotationTag kServiceTraffic =
    net::DefineNetworkTrafficAnnotation("pen_diagnostics_and_updates", R"(
      semantics {
        sender: "Pb native maintenance"
        description: "Fetches public announcements and application releases, and sends consented bug reports or device-free release-server errors."
        trigger: "Presented browser startup, explicit announcement/update/feedback action, or consented error queue."
        data: "Public announcement JSON, release index, application package, or bounded sanitized diagnostic JSON; never browsing cookies."
        destination: OTHER
        destination_other: "cdn.ls-jl.cn"
      }
      policy {
        cookies_allowed: NO
        setting: "Device reports require consent. Release-server errors contain server metadata only."
        policy_exception_justification: "Standalone embedded browser has no enterprise policy service."
      })");
}
ServiceResponse::ServiceResponse() = default;
ServiceResponse::~ServiceResponse() = default;
ServiceResponse::ServiceResponse(ServiceResponse&&) = default;
ServiceResponse& ServiceResponse::operator=(ServiceResponse&&) = default;
struct ServiceNetwork::ServerRoute {
  net::IPAddress address;
  mojo::Remote<network::mojom::ProxyConfigClient> proxy;
  mojo::Remote<network::mojom::NetworkContext> context;
  mojo::Remote<network::mojom::URLLoaderFactory> factory;
};
class ServiceNetwork::Resolver final : public network::ResolveHostClientBase {
 public:
  using Callback = base::OnceCallback<void(std::vector<net::IPAddress>)>;
  Resolver(network::mojom::NetworkContext* context, Callback callback)
      : callback_(std::move(callback)) {
    auto params = network::mojom::ResolveHostParameters::New();
    params->cache_usage = network::mojom::ResolveHostParameters::CacheUsage::DISALLOWED;
    context->ResolveHost(network::mojom::HostResolverHost::NewHostPortPair(
        net::HostPortPair("cdn.ls-jl.cn", 443)),
        net::NetworkAnonymizationKey::CreateTransient(), std::move(params),
        receiver_.BindNewPipeAndPassRemote());
    receiver_.set_disconnect_handler(base::BindOnce(&Resolver::Failed,
        base::Unretained(this)));
    timeout_.Start(FROM_HERE, base::Seconds(5), this, &Resolver::Failed);
  }
  void OnComplete(int32_t result, const net::ResolveErrorInfo&,
      const net::AddressList& addresses,
      const net::HostResolverEndpointResults&) override {
    std::vector<net::IPAddress> unique;
    if (result == net::OK) {
      for (const auto& endpoint : addresses) {
        auto address = endpoint.address();
        if (address.IsIPv4MappedIPv6()) address = net::ConvertIPv4MappedIPv6ToIPv4(address);
        if (address.IsPubliclyRoutable() &&
            std::find(unique.begin(), unique.end(), address) == unique.end())
          unique.push_back(address);
        if (unique.size() == 2) break;
      }
    }
    Finish(std::move(unique));
  }
 private:
  void Failed() { Finish({}); }
  void Finish(std::vector<net::IPAddress> addresses) {
    if (!callback_) return;
    receiver_.reset(); timeout_.Stop();
    base::SequencedTaskRunner::GetCurrentDefault()->PostTask(FROM_HERE,
        base::BindOnce(std::move(callback_), std::move(addresses)));
  }
  Callback callback_;
  mojo::Receiver<network::mojom::ResolveHostClient> receiver_{this};
  base::OneShotTimer timeout_;
};
ServiceNetwork::ServiceNetwork(std::shared_ptr<net::ProxyConfigService> proxy)
    : proxy_service_(std::move(proxy)) {
  if (!proxy_service_) proxy_service_ = net::ProxyConfigService::CreateSystemProxyConfigService(
      base::SequencedTaskRunner::GetCurrentDefault());
  proxy_service_->AddObserver(this);
}
ServiceNetwork::~ServiceNetwork() {
  proxy_service_->RemoveObserver(this);
  CancelAll();
}
bool ServiceNetwork::Allowed(const GURL& url, std::string_view method) {
  if (!url.is_valid() || !url.SchemeIs("https") || url.host() != "cdn.ls-jl.cn" ||
      url.EffectiveIntPort() != 443 || url.has_username() || url.has_password() ||
      url.has_ref() || url.has_query()) return false;
  return method == "POST" ? url.path() == "/api/logs" :
      method == "GET" && (url.path().starts_with("/chromium/") ||
                          url.path().starts_with("/chromium-test/") ||
                          url.path() == announcements::kFeedPath);
}
bool ServiceNetwork::DirectProxy() const {
  net::ProxyConfigWithAnnotation proxy;
  const auto available = proxy_service_->GetLatestProxyConfig(&proxy);
  return available == net::ProxyConfigService::CONFIG_UNSET ||
      (available == net::ProxyConfigService::CONFIG_VALID &&
       proxy.value().Equals(net::ProxyConfig::CreateDirect()));
}
network::mojom::NetworkContextParamsPtr ServiceNetwork::ContextParams(
    mojo::Remote<network::mojom::ProxyConfigClient>& client) {
  auto params = network::mojom::NetworkContextParams::New();
  params->user_agent = "Chromium-YDP";
  params->accept_language = "";
  params->http_cache_enabled = false;
  params->enable_referrers = false;
  params->enable_brotli = true;
  params->cert_verifier_params = content::GetCertVerifierParams(
      cert_verifier::mojom::CertVerifierCreationParams::New());
  params->proxy_config_client_receiver = client.BindNewPipeAndPassReceiver();
  net::ProxyConfigWithAnnotation proxy;
  auto available = proxy_service_->GetLatestProxyConfig(&proxy);
  if (available != net::ProxyConfigService::CONFIG_PENDING)
    params->initial_proxy_config = available == net::ProxyConfigService::CONFIG_VALID ? proxy :
        net::ProxyConfigWithAnnotation::CreateDirect();
  return params;
}
void ServiceNetwork::EnsureContext() {
  if (context_ && context_.is_connected() && factory_ && factory_.is_connected()) return;
  factory_.reset(); context_.reset(); proxy_client_.reset();
  content::CreateNetworkContextInNetworkService(context_.BindNewPipeAndPassReceiver(), ContextParams(proxy_client_));
  auto factory = network::mojom::URLLoaderFactoryParams::New();
  factory->process_id = network::OriginatingProcessId::browser();
  factory->automatically_assign_isolation_info = true;
  factory->is_orb_enabled = false;
  factory->is_trusted = true;
  context_->CreateURLLoaderFactory(factory_.BindNewPipeAndPassReceiver(), std::move(factory));
}
void ServiceNetwork::OnProxyConfigChanged(const net::ProxyConfigWithAnnotation& value,
    net::ProxyConfigService::ConfigAvailability available) {
  if (available == net::ProxyConfigService::CONFIG_PENDING) return;
  const auto config = available == net::ProxyConfigService::CONFIG_VALID ? value :
      net::ProxyConfigWithAnnotation::CreateDirect();
  if (proxy_client_) proxy_client_->OnProxyConfigUpdated(config);
  for (const auto& [name, route] : routes_)
    if (route->proxy) route->proxy->OnProxyConfigUpdated(config);
}
network::mojom::URLLoaderFactory* ServiceNetwork::factory() { EnsureContext(); return factory_.get(); }
void ServiceNetwork::ResolveUpdateServers(ServersCallback callback) {
  const auto generation = ++resolution_generation_;
  resolver_.reset(); routes_.clear();
  if (!DirectProxy()) {
    base::SequencedTaskRunner::GetCurrentDefault()->PostTask(FROM_HERE,
        base::BindOnce(std::move(callback), std::vector<std::string>{}));
    return;
  }
  EnsureContext();
  resolver_ = std::make_unique<Resolver>(context_.get(), base::BindOnce(
      &ServiceNetwork::ServersResolved, weak_factory_.GetWeakPtr(), generation, std::move(callback)));
}
void ServiceNetwork::ReleaseUpdateServers() {
  ++resolution_generation_; resolver_.reset(); routes_.clear();
}
void ServiceNetwork::ServersResolved(uint64_t generation, ServersCallback callback,
    std::vector<net::IPAddress> addresses) {
  if (generation != resolution_generation_) return;
  std::vector<std::string> names;
  if (DirectProxy()) {
    for (const auto& address : addresses) {
      auto route = std::make_unique<ServerRoute>(); route->address = address;
      names.push_back(address.ToString()); routes_[names.back()] = std::move(route);
    }
  }
  std::move(callback).Run(std::move(names));
}
network::mojom::URLLoaderFactory* ServiceNetwork::FactoryForServer(std::string_view address) {
  if (address.empty()) return factory();
  auto found = routes_.find(std::string(address));
  if (found == routes_.end() || !DirectProxy()) return nullptr;
  auto& route = *found->second;
  if (!route.context || !route.context.is_connected() || !route.factory || !route.factory.is_connected()) {
    route.factory.reset(); route.context.reset(); route.proxy.reset();
    auto params = ContextParams(route.proxy);
    params->pen_update_server_address = route.address;
    content::CreateNetworkContextInNetworkService(route.context.BindNewPipeAndPassReceiver(), std::move(params));
    auto factory = network::mojom::URLLoaderFactoryParams::New();
    factory->process_id = network::OriginatingProcessId::browser();
    factory->automatically_assign_isolation_info = true;
    factory->is_orb_enabled = false; factory->is_trusted = true;
    route.context->CreateURLLoaderFactory(route.factory.BindNewPipeAndPassReceiver(), std::move(factory));
  }
  return route.factory.get();
}
std::unique_ptr<network::SimpleURLLoader> ServiceNetwork::CreateLoader(const GURL& url,
    std::string_view method, const net::HttpRequestHeaders& extra, std::string_view bearer) {
  if (!Allowed(url, method) || (!bearer.empty() && method != "POST")) return nullptr;
  auto request = std::make_unique<network::ResourceRequest>();
  request->url = url; request->method = method;
  request->credentials_mode = network::mojom::CredentialsMode::kOmit;
  request->redirect_mode = network::mojom::RedirectMode::kError;
  request->load_flags = net::LOAD_DISABLE_CACHE;
  request->do_not_prompt_for_login = true;
  // Callers can set representation/range preconditions, never identity headers.
  for (const auto& pair : extra.GetHeaderVector())
    if (base::EqualsCaseInsensitiveASCII(pair.key, "Range") ||
        base::EqualsCaseInsensitiveASCII(pair.key, "If-Match") ||
        base::EqualsCaseInsensitiveASCII(pair.key, "If-Range"))
      request->headers.SetHeader(pair.key, pair.value);
  request->headers.SetHeader("User-Agent", "Chromium-YDP");
  request->headers.SetHeader("Accept-Encoding", "identity");
  if (!bearer.empty()) request->headers.SetHeader("Authorization", "Bearer " + std::string(bearer));
  auto loader = network::SimpleURLLoader::Create(std::move(request), kServiceTraffic);
  loader->SetTimeoutDuration(base::Seconds(30));
  loader->SetAllowHttpErrorResults(true);
  return loader;
}
uint64_t ServiceNetwork::Fetch(const GURL& url, Callback callback, size_t limit,
    const net::HttpRequestHeaders& headers) {
  return FetchFromServer(url, {}, std::move(callback), limit, headers);
}
uint64_t ServiceNetwork::FetchFromServer(const GURL& url, std::string_view address,
    Callback callback, size_t limit, const net::HttpRequestHeaders& headers) {
  auto loader = CreateLoader(url, "GET", headers);
  auto* selected = loader ? FactoryForServer(address) : nullptr;
  if (!loader || !selected || !limit || limit > 1024*1024) {
    ServiceResponse response;
    response.net_error = !limit || limit > 1024*1024 ? net::ERR_INVALID_ARGUMENT :
        loader ? net::ERR_NETWORK_CHANGED : net::ERR_INVALID_URL;
    // Match successful requests: callers can record the returned request ID
    // before any callback, including an immediately rejected request.
    base::SequencedTaskRunner::GetCurrentDefault()->PostTask(FROM_HERE,
        base::BindOnce([](base::WeakPtr<ServiceNetwork> owner, Callback reply, ServiceResponse result) {
          if (owner) std::move(reply).Run(std::move(result));
        }, weak_factory_.GetWeakPtr(), std::move(callback), std::move(response)));
    return 0;
  }
  const auto id = ++sequence_;
  auto* raw = loader.get(); pending_[id] = std::move(loader);
  if (!address.empty()) {
    raw->SetTimeoutDuration(base::Seconds(5));
    raw->SetAllowPartialResults(true);
  }
  raw->SetOnResponseStartedCallback(base::BindOnce(
      [](base::WeakPtr<ServiceNetwork> owner, uint64_t key, base::TimeTicks start,
         const GURL&, const network::mojom::URLResponseHead&) {
        if (owner) owner->response_latencies_[key] = base::TimeTicks::Now() - start;
      }, weak_factory_.GetWeakPtr(), id, base::TimeTicks::Now()));
  raw->DownloadToString(selected, base::BindOnce(&ServiceNetwork::Complete,
      weak_factory_.GetWeakPtr(), id, std::move(callback)), limit);
  return id;
}
uint64_t ServiceNetwork::Upload(std::string gzip, std::string_view bearer, Callback callback) {
  auto loader = CreateLoader(GURL("https://cdn.ls-jl.cn/api/logs"), "POST", {}, bearer);
  if (!loader || bearer.empty()) return 0;
  const auto id = ++sequence_;
  auto* raw = loader.get(); pending_[id] = std::move(loader);
  raw->AttachStringForUpload(gzip, "application/gzip");
  raw->DownloadToString(factory(), base::BindOnce(&ServiceNetwork::Complete,
      weak_factory_.GetWeakPtr(), id, std::move(callback)), 4096);
  return id;
}
void ServiceNetwork::Complete(uint64_t id, Callback callback, std::optional<std::string> body) {
  const auto found = pending_.find(id);
  if (found == pending_.end()) return;
  ServiceResponse response;
  response.net_error = found->second->NetError(); response.body = std::move(body);
  auto latency = response_latencies_.find(id);
  if (latency != response_latencies_.end()) {
    response.headers_latency = latency->second; response_latencies_.erase(latency);
  }
  if (auto* info = found->second->ResponseInfo(); info && info->headers) {
    response.headers = info->headers; response.status = info->headers->response_code();
  }
  pending_.erase(found);
  std::move(callback).Run(std::move(response));
}
void ServiceNetwork::Cancel(uint64_t id) { pending_.erase(id); response_latencies_.erase(id); }
void ServiceNetwork::CancelAll() {
  weak_factory_.InvalidateWeakPtrs();
  pending_.clear(); response_latencies_.clear(); ReleaseUpdateServers();
}
}  // namespace pen
