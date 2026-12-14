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
#include "pen_proxy_endpoint.h"
#include "pen_preferences.h"
#include "pen_strings.h"
#include <cassert>

int main() {
  using namespace pen;
  for (const auto* server : {"http://localhost:7890", "https://localhost:443",
      "socks5://localhost:1080", "http://127.0.0.1:8888", "http://127.255.0.1:80",
      "socks5://[::1]:1080", "https://[::ffff:127.0.0.1]:8443", "http://LOCALHOST.:80"}) {
    auto endpoint=ParseProxyEndpoint(server);
    assert(endpoint && endpoint->loopback);
    assert(ParseProxyEndpoint(endpoint->uri)->uri==endpoint->uri);
  }
  for (const auto* server : {"http://192.168.1.2:7890", "https://proxy.example:8443",
      "socks5://8.8.8.8:1080", "http://10.0.0.1", "http://172.16.1.2:3128",
      "http://[2001:db8::1]:8080", "http://localhost.example:80", "http://proxy:80"}) {
    auto endpoint=ParseProxyEndpoint(server);
    assert(endpoint && !endpoint->loopback);
    assert(endpoint->encrypted==(endpoint->uri.starts_with("https://")));
  }
  assert(ParseProxyEndpoint("HTTP://Proxy.Example")->uri=="http://proxy.example:80");
  assert(ParseProxyEndpoint("https://proxy.example")->uri=="https://proxy.example:443");
  assert(ParseProxyEndpoint("socks5://proxy.example")->uri=="socks5://proxy.example:1080");
  for (const auto* server : {"", "localhost:80", "socks://localhost:1080", "socks4://localhost:1080",
      "file://localhost:80", "direct://", "ftp://proxy:80", "http://host:0", "http://host:65536",
      "http://host:-1", "http://host:", "http://host:abc", "http://host:80/", "http://host:80/path",
      "http://host:80?x", "http://host:80#x", "http://user:secret@host:80", "http://@host:80",
      "http://host:80,direct://", "http://host:80;https=other:80", "http://host:80\r\nX:yes",
      " http://host:80", "http://host:80 ", "http://bad host:80", "http://host%2Eexample:80",
      "http://host\\path:80", "http://.host:80", "http://a..b:80", "http://-host:80",
      "http://host-:80", "http://127.1:80", "http://2130706433:80", "http://127.0.0.999:80"})
    assert(!ParseProxyEndpoint(server));
  assert(!ParseProxyEndpoint(std::string("http://host:80\0evil",19)));
  assert(!ParseProxyEndpoint("http://"+std::string(2048,'a')+":80"));
  assert(!ParseProxyEndpoint(std::string("http://\xff:80")));
  assert(Preference({},"proxy_mode")=="system");
  assert(Preference({},"proxy_server").empty());
  assert(ValidPreference("proxy_server",""));
  assert(ValidPreference("proxy_mode","direct"));
  assert(ValidPreference("proxy_mode","manual"));
  assert(!ValidPreference("proxy_mode","pac"));
  assert(!ValidPreference("proxy_server","http://a:80,direct://"));
  for (const char* key : {"proxy_mode","proxy_server"}) {
    PreferenceEffects effects;effects.Add(key,false);
    assert(effects.proxy && !effects.page && !effects.reload && !effects.global_ui);
    assert(effects.Take().proxy && !effects.proxy);
  }
  const auto plain=Localized("proxy_plain_warning",false);
  assert(plain.find(u"未加密")!=std::u16string::npos);
  const auto tls=Localized("proxy_tls_warning",false);
  assert(tls.find(u"已加密")!=std::u16string::npos && tls.find(u"未加密")==std::u16string::npos);
}
