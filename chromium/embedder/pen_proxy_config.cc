// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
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
net::ProxyConfigService::ConfigAvailability ProfileProxyConfig::GetLatestProxyConfig(
    net::ProxyConfigWithAnnotation* result) {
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
  if (mode_ == "system") Publish(value, available);
}
void ProfileProxyConfig::OnLazyPoll() { if (mode_ == "system") system_->OnLazyPoll(); }
bool ProfileProxyConfig::UsesPolling() { return mode_ == "system" && system_->UsesPolling(); }
}  // namespace pen
