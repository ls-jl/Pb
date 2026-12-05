// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#ifndef PEN_BROWSER_CATALOG_NETWORK_H_
#define PEN_BROWSER_CATALOG_NETWORK_H_

#include <map>
#include <memory>
#include <optional>
#include <string>
#include "base/functional/callback.h"
#include "base/memory/weak_ptr.h"
#include "mojo/public/cpp/bindings/remote.h"
#include "net/proxy_resolution/proxy_config_service.h"
#include "services/network/public/cpp/simple_url_loader.h"
#include "services/network/public/mojom/network_context.mojom.h"
#include "services/network/public/mojom/url_loader_factory.mojom.h"
#include "url/gurl.h"

namespace pen::catalog {
// Separate from site, diagnostics and OTA contexts. No persistent network state
// or authentication; every URL is scoped to one user-selected source root.
class Network final : public net::ProxyConfigService::Observer {
 public:
  using Reply=base::OnceCallback<void(int,std::optional<std::string>)>;
  explicit Network(std::shared_ptr<net::ProxyConfigService> proxy = nullptr);
  ~Network() override;
  void Fetch(const GURL& root,const GURL& url,size_t limit,Reply);
  std::unique_ptr<network::SimpleURLLoader> Loader(const GURL& root,const GURL& url,
      const net::HttpRequestHeaders& headers={});
  network::mojom::URLLoaderFactory* factory();
  void Cancel();
  void OnProxyConfigChanged(const net::ProxyConfigWithAnnotation&,
      net::ProxyConfigService::ConfigAvailability) override;
 private:
  void Complete(uint64_t,Reply,std::optional<std::string>);
  std::shared_ptr<net::ProxyConfigService> proxy_service_;
  mojo::Remote<network::mojom::ProxyConfigClient> proxy_;
  mojo::Remote<network::mojom::NetworkContext> context_;
  mojo::Remote<network::mojom::URLLoaderFactory> factory_;
  std::map<uint64_t,std::unique_ptr<network::SimpleURLLoader>> pending_;
  uint64_t sequence_=0;
  base::WeakPtrFactory<Network> weak_{this};
};
bool WithinRoot(const GURL& root,const GURL& url);
} // namespace pen::catalog
#endif
