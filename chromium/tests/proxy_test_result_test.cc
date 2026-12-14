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
// Execute production completion/cleanup. JSON parsing and network IPC are
// boundary fixtures; IP validation uses the host's real inet_pton.
#include <arpa/inet.h>
#include <cassert>
#include <functional>
#include <memory>
#include <optional>
#include <string>
namespace net {
enum { OK=0,ERR_FAILED=-2,ERR_TIMED_OUT=-7,ERR_PROXY_CONNECTION_FAILED=-130,
       ERR_HTTP_RESPONSE_CODE_FAILURE=-379,ERR_INVALID_RESPONSE=-320 };
struct IPAddress {
  std::string value;
  bool AssignFromIPLiteral(const std::string& text) {
    in6_addr bytes;
    if(inet_pton(AF_INET,text.c_str(),&bytes)!=1 && inet_pton(AF_INET6,text.c_str(),&bytes)!=1)return false;
    value=text;return true;
  }
  std::string ToString()const{return value;}
};
}
namespace base {
constexpr int JSON_PARSE_RFC=0;
struct Dict {
  std::optional<std::string> ip;
  const std::string* FindString(const char* key)const {assert(std::string(key)=="ip");return ip?&*ip:nullptr;}
};
struct JSONReader {
  static inline std::optional<Dict> next;
  static std::optional<Dict> ReadDict(const std::string&,int options) {assert(options==JSON_PARSE_RFC);return next;}
};
}
namespace pen {
struct Headers {int status=200;int response_code()const{return status;}};
struct Chain {bool valid=true,direct=false;bool IsValid()const{return valid;}bool is_direct()const{return direct;}};
struct Head {std::unique_ptr<Headers> headers=std::make_unique<Headers>();Chain proxy_chain;};
struct Loader {
  int error=net::OK;Head head;bool response=true;
  int NetError()const{return error;}const Head* ResponseInfo()const{return response?&head:nullptr;}
};
struct Cleanup {unsigned resets=0;void reset(){++resets;}};
struct Closure {
  std::function<void()> fn;
  explicit operator bool()const{return bool(fn);}
  void Run(){fn();}
};
struct ProxyTest {
  enum class Phase {kResolving,kConnecting,kFetching,kDone};
  struct {Phase phase=Phase::kFetching;bool reachable=true;int error=0,http_status=0;std::string ip;}result_;
  struct {bool stopped=false;void Stop(){stopped=true;}}timeout_;
  struct {bool invalidated=false;void InvalidateWeakPtrs(){invalidated=true;}}weak_;
  std::unique_ptr<Loader> loader_=std::make_unique<Loader>();
  Cleanup resolver_,socket_,factory_,context_;
  unsigned replies=0;Closure changed_{[this]{++replies;}};
  void Downloaded(std::optional<std::string>);
  void Finish(int);
};
PRODUCTION_DOWNLOADED
PRODUCTION_FINISH
}
int main() {
  using pen::ProxyTest;using Phase=ProxyTest::Phase;
  for(const auto& ip:{"203.0.113.8","2001:db8::8"}) {
    base::JSONReader::next=base::Dict{ip};ProxyTest test;
    test.Downloaded("ipinfo fixture body");
    assert(test.result_.phase==Phase::kDone && test.result_.error==net::OK && test.result_.ip==ip);
    assert(test.replies==1 && !test.loader_ && test.context_.resets==1 && test.socket_.resets==1 &&
           test.factory_.resets==1 && test.resolver_.resets==1 && test.timeout_.stopped && test.weak_.invalidated);
    test.Finish(net::ERR_FAILED);assert(test.replies==1 && test.result_.error==net::OK);
  }
  for(int failure=0;failure<9;++failure) {
    ProxyTest test;base::JSONReader::next=base::Dict{"203.0.113.8"};
    if(failure==0)test.loader_->error=net::ERR_PROXY_CONNECTION_FAILED;
    if(failure==1)test.loader_->head.proxy_chain.direct=true;
    if(failure==2)test.loader_->head.proxy_chain.valid=false;
    if(failure==3)test.loader_->head.headers->status=429;
    if(failure==4)test.loader_->head.headers.reset();
    if(failure==5)test.loader_->response=false;
    if(failure==6)base::JSONReader::next.reset();
    if(failure==7)base::JSONReader::next=base::Dict{std::nullopt};
    if(failure==8)base::JSONReader::next=base::Dict{"<script>not an IP</script>"};
    test.Downloaded("fixture");assert(test.result_.error!=net::OK && test.result_.ip.empty() && test.replies==1);
  }
  ProxyTest timeout;timeout.result_.phase=Phase::kConnecting;timeout.result_.reachable=false;
  timeout.Finish(net::ERR_TIMED_OUT);
  assert(!timeout.result_.reachable && timeout.result_.error==net::ERR_TIMED_OUT && timeout.replies==1);
}
