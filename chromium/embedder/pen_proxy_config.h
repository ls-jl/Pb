// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#ifndef PEN_BROWSER_PROXY_CONFIG_H_
#define PEN_BROWSER_PROXY_CONFIG_H_
#include <memory>
#include "base/observer_list.h"
#include "mojo/public/cpp/bindings/remote_set.h"
#include "net/proxy_resolution/proxy_config_service.h"
#include "pen_preferences.h"
#include "services/network/public/mojom/network_context.mojom.h"

namespace pen {
// UI-sequence, Profile-owned routing policy. Isolated maintenance/store contexts
// share this policy, not the Profile's cookies, authentication or cache.
class ProfileProxyConfig final : public net::ProxyConfigService,
                                 public net::ProxyConfigService::Observer {
 public:
  explicit ProfileProxyConfig(const Preferences&,
      std::unique_ptr<net::ProxyConfigService> system = nullptr);
  ~ProfileProxyConfig() override;
  void SetPreferences(const Preferences&);
  void PinPortalRoute(const net::ProxyConfigWithAnnotation&);
  void Bind(network::mojom::NetworkContextParams*);
  void AddObserver(net::ProxyConfigService::Observer*) override;
  void RemoveObserver(net::ProxyConfigService::Observer*) override;
  ConfigAvailability GetLatestProxyConfig(net::ProxyConfigWithAnnotation*) override;
  void OnLazyPoll() override;
  bool UsesPolling() override;
  void OnProxyConfigChanged(const net::ProxyConfigWithAnnotation&, ConfigAvailability) override;
 private:
  void Publish(const net::ProxyConfigWithAnnotation&, ConfigAvailability);
  std::unique_ptr<net::ProxyConfigService> system_;
  std::string mode_, server_;
  std::unique_ptr<net::ProxyConfigWithAnnotation> portal_route_;
  base::ObserverList<net::ProxyConfigService::Observer>::Unchecked observers_;
  mojo::RemoteSet<network::mojom::ProxyConfigClient> clients_;
};
}  // namespace pen
#endif
