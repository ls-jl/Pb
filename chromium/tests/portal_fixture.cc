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
#include <map>
#include <memory>
#include <optional>
#include <string>
#include <utility>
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
template<class F,class T>auto BindOnce(F f,T* p,bool value){return [=]{(p->*f)(value);};}
}
namespace net {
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
  bool stopped_=false,enabled_=true;
  uint64_t epoch_=7;State state_=State::kChecking;GURL login_url_;
  unsigned changes=0,scheduled=0;
  struct {Portal* owner;Portal* GetWeakPtr(){return owner;}}weak_{this};
  struct {Portal* owner;template<class F>void Start(int,base::TimeDelta delay,F){assert(delay.seconds==30);++owner->scheduled;}}retry_{this};
  struct {Portal* owner;void Run(){++owner->changes;}}changed_{this};
  void Check(bool){}
  void Complete(uint64_t,const captive_portal::CaptivePortalDetector::Results&);
};
PRODUCTION_LOGIN_URL
PRODUCTION_COMPLETE
}
int main() {
  using namespace captive_portal;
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
