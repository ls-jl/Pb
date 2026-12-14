// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// main/kLogin
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
// Execute Chromium's classifier and Pb's completion policy. Transport, clock,
// retry-header parsing and GURL construction are explicit boundary fixtures.
#include <cassert>
#include <functional>
#include <iostream>
#include <map>
#include <memory>
#include <optional>
#include <string>
#include <utility>
#include "pen_proxy_endpoint.h"
struct Log {template<class T>Log& operator<<(const T&){return *this;}};
#define VLOG(level) Log()
#define FROM_HERE 0
struct GURL {
  std::string value;
  GURL()=default;GURL(const char* text):value(text){}explicit GURL(std::string text):value(std::move(text)){}
  bool is_valid()const{return !value.empty();}
  bool SchemeIsHTTPOrHTTPS()const{return value.starts_with("http://")||value.starts_with("https://");}
  bool has_username()const{return value.find('@')!=std::string::npos;}
  bool has_password()const{return has_username();}
  const std::string& spec()const{return value;}
};
namespace base {
struct Time {};
struct TimeDelta {int seconds=0;};
TimeDelta Seconds(int value){return {value};}
TimeDelta Minutes(int value){return Seconds(value*60);}
template<class F,class T>auto BindOnce(F f,T* p,bool a){return [=]{(p->*f)(a);};}
template<class F,class T>auto BindOnce(F f,T* p,bool a,bool b){return [=]{(p->*f)(a,b);};}
}
namespace net {
struct ProxyServer {
  std::string uri;
  bool is_http()const{return uri.find("://")==std::string::npos;}
};
std::string ProxyServerToProxyUri(const ProxyServer& server){return server.uri;}
struct ProxyInfo {
  ProxyServer server;
  bool is_empty()const{return server.uri.empty();}
  const ProxyInfo& proxy_chain()const{return *this;}
  bool is_single_proxy()const{return server.uri!="direct://";}
  const ProxyServer& First()const{return server;}
};
struct ProxyConfigWithAnnotation {
  bool automatic=false,overrides=false;
  std::string uri;
  const auto& value()const{return *this;}
  bool HasAutomaticSettings()const{return automatic;}
  std::string proxy_override_rules()const{return overrides?"override":"";}
  const auto& proxy_rules()const{return *this;}
  bool empty()const{return uri.empty();}
  void Apply(const GURL& url,ProxyInfo* result)const{
    assert(url.spec()=="http://probe.test");result->server.uri=uri;
  }
};
struct ProxyConfigService {
  enum ConfigAvailability {CONFIG_PENDING,CONFIG_VALID,CONFIG_UNSET};
  ConfigAvailability status=CONFIG_VALID;
  ProxyConfigWithAnnotation config;
  ConfigAvailability GetLatestProxyConfig(ProxyConfigWithAnnotation* result){
    if(status==CONFIG_VALID)*result=config;
    return status;
  }
};
constexpr int OK=0;
struct HttpResponseHeaders {
  std::string retry;
  bool EnumerateHeader(void*,const char*,std::string* output){if(retry.empty())return false;*output=retry;return true;}
};
struct HttpUtil {
  static bool ParseRetryAfterHeader(const std::string& text,base::Time,base::TimeDelta* out){
    if(text=="5"){out->seconds=5;return true;}return false;
  }
};
}
namespace captive_portal {
enum CaptivePortalResult {RESULT_NO_RESPONSE,RESULT_INTERNET_CONNECTED,RESULT_BEHIND_CAPTIVE_PORTAL};
struct CaptivePortalDetector {
  static const char* GetDefaultUrl(){return "http://probe.test";}
  struct Results {CaptivePortalResult result=RESULT_NO_RESPONSE;int response_code=0;
    base::TimeDelta retry_after_delta;GURL landing_url;std::optional<size_t> content_length;};
  base::Time GetCurrentTime()const{return {};}
  void GetCaptivePortalResultFromResponse(int,int,std::optional<size_t>,const GURL&,net::HttpResponseHeaders*,Results*)const;
};
PRODUCTION_CLASSIFIER
}
namespace pen {
struct Portal {
  enum class State {kUnknown,kChecking,kOnline,kLogin,kOffline,kDisabled};
  bool stopped_=false,enabled_=true,paused_=false,suspended_=false;
  std::string mode_="system",policy_="off",server_;
  std::shared_ptr<net::ProxyConfigService> proxy_=std::make_shared<net::ProxyConfigService>();
  std::unique_ptr<net::ProxyConfigService> system_;
  std::optional<std::string> ResolveEndpoint()const;
  std::optional<std::string> CheckRoute(bool,bool)const;
  bool NeedsDirectConfirmation()const;
  bool AllowsNativeAuto()const;
  uint64_t epoch_=7;State state_=State::kChecking;GURL login_url_;
  unsigned changes=0,scheduled=0;
  struct {Portal* owner;Portal* GetWeakPtr(){return owner;}}weak_{this};
  std::function<void()> expiry;
  struct {Portal* owner;template<class F>void Start(int,base::TimeDelta delay,F f){
    if(delay.seconds==300){owner->expiry=f;return;}
    assert(delay.seconds==30 || delay.seconds==2);++owner->scheduled;
  }}retry_{this};
  struct {Portal* owner;void Run(){++owner->changes;}}changed_{this};
  void Check(bool,bool){}
  int last_=0,resets=0;
  struct {
    std::string endpoint;
    net::ProxyConfigWithAnnotation config;
    bool valid=false;
    bool one_shot=false;
    struct {int count=0;void Notify(){++count;}}invalidated;
  }route_;
  void ResetProbe(){++resets;scheduled=0;}
  void Invalidate(bool);
  void Suspend();
  void OnProxyConfigChanged(const net::ProxyConfigWithAnnotation&,net::ProxyConfigService::ConfigAvailability);
  void Complete(uint64_t,const captive_portal::CaptivePortalDetector::Results&);
};
PRODUCTION_LOGIN_URL
PRODUCTION_ROUTING
PRODUCTION_COMPLETE
}
// Emit actual policy results, never network requests. Python owns the sockets.
void LoopbackRoutes(char** endpoints) {
  pen::Portal p;
  auto emit=[&](const char* name,bool manual=false,bool confirmed=false) {
    const auto route=p.CheckRoute(manual,confirmed);
    std::cout<<name<<' '<<(!route?"blocked":route->empty()?"direct":*route)<<'\n';
  };
  emit("direct");
  p.proxy_->config.uri=std::string(endpoints[0]).substr(7); // Chromium omits http://
  emit("off");
  emit("unconfirmed",true);
  emit("confirmed",true,true);
  p.policy_="bypass";
  emit("bypass");
  p.policy_="proxy";
  emit("http");
  p.mode_="manual";
  p.server_=p.proxy_->config.uri=endpoints[1];
  emit("https");
  p.paused_=true;
  p.server_=p.proxy_->config.uri=endpoints[2];
  emit("paused");
  emit("socks5",true,true);
  p.proxy_->status=net::ProxyConfigService::CONFIG_PENDING;
  emit("pending",true,true);
}
int main(int argc,char** argv) {
  if(argc!=1) {
    assert(argc==5 && std::string(argv[1])=="--loopback");
    LoopbackRoutes(argv+2);
  }
  using namespace captive_portal;
  {
    using Service=net::ProxyConfigService;
    pen::Portal p;
    auto& service=*p.proxy_;
    assert(p.AllowsNativeAuto() && p.CheckRoute(false,false)=="");
    service.status=Service::CONFIG_UNSET;
    assert(p.AllowsNativeAuto());
    service.status=Service::CONFIG_PENDING;
    assert(!p.AllowsNativeAuto() && !p.CheckRoute(false,false));
    service.status=Service::CONFIG_VALID;
    service.config.automatic=true;
    assert(!p.AllowsNativeAuto() && p.NeedsDirectConfirmation());
    p.policy_="proxy";
    assert(!p.CheckRoute(true,true));
    service.config.automatic=false;
    service.config.overrides=true;
    assert(!p.AllowsNativeAuto() && !p.CheckRoute(false,false));
    service.config.overrides=false;
    assert(p.CheckRoute(false,false)=="");
    service.status=Service::CONFIG_UNSET;
    assert(p.CheckRoute(false,false)=="");
    service.status=Service::CONFIG_VALID;
    service.config.uri="direct://";
    assert(!p.AllowsNativeAuto() && !p.CheckRoute(true,true));
    service.config.uri="proxy.test:8080";
    assert(p.CheckRoute(false,false)=="http://proxy.test:8080");
    p.policy_="off";
    assert(!p.CheckRoute(false,true) && !p.CheckRoute(true,false) && p.CheckRoute(true,true)=="");
    p.policy_="bypass";
    assert(p.CheckRoute(false,false)=="");
    p.mode_="manual";p.policy_="proxy";p.server_="socks5://proxy.test";
    assert(!p.CheckRoute(true,false));
    service.config.uri="socks5://proxy.test:1080";
    assert(p.CheckRoute(true,false)==service.config.uri);
    p.paused_=true;
    assert(!p.NeedsDirectConfirmation() && !p.CheckRoute(false,false));
    assert(p.CheckRoute(true,false)==service.config.uri && p.CheckRoute(true,true)==service.config.uri);
    p.paused_=false;
    service.config.uri.clear();
    assert(!p.AllowsNativeAuto() && !p.CheckRoute(true,true));
    p.mode_="direct";p.system_=std::make_unique<Service>();
    p.enabled_=false;
    assert(p.AllowsNativeAuto() && p.NeedsDirectConfirmation());
    p.system_->config.automatic=true;
    p.route_.endpoint=p.route_.config.uri="http://old.test:80";p.login_url_=GURL("http://old.test");
    p.OnProxyConfigChanged({},Service::CONFIG_VALID);
    assert(!p.AllowsNativeAuto() && p.changes==1 && p.resets==1 && p.epoch_==8);
    assert(p.route_.invalidated.count==1 && p.route_.config.uri.empty() && p.route_.endpoint.empty());
    assert(!p.login_url_.is_valid());
    assert(!p.CheckRoute(true,true));
    p.system_->config.automatic=false;
    assert(!p.scheduled && !p.CheckRoute(true,false) && p.CheckRoute(true,true)=="");
    p.enabled_=true;p.paused_=true;
    assert(!p.CheckRoute(false,true) && !p.CheckRoute(true,false) && p.CheckRoute(true,true)=="");
    p.Suspend();
    assert(!p.CheckRoute(true,true) && !p.AllowsNativeAuto());
    p.stopped_=true;
    assert(!p.CheckRoute(true,true));
  }
#ifdef PEN_TEST_UPSTREAM_CLASSIFIER
  CaptivePortalDetector core;net::HttpResponseHeaders headers;
  auto classify=[&](int error,int code,std::optional<size_t> bytes,const GURL& url=GURL("http://portal.test/login")) {
    CaptivePortalDetector::Results result;
    core.GetCaptivePortalResultFromResponse(error,code,bytes,url,&headers,&result);return result;
  };
  assert(classify(0,204,0).result==RESULT_INTERNET_CONNECTED);
  assert(classify(0,200,0).result==RESULT_INTERNET_CONNECTED);
  assert(classify(0,200,1).result==RESULT_INTERNET_CONNECTED);
  assert(classify(0,200,64).result==RESULT_BEHIND_CAPTIVE_PORTAL);
  assert(classify(0,302,24).result==RESULT_BEHIND_CAPTIVE_PORTAL);
  assert(classify(0,511,64).result==RESULT_BEHIND_CAPTIVE_PORTAL);
  for(int code:{0,401,403,407,429,500,503})assert(classify(0,code,64).result==RESULT_NO_RESPONSE);
  assert(classify(-7,200,64).result==RESULT_NO_RESPONSE);
  headers.retry="5";assert(classify(0,503,64).retry_after_delta.seconds==5);
  headers.retry="invalid";assert(classify(0,503,64).retry_after_delta.seconds==0);
#endif
  auto outcome=[](CaptivePortalResult kind,const GURL& url=GURL("http://portal.test/login")) {
    CaptivePortalDetector::Results result;result.result=kind;result.landing_url=url;return result;
  };
  {
    pen::Portal p;p.Complete(7,outcome(RESULT_INTERNET_CONNECTED));
    assert(p.state_==pen::Portal::State::kOnline && p.changes==1 && p.login_url_.spec().empty());
  }
  {
    pen::Portal p;p.Complete(7,outcome(RESULT_BEHIND_CAPTIVE_PORTAL));
    assert(p.state_==pen::Portal::State::kLogin && p.changes==1 && p.scheduled==1);
  }
  {
    pen::Portal p;p.enabled_=false;p.route_.one_shot=true;
    p.Complete(7,outcome(RESULT_BEHIND_CAPTIVE_PORTAL));
    assert(p.state_==pen::Portal::State::kLogin && !p.scheduled);
    assert(p.route_.valid && p.expiry);p.expiry();
    assert(!p.route_.valid && !p.login_url_.is_valid() && !p.scheduled);
  }
  for(const char* url:{"file:///etc/passwd","ftp://portal.test/login","http://user:pass@portal.test/"}) {
    pen::Portal p;p.Complete(7,outcome(RESULT_BEHIND_CAPTIVE_PORTAL,GURL(url)));
    assert(p.state_==pen::Portal::State::kUnknown && !p.scheduled && p.login_url_.spec().empty());
  }
  for(int stale=0;stale<4;++stale) {
    pen::Portal p;
    if(stale==0)p.stopped_=true;
    if(stale==1)p.enabled_=false;
    if(stale==2)++p.epoch_;
    if(stale==3)p.state_=pen::Portal::State::kOnline;
    p.Complete(7,outcome(RESULT_BEHIND_CAPTIVE_PORTAL));assert(!p.changes && !p.scheduled && p.login_url_.spec().empty());
  }
}
