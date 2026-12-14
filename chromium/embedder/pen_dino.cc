// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// DinoPage/pb-top
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include "pen_dino.h"
#include "pen_internal_scheme.h"
#include "base/strings/escape.h"
#include "base/strings/string_number_conversions.h"
#include "base/values.h"
#include "pen_browser/pen_dino_resources.h"
#include "ui/base/webui/web_ui_util.h"
#include <algorithm>

namespace pen {
std::string DinoPage(bool english,bool offline,int top,int side,std::string_view owner) {
  base::DictValue strings;
  const auto text=[&](const char* key,const char* zh,const char* en) {strings.Set(key,english?en:zh);};
  strings.Set("title",offline?(english?"No internet connection":"没有网络连接"):kDinoUrl);
  strings.Set("language",english?"en":"zh-CN");strings.Set("textdirection","ltr");
  strings.Set("fontfamily","'Noto Sans SC',sans-serif");strings.Set("fontsize","14px");
  strings.Set("heading",base::DictValue().Set("msg",offline?(english?"No internet connection":"没有网络连接"):""));
  strings.Set("iconClass","icon-offline");strings.Set("errorCode",offline?"ERR_INTERNET_DISCONNECTED":"");
  strings.Set("isOfflineError",offline);
  text("dinoGameInstructionsTouch","轻点开始","Tap to play");
  text("dinoGameInstructionsKeyboard","按空格键开始","Press Space to play");
  text("dinoGameInstructionsHybrid","轻点或按空格键开始","Tap or press Space to play");
  text("dinoGameA11yAriaLabel","小恐龙","Dinosaur game");
  text("dinoGameA11yAriaLabelTouch","小恐龙，轻点跳跃","Dinosaur game. Tap to jump");
  text("dinoGameA11yAriaLabelKeyboard","小恐龙，空格键跳跃，下键蹲下","Dinosaur game. Space to jump, Down to duck");
  text("dinoGameA11yAriaLabelHybrid","小恐龙，轻点或空格键跳跃","Dinosaur game. Tap or Space to jump");
  text("dinoGameA11yDescription","避开障碍物","Avoid the obstacles");
  text("dinoGameA11yGameOver","游戏结束，得分 $1","Game over. Score $1");
  text("dinoGameA11yHighScore","最高分 $1","High score $1");
  text("dinoGameA11yJump","跳跃","Jump");
  text("dinoGameA11yStartGame","游戏开始","Game started");
  text("dinoGameA11ySpeedToggle","慢速模式","Slower speed");
  std::string html(kDinoResource);
  if(html.empty())return "<!doctype html><meta charset=utf-8><title>Pb</title><p>Dino resources unavailable</p>";
  const auto head=html.find("</head>");
  if(head==std::string::npos)return {};
  // Only this packaged, script-enabled document receives the game policy.
  // Do not alter the script-disabled settings page or any website CSP.
  const auto head_start=html.find("<head>");
  if(head_start==std::string::npos)return {};
  html.insert(head_start+6,"<meta http-equiv=Content-Security-Policy content=\""+
      std::string(kDinoCsp)+"\">");
  const auto body=html.find("<body ");
  if(body==std::string::npos)return {};
  html.insert(body+6,"data-pen-owner=\""+base::EscapeForHTML(owner)+"\" ");
  html.insert(html.find("</head>"),"<style>body{--pb-top:"+base::NumberToString(std::clamp(top,0,4096))+
      "px;--pb-side:"+base::NumberToString(std::clamp(side,0,256))+"px}"
      ".offline .interstitial-wrapper{box-sizing:border-box;width:calc(100% - 2 * var(--pb-side));"
      "margin:0 auto;padding-top:calc(var(--pb-top) + 100px)}"
      ".offline .runner-container{top:var(--pb-top);max-width:100%}"
      ".arcade-mode .interstitial-wrapper{padding-top:var(--pb-top)}"
      ".arcade-mode .runner-container{top:var(--pb-top)}"+
      std::string(offline?"":"html,body{height:100%;margin:0;overflow:hidden}"
          "#main-content,#buttons{display:none}"
          ".offline .runner-container{width:100%;z-index:2}"
          ".offline .interstitial-wrapper{max-width:none;height:100vh;padding-top:var(--pb-top)}")+
      "@media(prefers-reduced-motion:reduce){.runner-container{transition:none!important}}"
      "</style>");
  return webui::GetLocalizedHtml(html,strings);
}
}  // namespace pen
