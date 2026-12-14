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
#include "base/functional/bind.h"
#include "content/public/browser/network_service_instance.h"
#include "net/proxy_resolution/proxy_config_with_annotation.h"
#include "net/traffic_annotation/network_traffic_annotation.h"
#include "services/cert_verifier/public/mojom/cert_verifier_service_factory.mojom.h"

namespace pen {
namespace {
constexpr auto kTraffic=net::DefineNetworkTrafficAnnotation("pb_captive_portal",R"(
semantics {sender:"Pb network login detection"
description:"Checks the device network for a sign-in page using Chromium's HTTP connectivity probe, separate from browser proxy and cookies."
trigger:"Browser startup, network changes, page failures, or user presses Check network."
data:"A fixed connectivity URL and generic user agent. No browsing URL, cookies or device identifiers."
destination:GOOGLE_OWNED_SERVICE}
policy {cookies_allowed:NO setting:"Settings > Network and proxy > Detect network login."
policy_exception_justification:"Standalone embedded browser."})");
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
  if(tracker_){tracker_->RemoveNetworkConnectionObserver(this);tracker_=nullptr;}
}
void Portal::SetEnabled(bool enabled) {
  if(stopped_ || enabled_==enabled)return;
  enabled_=enabled;++epoch_;ResetProbe();login_url_={};last_={};
  state_=enabled?State::kUnknown:State::kDisabled;
  if(enabled)retry_.Start(FROM_HERE,base::Seconds(2),base::BindOnce(&Portal::Check,weak_.GetWeakPtr(),false));
  changed_.Run();
}
void Portal::OnConnectionChanged(net::NetworkChangeNotifier::ConnectionType type) {
  if(!enabled_ || stopped_)return;
  ++epoch_;ResetProbe();last_={};login_url_={};
  state_=type==net::NetworkChangeNotifier::CONNECTION_NONE?State::kOffline:State::kUnknown;
  if(state_!=State::kOffline)retry_.Start(FROM_HERE,base::Seconds(1),base::BindOnce(&Portal::Check,weak_.GetWeakPtr(),false));
  changed_.Run();
}
void Portal::Check(bool manual) {
  if(!enabled_ || stopped_ || state_==State::kChecking)return;
  const auto now=base::TimeTicks::Now();
  if(!last_.is_null() && now-last_<(manual?base::Seconds(5):base::Seconds(30)))return;
  ResetProbe();last_=now;state_=State::kChecking;
  auto params=network::mojom::NetworkContextParams::New();
  params->user_agent="Pb-Network-Check";params->accept_language="";
  params->http_cache_enabled=false;params->enable_referrers=false;
  params->initial_proxy_config=net::ProxyConfigWithAnnotation::CreateDirect();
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
  if(stopped_ || !enabled_ || epoch!=epoch_ || state_!=State::kChecking)return;
  login_url_={};
  if(result.result==captive_portal::RESULT_INTERNET_CONNECTED)state_=State::kOnline;
  else if(result.result==captive_portal::RESULT_BEHIND_CAPTIVE_PORTAL && PortalLoginUrl(result.landing_url)) {
    state_=State::kLogin;login_url_=result.landing_url;
  } else state_=State::kUnknown;
  if(state_==State::kLogin)retry_.Start(FROM_HERE,base::Seconds(30),base::BindOnce(&Portal::Check,weak_.GetWeakPtr(),false));
  changed_.Run();
}
}  // namespace pen
