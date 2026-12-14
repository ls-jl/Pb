// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// PortalLoginUrl, Portal::Complete
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include "pen_portal.h"
#include "pen_proxy_endpoint.h"
#include "base/functional/bind.h"
#include "base/task/sequenced_task_runner.h"
#include "net/base/proxy_string_util.h"
#include "net/proxy_resolution/proxy_info.h"
#include "content/public/browser/network_service_instance.h"
#include "net/proxy_resolution/proxy_config_with_annotation.h"
#include "net/traffic_annotation/network_traffic_annotation.h"
#include "services/cert_verifier/public/mojom/cert_verifier_service_factory.mojom.h"

namespace pen {
namespace {
constexpr auto kTraffic=net::DefineNetworkTrafficAnnotation("pb_captive_portal",R"(
semantics {sender:"Pb network login detection"
description:"Checks for a sign-in page using a cookie-free HTTP probe on the selected network login route."
trigger:"Browser startup, network changes, page failures, or user presses Check network."
data:"A fixed connectivity URL and generic user agent. No browsing URL, cookies or device identifiers."
destination:GOOGLE_OWNED_SERVICE}
policy {cookies_allowed:NO setting:"Settings > Network and proxy > Detect network login."
policy_exception_justification:"Standalone embedded browser."})");
bool FixedPortalProxy(const std::string& endpoint, net::ProxyConfigWithAnnotation* result) {
  const auto proxy=net::ProxyUriToProxyServer(endpoint,net::ProxyServer::SCHEME_HTTP);
  if(!proxy.is_valid())return false;
  net::ProxyConfig config;
  auto& rules=config.proxy_rules();
  rules.type=net::ProxyConfig::ProxyRules::Type::PROXY_LIST;
  rules.single_proxies.SetSingleProxyServer(proxy);
  // Even redirects to local addresses must stay on the selected proxy.
  rules.bypass_rules.AddRulesToSubtractImplicit();
  *result=net::ProxyConfigWithAnnotation(config,kTraffic);
  return true;
}
}
bool PortalLoginUrl(const GURL& url) {
  return url.is_valid() && url.SchemeIsHTTPOrHTTPS() && !url.has_username() && !url.has_password() &&
      url.spec().size()<=4096;
}
Portal::Portal(base::RepeatingClosure changed):changed_(std::move(changed)) {
  tracker_=content::GetNetworkConnectionTracker();
  tracker_->AddNetworkConnectionObserver(this);
}
Portal::~Portal(){Stop();}
void Portal::ResetProbe() {
  weak_.InvalidateWeakPtrs();retry_.Stop();
  if(detector_)detector_->Cancel();
  detector_.reset();factory_.reset();context_.reset();
}
void Portal::Stop() {
  stopped_=true;enabled_=false;++epoch_;ResetProbe();
  route_.valid=false;
  route_.invalidated.Notify();
  if(proxy_)proxy_->RemoveObserver(this);
  if(system_)system_->RemoveObserver(this);
  proxy_.reset();system_.reset();
  if(tracker_){tracker_->RemoveNetworkConnectionObserver(this);tracker_=nullptr;}
}
void Portal::Suspend() {
  if(stopped_ || suspended_)return;
  suspended_=true;
  Invalidate(false);
}
void Portal::Configure(bool enabled, bool paused, const Preferences& prefs,
                       std::shared_ptr<net::ProxyConfigService> proxy) {
  if(stopped_)return;
  const auto policy=Preference(prefs,"captive_portal_proxy");
  const auto mode=Preference(prefs,"proxy_mode");
  const auto server=Preference(prefs,"proxy_server");
  if(!suspended_ && enabled_==enabled && paused_==paused && policy_==policy && mode_==mode &&
     server_==server && proxy_==proxy)return;
  suspended_=false;
  if(proxy_!=proxy) {
    if(proxy_)proxy_->RemoveObserver(this);
    proxy_=std::move(proxy);
    if(proxy_)proxy_->AddObserver(this);
  }
  // A profile forced to DIRECT masks changes to the OS proxy.
  if(mode=="direct" && !system_) {
    system_=net::ProxyConfigService::CreateSystemProxyConfigService(
        base::SequencedTaskRunner::GetCurrentDefault());
    if(system_)system_->AddObserver(this);
  } else if(mode!="direct" && system_) {
    system_->RemoveObserver(this);
    system_.reset();
  }
  enabled_=enabled;paused_=paused;policy_=policy;mode_=mode;server_=server;
  Invalidate(false);
}
void Portal::OnProxyConfigChanged(const net::ProxyConfigWithAnnotation&,
                                 net::ProxyConfigService::ConfigAvailability) {
  if(!stopped_)Invalidate(false);
}
void Portal::OnConnectionChanged(net::NetworkChangeNotifier::ConnectionType type) {
  if(!stopped_)Invalidate(type==net::NetworkChangeNotifier::CONNECTION_NONE);
}
void Portal::Invalidate(bool offline) {
  ++epoch_;ResetProbe();last_={};login_url_={};route_.one_shot=false;
  route_.valid=false;
  route_.invalidated.Notify();
  route_.endpoint.clear();
  route_.config={};
  state_=State::kDisabled;
  if(CheckRoute(false,false)) {
    state_=offline?State::kOffline:State::kUnknown;
    if(!offline)retry_.Start(FROM_HERE,base::Seconds(2),
        base::BindOnce(&Portal::Check,weak_.GetWeakPtr(),false,false));
  }
  changed_.Run();
}
// Empty means definitively direct. An unresolved or unsupported proxy is
// distinct from direct, even when its rules bypass the connectivity URL.
std::optional<std::string> Portal::ResolveEndpoint() const {
  using Service=net::ProxyConfigService;
  auto* service=mode_=="direct"?system_.get():proxy_.get();
  if(!service)return std::nullopt;
  net::ProxyConfigWithAnnotation value;
  const auto availability=service->GetLatestProxyConfig(&value);
  if(availability==Service::CONFIG_PENDING)return std::nullopt;
  const auto& config=value.value();
  if(availability==Service::CONFIG_VALID &&
     (config.HasAutomaticSettings() || !config.proxy_override_rules().empty()))return std::nullopt;
  if(availability==Service::CONFIG_UNSET || config.proxy_rules().empty()) {
    if(mode_=="manual")return std::nullopt;
    return std::string();
  }
  net::ProxyInfo info;
  config.proxy_rules().Apply(GURL(captive_portal::CaptivePortalDetector::GetDefaultUrl()),&info);
  if(info.is_empty() || !info.proxy_chain().is_single_proxy())return std::nullopt;
  const auto& server=info.proxy_chain().First();
  auto uri=net::ProxyServerToProxyUri(server);
  if(server.is_http())uri="http://"+uri;
  const auto endpoint=ParseProxyEndpoint(uri);
  if(!endpoint)return std::nullopt;
  if(mode_=="manual") {
    const auto expected=ParseProxyEndpoint(server_);
    if(!expected || expected->uri!=endpoint->uri)return std::nullopt;
  }
  return endpoint->uri;
}
bool Portal::AllowsNativeAuto() const {
  if(stopped_ || suspended_ || mode_=="manual")return false;
  const auto endpoint=ResolveEndpoint();
  return endpoint && endpoint->empty();
}
bool Portal::NeedsDirectConfirmation() const {
  if(stopped_ || suspended_)return false;
  if(policy_=="proxy")return (!enabled_ || paused_) && AllowsNativeAuto();
  return !enabled_ || paused_ || (policy_!="bypass" && !AllowsNativeAuto());
}
std::optional<std::string> Portal::CheckRoute(bool manual, bool confirmed_direct) const {
  if(stopped_ || suspended_ || ((!enabled_ || paused_) && !manual))return std::nullopt;
  if(policy_=="proxy") {
    auto endpoint=ResolveEndpoint();
    if(!endpoint || ((!enabled_ || paused_) && endpoint->empty() && !confirmed_direct))
      return std::nullopt;
    return endpoint;
  }
  if(NeedsDirectConfirmation() && (!manual || !confirmed_direct))return std::nullopt;
  return std::string();
}
void Portal::Check(bool manual, bool confirmed_direct) {
  if(state_==State::kChecking)return;
  const auto endpoint=CheckRoute(manual,confirmed_direct);
  if(!endpoint)return;
  const auto now=base::TimeTicks::Now();
  if(!last_.is_null() && now-last_<(manual?base::Seconds(5):base::Seconds(30)))return;
  net::ProxyConfigWithAnnotation config;
  if(endpoint->empty())config=net::ProxyConfigWithAnnotation::CreateDirect();
  else if(!FixedPortalProxy(*endpoint,&config))return;
  if(route_.one_shot) {
    ++epoch_;route_.valid=false;route_.invalidated.Notify();
  }
  ResetProbe();last_=now;state_=State::kChecking;login_url_={};
  route_.one_shot=!enabled_ || paused_ || NeedsDirectConfirmation();
  route_.valid=false;
  route_.endpoint=*endpoint;
  route_.config=config;
  auto params=network::mojom::NetworkContextParams::New();
  params->user_agent="Pb-Network-Check";params->accept_language="";
  params->http_cache_enabled=false;params->enable_referrers=false;
  params->initial_proxy_config=config;
  params->cert_verifier_params=content::GetCertVerifierParams(cert_verifier::mojom::CertVerifierCreationParams::New());
  content::CreateNetworkContextInNetworkService(context_.BindNewPipeAndPassReceiver(),std::move(params));
  auto spec=network::mojom::URLLoaderFactoryParams::New();
  spec->process_id=network::OriginatingProcessId::browser();spec->is_trusted=true;
  spec->automatically_assign_isolation_info=true;spec->is_orb_enabled=false;
  context_->CreateURLLoaderFactory(factory_.BindNewPipeAndPassReceiver(),std::move(spec));
  detector_=std::make_unique<captive_portal::CaptivePortalDetector>(factory_.get());
  detector_->DetectCaptivePortal(GURL(captive_portal::CaptivePortalDetector::GetDefaultUrl()),
      base::BindOnce(&Portal::Complete,weak_.GetWeakPtr(),epoch_),kTraffic);
  changed_.Run();
}
void Portal::Complete(uint64_t epoch,const captive_portal::CaptivePortalDetector::Results& result) {
  if(stopped_ || (!enabled_ && !route_.one_shot) || epoch!=epoch_ || state_!=State::kChecking)return;
  login_url_={};
  if(result.result==captive_portal::RESULT_INTERNET_CONNECTED)state_=State::kOnline;
  else if(result.result==captive_portal::RESULT_BEHIND_CAPTIVE_PORTAL && PortalLoginUrl(result.landing_url)) {
    state_=State::kLogin;login_url_=result.landing_url;
  } else state_=State::kUnknown;
  if(state_==State::kLogin) {
    route_.valid=true;
    if(route_.one_shot)retry_.Start(FROM_HERE,base::Minutes(5),
        base::BindOnce(&Portal::Invalidate,weak_.GetWeakPtr(),false));
    else retry_.Start(FROM_HERE,base::Seconds(30),
        base::BindOnce(&Portal::Check,weak_.GetWeakPtr(),false,false));
  }
  changed_.Run();
}
}  // namespace pen
