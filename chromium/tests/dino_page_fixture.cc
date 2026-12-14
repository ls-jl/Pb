// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// main/DinoCsp
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
// Production page builder and renderer error selection, with resource/JSON
// boundary fixtures. Real upstream game resources may be supplied by argv.
#include "pen_dino.h"
#include "pen_internal_scheme.h"
#include <algorithm>
#include <cassert>
#include <fstream>
#include <map>
#include <optional>
#include <sstream>
#include <string>
#include <utility>
std::string kDinoResource="<!doctype html><html><head><title>$i18n{title}</title></head><body class='neterror'>fixture</body></html>";
namespace base {
std::string Quote(std::string_view value) {
  std::string out="\"";
  for(unsigned char c:value) {
    if(c=='"' || c=='\\'){out+='\\';out+=c;}
    else if(c<32){const char* h="0123456789abcdef";out+="\\u00";out+=h[c>>4];out+=h[c&15];}
    else out+=c;
  }
  return out+'"';
}
struct DictValue {
  std::map<std::string,std::string> json,plain;
  DictValue& Set(std::string key,const std::string& value){json[key]=Quote(value);plain[key]=value;return *this;}
  DictValue& Set(std::string key,const char* value){return Set(std::move(key),std::string(value));}
  DictValue& Set(std::string key,bool value){json[key]=value?"true":"false";return *this;}
  DictValue& Set(std::string key,const DictValue& value){json[key]=value.Serialize();return *this;}
  std::string Serialize()const {
    std::string result="{";
    for(const auto& [key,value]:json){if(result.size()>1)result+=',';result+=Quote(key)+':'+value;}
    return result+'}';
  }
};
template<class T>std::string NumberToString(T x){return std::to_string(x);}
std::string EscapeForHTML(std::string_view text) {
  std::string result;
  for(char c:text) {
    switch(c){case '<':result+="&lt;";break;case '>':result+="&gt;";break;case '&':result+="&amp;";break;
      case '"':result+="&quot;";break;case '\'':result+="&#39;";break;default:result+=c;}
  }
  return result;
}
struct CommandLine {
  static inline std::string language="zh-CN";
  static CommandLine* ForCurrentProcess(){static CommandLine c;return &c;}
  std::string GetSwitchValueASCII(const char* key){assert(std::string(key)=="lang");return language;}
};
}
namespace webui {
std::string GetLocalizedHtml(std::string_view input,const base::DictValue& data) {
  std::string out(input);
  for(const auto& [key,value]:data.plain) {
    const auto token="$i18n{"+key+"}";
    for(size_t pos=0;(pos=out.find(token,pos))!=std::string::npos;pos+=value.size())out.replace(pos,token.size(),value);
  }
  return out+"<script>var loadTimeDataRaw = "+data.Serialize()+";</script>";
}
}  // namespace webui
struct GURL {
  std::string url;explicit GURL(std::string text):url(std::move(text)){}
  bool SchemeIsHTTPOrHTTPS()const{return url.starts_with("http://") || url.starts_with("https://");}
};
namespace net {constexpr int ERR_INTERNET_DISCONNECTED=-106;}
namespace blink {
struct WebLocalFrame {WebLocalFrame* parent=nullptr;auto* Parent(){return parent;}};
struct WebURLError {
  int code;std::string address;
  int reason()const{return code;}const auto& url()const{return address;}
};
}
namespace content {
namespace mojom {using AlternativeErrorPageOverrideInfoPtr=std::nullptr_t;}
struct RenderFrame {blink::WebLocalFrame* frame;auto* GetWebFrame(){return frame;}};
}
namespace pen {
PRODUCTION_DINO_PAGE
struct RendererBoundary {
  virtual void PrepareErrorPage(content::RenderFrame*,const blink::WebURLError&,const std::string&,
      content::mojom::AlternativeErrorPageOverrideInfoPtr,std::string*)=0;
};
struct Renderer:RendererBoundary {PRODUCTION_ERROR_PAGE};
}
int main(int argc,char** argv) {
  if(argc>2) {
    std::ifstream file(argv[2]);std::stringstream data;data<<file.rdbuf();assert(!data.str().empty());
    kDinoResource=data.str();
  }
  const auto game=pen::DinoPage(false,false,48,14,"current-owner");
  assert(game.find("<title>pb://dino/</title>")!=std::string::npos);
  assert(game.find("data-pen-owner=\"current-owner\"")!=std::string::npos);
  assert(game.find("--pb-top:48px")!=std::string::npos && game.find("--pb-side:14px")!=std::string::npos);
  assert(game.find(pen::kDinoCsp)!=std::string::npos);
  assert(game.find("\"isOfflineError\":false")!=std::string::npos);
  assert(game.find("html,body{height:100%;margin:0;overflow:hidden}")!=std::string::npos);
  assert(game.find("#main-content,#buttons{display:none}")!=std::string::npos);
  assert(game.find(".offline .runner-container{width:100%;z-index:2}")!=std::string::npos);
  assert(std::string(pen::kDinoCsp).starts_with("default-src 'none';"));
  assert(std::string(pen::kDinoCsp).find("'unsafe-eval'")==std::string::npos);
  const auto escaped=pen::DinoPage(true,false,5000,-2,"\"<other>");
  assert(escaped.find("--pb-top:4096px;--pb-side:0px")!=std::string::npos);
  assert(escaped.find("data-pen-owner=\"&quot;&lt;other&gt;\"")!=std::string::npos);
  pen::Renderer renderer;blink::WebLocalFrame root,child{&root};content::RenderFrame main{&root},sub{&child};
  std::string html="unchanged";
  for(int error:{-2,-3,-105,-200,-202}) {
    renderer.PrepareErrorPage(&main,{error,"https://example.invalid/"},"GET",nullptr,&html);assert(html=="unchanged");
  }
  renderer.PrepareErrorPage(&sub,{-106,"https://example.invalid/"},"GET",nullptr,&html);assert(html=="unchanged");
  renderer.PrepareErrorPage(&main,{-106,"file:///page"},"GET",nullptr,&html);assert(html=="unchanged");
  renderer.PrepareErrorPage(&main,{-106,"https://example.invalid/"},"GET",nullptr,&html);
  assert(html.find("ERR_INTERNET_DISCONNECTED")!=std::string::npos);
  assert(html.find("\"isOfflineError\":true")!=std::string::npos);
  assert(html.find("html,body{height:100%;margin:0;overflow:hidden}")==std::string::npos);
  assert(html.find("#main-content,#buttons{display:none}")==std::string::npos);
  assert(html.find(".offline .runner-container{width:100%;z-index:2}")==std::string::npos);
  if(argc>1) {
    std::ofstream(std::string(argv[1])+"/dino.html")<<game;
    std::ofstream(std::string(argv[1])+"/offline.html")<<html;
  }
}
