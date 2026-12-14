// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// ProfileProxyConfig::SetPreferences, ProfileProxyConfig::Publish
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include "pen_proxy_config.h"
#include "pen_proxy_endpoint.h"
#include "base/task/sequenced_task_runner.h"
#include "net/base/proxy_string_util.h"
#include "net/proxy_resolution/proxy_config_with_annotation.h"
#include "net/traffic_annotation/network_traffic_annotation.h"

namespace pen {
namespace {
constexpr auto kProxyTraffic = net::DefineNetworkTrafficAnnotation("pb_profile_proxy", R"(
semantics { sender: "Pb network configuration"
description: "Routes browser and isolated maintenance/store requests through the user's selected proxy."
trigger: "A Profile's network settings change, or a network context starts."
data: "Proxy protocol, hostname and port, without credentials."
destination: OTHER destination_other: "User-selected proxy server" }
policy { cookies_allowed: NO setting: "Settings > Network and proxy. System routing is the default."
policy_exception_justification: "Standalone embedded browser." })");
}
ProfileProxyConfig::ProfileProxyConfig(const Preferences& preferences,
    std::unique_ptr<net::ProxyConfigService> system)
    : system_(system ? std::move(system) : CreateSystemProxyConfigService(
          base::SequencedTaskRunner::GetCurrentDefault())),
      mode_(Preference(preferences, "proxy_mode")),
      server_(Preference(preferences, "proxy_server")) {
  system_->AddObserver(this);
}
ProfileProxyConfig::~ProfileProxyConfig() { system_->RemoveObserver(this); }
void ProfileProxyConfig::AddObserver(net::ProxyConfigService::Observer* observer) {
  observers_.AddObserver(observer);
}
void ProfileProxyConfig::RemoveObserver(net::ProxyConfigService::Observer* observer) {
  observers_.RemoveObserver(observer);
}
void ProfileProxyConfig::PinPortalRoute(const net::ProxyConfigWithAnnotation& route) {
  portal_route_ = std::make_unique<net::ProxyConfigWithAnnotation>(route);
  Publish(*portal_route_, CONFIG_VALID);
}
net::ProxyConfigService::ConfigAvailability ProfileProxyConfig::GetLatestProxyConfig(
    net::ProxyConfigWithAnnotation* result) {
  if (portal_route_) {
    *result = *portal_route_;
    return CONFIG_VALID;
  }
  if (mode_ == "system") return system_->GetLatestProxyConfig(result);
  if (mode_ == "direct") {
    *result = net::ProxyConfigWithAnnotation::CreateDirect();
    return CONFIG_VALID;
  }
  const auto endpoint = ParseProxyEndpoint(server_);
  // A corrupt manual setting must never turn into silent direct access.
  if (!endpoint) return CONFIG_PENDING;
  const auto proxy = net::ProxyUriToProxyServer(endpoint->uri, net::ProxyServer::SCHEME_HTTP);
  if (!proxy.is_valid()) return CONFIG_PENDING;
  net::ProxyConfig config;
  config.proxy_rules().ParseFromString(endpoint->uri);
  *result = net::ProxyConfigWithAnnotation(config, kProxyTraffic);
  return CONFIG_VALID;
}
void ProfileProxyConfig::Bind(network::mojom::NetworkContextParams* params) {
  mojo::Remote<network::mojom::ProxyConfigClient> client;
  params->proxy_config_client_receiver = client.BindNewPipeAndPassReceiver();
  net::ProxyConfigWithAnnotation config;
  const auto available = GetLatestProxyConfig(&config);
  if (available != CONFIG_PENDING)
    params->initial_proxy_config = available == CONFIG_VALID ? config :
        net::ProxyConfigWithAnnotation::CreateDirect();
  clients_.Add(std::move(client));
}
void ProfileProxyConfig::SetPreferences(const Preferences& preferences) {
  if (portal_route_) return;
  const auto mode = Preference(preferences, "proxy_mode");
  const auto server = Preference(preferences, "proxy_server");
  if (mode == mode_ && server == server_) return;
  if (mode == "manual" && !ParseProxyEndpoint(server)) return;
  mode_ = mode; server_ = server;
  net::ProxyConfigWithAnnotation config;
  const auto available = GetLatestProxyConfig(&config);
  Publish(config, available);
}
void ProfileProxyConfig::Publish(const net::ProxyConfigWithAnnotation& config,
    ConfigAvailability available) {
  if (available == CONFIG_PENDING) return;
  const auto value = available == CONFIG_VALID ? config :
      net::ProxyConfigWithAnnotation::CreateDirect();
  for (auto& client : clients_) client->OnProxyConfigUpdated(value);
  for (auto& observer : observers_) observer.OnProxyConfigChanged(value, available);
}
void ProfileProxyConfig::OnProxyConfigChanged(const net::ProxyConfigWithAnnotation& value,
    ConfigAvailability available) {
  if (!portal_route_ && mode_ == "system") Publish(value, available);
}
void ProfileProxyConfig::OnLazyPoll() { if (mode_ == "system") system_->OnLazyPoll(); }
bool ProfileProxyConfig::UsesPolling() { return mode_ == "system" && system_->UsesPolling(); }
}  // namespace pen
