// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// ServiceResponse
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#ifndef PEN_BROWSER_SERVICE_NETWORK_H_
#define PEN_BROWSER_SERVICE_NETWORK_H_
#include <map>
#include <memory>
#include <optional>
#include <string>
#include <vector>
#include "base/files/file_path.h"
#include "base/functional/callback.h"
#include "base/memory/weak_ptr.h"
#include "base/time/time.h"
#include "net/base/ip_address.h"
#include "mojo/public/cpp/bindings/remote.h"
#include "net/http/http_request_headers.h"
#include "net/http/http_response_headers.h"
#include "net/proxy_resolution/proxy_config_service.h"
#include "services/network/public/cpp/simple_url_loader.h"
#include "services/network/public/mojom/network_context.mojom.h"
#include "services/network/public/mojom/url_loader_factory.mojom.h"
#include "services/network/public/mojom/proxy_config_with_annotation.mojom.h"
#include "url/gurl.h"

namespace pen {
struct ServiceResponse {
  ServiceResponse();
  ~ServiceResponse();
  ServiceResponse(ServiceResponse&&);
  ServiceResponse& operator=(ServiceResponse&&);
  int net_error = 0;
  int status = 0;
  scoped_refptr<net::HttpResponseHeaders> headers;
  std::optional<std::string> body;
  base::TimeDelta headers_latency;
};

// Browser-sequence only. Isolated credentials/cache; routing may follow a Profile.
class ServiceNetwork final : public net::ProxyConfigService::Observer {
 public:
  using Callback = base::OnceCallback<void(ServiceResponse)>;
  using ServersCallback = base::OnceCallback<void(std::vector<std::string>)>;
  explicit ServiceNetwork(std::shared_ptr<net::ProxyConfigService> proxy = nullptr);
  ~ServiceNetwork() override;
  static bool Allowed(const GURL&, std::string_view method);
  std::unique_ptr<network::SimpleURLLoader> CreateLoader(const GURL&,
      std::string_view method, const net::HttpRequestHeaders& extra = {},
      std::string_view bearer = {});
  network::mojom::URLLoaderFactory* factory();
  // Only DNS results from this job are eligible for isolated, hostname-preserving
  // update routes. A system proxy disables route selection, not proxy policy.
  void ResolveUpdateServers(ServersCallback);
  void ReleaseUpdateServers();
  network::mojom::URLLoaderFactory* FactoryForServer(std::string_view address);
  // Bounded to 1 MiB. Rejection returns 0 and posts a failure callback rather
  // than reentering the caller. Cancel/CancelAll suppress pending callbacks.
  uint64_t Fetch(const GURL&, Callback, size_t limit = 1024 * 1024,
                 const net::HttpRequestHeaders& headers = {});
  uint64_t FetchFromServer(const GURL&, std::string_view address, Callback,
                          size_t limit, const net::HttpRequestHeaders& headers);
  uint64_t Upload(std::string gzip, std::string_view bearer, Callback);
  void Cancel(uint64_t);
  void CancelAll();
  void OnProxyConfigChanged(const net::ProxyConfigWithAnnotation&,
      net::ProxyConfigService::ConfigAvailability) override;
 private:
  class Resolver;
  struct ServerRoute;
  bool DirectProxy() const;
  network::mojom::NetworkContextParamsPtr ContextParams(
      mojo::Remote<network::mojom::ProxyConfigClient>&);
  void ServersResolved(uint64_t generation, ServersCallback, std::vector<net::IPAddress>);
  void EnsureContext();
  void Complete(uint64_t, Callback, std::optional<std::string>);
  uint64_t sequence_ = 0;
  uint64_t resolution_generation_ = 0;
  std::map<uint64_t, std::unique_ptr<network::SimpleURLLoader>> pending_;
  std::map<uint64_t, base::TimeDelta> response_latencies_;
  std::shared_ptr<net::ProxyConfigService> proxy_service_;
  std::unique_ptr<Resolver> resolver_;
  std::map<std::string, std::unique_ptr<ServerRoute>> routes_;
  mojo::Remote<network::mojom::ProxyConfigClient> proxy_client_;
  mojo::Remote<network::mojom::NetworkContext> context_;
  mojo::Remote<network::mojom::URLLoaderFactory> factory_;
  base::WeakPtrFactory<ServiceNetwork> weak_factory_{this};
};
}  // namespace pen
#endif
