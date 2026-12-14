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
