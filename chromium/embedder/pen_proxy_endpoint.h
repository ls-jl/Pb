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
#ifndef PEN_BROWSER_PROXY_ENDPOINT_H_
#define PEN_BROWSER_PROXY_ENDPOINT_H_
#include <arpa/inet.h>
#ifdef PEN_CHROMIUM_SQLITE
#undef GLIB_VERSION_MAX_ALLOWED
#define GLIB_VERSION_MAX_ALLOWED GLIB_VERSION_2_66
#endif
#include <glib.h>
#include <algorithm>
#include <optional>
#include <string>
#include <string_view>

namespace pen {
struct ProxyEndpoint {
  std::string uri;
  bool loopback = false;
  bool encrypted = false;
};
// One endpoint, never a PAC URL, credentials, bypass rule or fallback list.
// GLib is already part of both the target and standalone preference tests.
inline std::optional<ProxyEndpoint> ParseProxyEndpoint(const std::string& text) {
  if (text.empty() || text.size() > 2048 ||
      !g_utf8_validate(text.data(), static_cast<gssize>(text.size()), nullptr) ||
      std::any_of(text.begin(), text.end(), [](unsigned char c) { return c <= 32 || c == 127; }))
    return std::nullopt;
  const auto split = text.find("://");
  if (split == std::string::npos) return std::nullopt;
  // Slashes are allowed only in the scheme separator.
  std::string authority = text.substr(split + 3);
  if (authority.empty() || authority.find_first_of("/\\@?#,;|%") != std::string::npos)
    return std::nullopt;
  GUri* parsed = g_uri_parse(text.c_str(), G_URI_FLAGS_NONE, nullptr);
  if (!parsed) return std::nullopt;
  const char* raw_scheme = g_uri_get_scheme(parsed);
  const char* raw_host = g_uri_get_host(parsed);
  std::string scheme = raw_scheme ? raw_scheme : "";
  std::transform(scheme.begin(), scheme.end(), scheme.begin(), g_ascii_tolower);
  std::string host = raw_host ? raw_host : "";
  int port = g_uri_get_port(parsed);
  const bool clean = !g_uri_get_userinfo(parsed) && !g_uri_get_query(parsed) &&
      !g_uri_get_fragment(parsed) && (!g_uri_get_path(parsed) || !*g_uri_get_path(parsed));
  g_uri_unref(parsed);
  if (!clean || host.empty() ||
      (scheme != "http" && scheme != "https" && scheme != "socks5"))
    return std::nullopt;
  if (port == -1) port = scheme == "http" ? 80 : scheme == "https" ? 443 : 1080;
  if (port < 1 || port > 65535 || authority.back() == ':') return std::nullopt;
  bool loopback = false;
  in_addr ipv4{};
  in6_addr ipv6{};
  const bool v6 = inet_pton(AF_INET6, host.c_str(), &ipv6) == 1;
  if (v6) {
    loopback = IN6_IS_ADDR_LOOPBACK(&ipv6) ||
        (IN6_IS_ADDR_V4MAPPED(&ipv6) && ipv6.s6_addr[12] == 127);
  } else if (inet_pton(AF_INET, host.c_str(), &ipv4) == 1) {
    loopback = (ntohl(ipv4.s_addr) >> 24) == 127;
  } else {
    gchar* ascii = g_hostname_to_ascii(host.c_str());
    if (!ascii) return std::nullopt;
    host = ascii;
    g_free(ascii);
    std::transform(host.begin(), host.end(), host.begin(), g_ascii_tolower);
    std::string_view domain(host);
    if (!domain.empty() && domain.back() == '.') domain.remove_suffix(1);
    if (domain.empty() || domain.size() > 253 ||
        domain.find_first_not_of("0123456789.") == std::string_view::npos)
      return std::nullopt;
    loopback = domain == "localhost";
    while (!domain.empty()) {
      const auto dot = domain.find('.');
      const auto label = domain.substr(0, dot);
      if (label.empty() || label.size() > 63 || label.front() == '-' || label.back() == '-' ||
          label.find_first_not_of("abcdefghijklmnopqrstuvwxyz0123456789-") != std::string_view::npos)
        return std::nullopt;
      if (dot == std::string_view::npos) break;
      domain.remove_prefix(dot + 1);
    }
  }
  return ProxyEndpoint{scheme + "://" + (v6 ? "[" + host + "]" : host) + ":" +
      std::to_string(port), loopback, scheme == "https"};
}
}  // namespace pen
#endif
