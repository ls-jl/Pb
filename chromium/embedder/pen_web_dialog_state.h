// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#ifndef PEN_BROWSER_WEB_DIALOG_STATE_H_
#define PEN_BROWSER_WEB_DIALOG_STATE_H_
#include <algorithm>
#include <cstdint>
#include <string>
#include <utility>
#include "pen_ui_geometry.h"

namespace pen {
struct WebDialogGeometry {
  UiRect card, title, origin, message, prompt, accept, cancel;
};
inline WebDialogGeometry WebDialogBounds(int width,int height,bool prompt,bool cancel) {
  int w=std::min(480,std::max(0,width-16)),h=std::min(prompt?240:204,std::max(0,height-16));
  int x=(width-w)/2,y=(height-h)/2;
  bool compact=height<256;
  int control=compact?36:44,header=compact?48:60;
  int buttons=y+h-8-control,edit=buttons-8-control;
  int body_end=(prompt?edit:buttons)-8;
  int half=(w-32)/2;
  return {{x,y,w,h},{x+12,y+8,w-24,compact?20:24},
    {x+12,y+(compact?28:32),w-24,compact?16:20},
    {x+12,y+header,w-24,std::max(0,body_end-y-header)},
    {x+12,edit,w-24,control},
    {cancel?x+w-12-half:x+12,buttons,cancel?half:w-24,control},
    {x+12,buttons,half,control}};
}
inline std::u16string WebDialogMessage(const std::u16string& text) {
  if(text.size()<=8192)return text;
  size_t end=8192;
  if(text[end-1]>=0xd800&&text[end-1]<=0xdbff)--end;
  return text.substr(0,end)+u"\n...";
}
// Detach ownership before closing controls or invoking webpage code. Both can
// reenter, replace the request or destroy its owner synchronously.
template<typename Callback,typename Close,typename Run>
bool CompleteWebDialog(uint64_t expected,uint64_t current,Callback& pending,Close close,Run run) {
  if(expected!=current||!pending)return false;
  auto callback=std::exchange(pending,Callback());
  close();
  run(std::move(callback));
  return true;
}
}  // namespace pen
#endif
