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
struct Observer final:net::ProxyConfigService::Observer {
  std::vector<std::string> updates;
  void OnProxyConfigChanged(const net::ProxyConfigWithAnnotation& c,
      net::ProxyConfigService::ConfigAvailability a)override {
    assert(a!=net::ProxyConfigService::CONFIG_PENDING);updates.push_back(c.config.rule);
  }
};
int main() {
  using namespace pen;
  using net::ProxyConfigService;
  using Params=network::mojom::NetworkContextParams;
  auto system=std::make_unique<net::SystemProxy>();auto* raw=system.get();
  ProfileProxyConfig config({},std::move(system));Observer observer;config.AddObserver(&observer);
  Params first;config.Bind(&first);assert(first.initial_proxy_config->config.rule=="direct");
  raw->Publish(ProxyConfigService::CONFIG_VALID);
  assert(first.proxy_config_client_receiver->updates.back()=="system-proxy");
  assert(observer.updates.back()=="system-proxy");
  config.OnLazyPoll();assert(raw->polls==1 && config.UsesPolling());
  Preferences prefs{{"proxy_mode","manual"},{"proxy_server","socks5://localhost:1080"}};
  config.SetPreferences(prefs);
  assert(first.proxy_config_client_receiver->updates.back()=="socks5://localhost:1080");
  const auto count=observer.updates.size();
  raw->Publish(ProxyConfigService::CONFIG_UNSET);
  config.OnLazyPoll();assert(raw->polls==1 && !config.UsesPolling());
  assert(observer.updates.size()==count);
  prefs["language"]="en-US";config.SetPreferences(prefs);assert(observer.updates.size()==count);
  // A new partition or NetworkService replacement gets the current policy.
  Params second;config.Bind(&second);
  assert(second.initial_proxy_config->config.rule=="socks5://localhost:1080");
  prefs["proxy_server"]="https://proxy.example:443";config.SetPreferences(prefs);
  assert(second.proxy_config_client_receiver->updates.back()=="https://proxy.example:443");
  assert(first.proxy_config_client_receiver->updates.back()=="https://proxy.example:443");
  // Invalid updates do not clear an active manual proxy or publish DIRECT.
  prefs["proxy_server"]="http://bad:0";config.SetPreferences(prefs);
  net::ProxyConfigWithAnnotation current;
  assert(config.GetLatestProxyConfig(&current)==ProxyConfigService::CONFIG_VALID);
  assert(current.config.rule=="https://proxy.example:443");
  // Profile/Guest owners do not share mutable routing state.
  ProfileProxyConfig other({});Params independent;other.Bind(&independent);
  assert(independent.initial_proxy_config->config.rule=="direct");
  prefs["proxy_mode"]="direct";config.SetPreferences(prefs);
  assert(second.proxy_config_client_receiver->updates.back()=="direct");
  prefs["proxy_mode"]="system";config.SetPreferences(prefs);
  assert(config.GetLatestProxyConfig(&current)==ProxyConfigService::CONFIG_UNSET);
  raw->Publish(ProxyConfigService::CONFIG_VALID);
  assert(second.proxy_config_client_receiver->updates.back()=="system-proxy");
  config.RemoveObserver(&observer);
  // Corrupt manual state blocks initial requests until corrected, not DIRECT.
  ProfileProxyConfig corrupt({{"proxy_mode","manual"},{"proxy_server",""}});
  Params blocked;corrupt.Bind(&blocked);assert(!blocked.initial_proxy_config);
  assert(corrupt.GetLatestProxyConfig(&current)==ProxyConfigService::CONFIG_PENDING);
  corrupt.SetPreferences({{"proxy_mode","direct"}});
  assert(blocked.proxy_config_client_receiver->updates.back()=="direct");
  auto pending=std::make_unique<net::SystemProxy>();pending->availability=ProxyConfigService::CONFIG_PENDING;
  ProfileProxyConfig initial({},std::move(pending));Params waiting;initial.Bind(&waiting);
  assert(!waiting.initial_proxy_config);
}
