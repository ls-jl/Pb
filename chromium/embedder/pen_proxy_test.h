// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#ifndef PEN_BROWSER_PROXY_TEST_H_
#define PEN_BROWSER_PROXY_TEST_H_
#include <memory>
#include <optional>
#include <string>
#include "base/functional/callback.h"
#include "base/memory/weak_ptr.h"
#include "base/timer/timer.h"
#include "mojo/public/cpp/bindings/remote.h"
#include "net/base/address_list.h"
#include "net/dns/public/resolve_error_info.h"
#include "services/network/public/cpp/simple_host_resolver.h"
#include "services/network/public/cpp/simple_url_loader.h"
#include "services/network/public/mojom/network_context.mojom.h"
#include "services/network/public/mojom/tcp_socket.mojom.h"
#include "services/network/public/mojom/url_loader_factory.mojom.h"

namespace pen {
// One user-requested test, with an immutable endpoint and no direct fallback.
// Neither the returned IP nor the response body is persisted or logged.
class ProxyTest final {
 public:
  enum class Phase { kResolving, kConnecting, kFetching, kDone };
  struct Result {
    Phase phase=Phase::kResolving;
    bool reachable=false;
    int error=0,http_status=0;
    std::string ip;
  };
  ProxyTest();
  ~ProxyTest();
  void Start(const std::string& server,base::RepeatingClosure changed);
  const Result& result() const { return result_; }
 private:
  void Resolved(int,const net::ResolveErrorInfo&,const net::AddressList&,
      const net::HostResolverEndpointResults&);
  void Connected(int,const std::optional<net::IPEndPoint>&,
      const std::optional<net::IPEndPoint>&,mojo::ScopedDataPipeConsumerHandle,
      mojo::ScopedDataPipeProducerHandle);
  void Downloaded(std::optional<std::string>);
  void Finish(int);
  Result result_;
  base::RepeatingClosure changed_;
  mojo::Remote<network::mojom::NetworkContext> context_;
  mojo::Remote<network::mojom::URLLoaderFactory> factory_;
  mojo::Remote<network::mojom::TCPConnectedSocket> socket_;
  std::unique_ptr<network::SimpleHostResolver> resolver_;
  std::unique_ptr<network::SimpleURLLoader> loader_;
  base::OneShotTimer timeout_;
  base::WeakPtrFactory<ProxyTest> weak_{this};
};
}  // namespace pen
#endif
