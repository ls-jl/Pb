// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#ifndef PEN_BROWSER_WEB_DIALOG_STATE_H_
#define PEN_BROWSER_WEB_DIALOG_STATE_H_
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <string>
#include <utility>
#include "pen_ui_geometry.h"

namespace pen {
struct WebDialogGeometry {
  UiRect card, title, origin, message, prompt, accept, cancel;
};
// scale: the Pen UI scale (UiScale); 1 keeps the reference 5mm layout.
inline WebDialogGeometry WebDialogBounds(int width,int height,bool prompt,bool cancel,double scale=1) {
  const auto d=[scale](int pixels){return static_cast<int>(std::lround(pixels*scale));};
  int w=std::min(d(480),std::max(0,width-d(16))),h=std::min(d(prompt?240:204),std::max(0,height-d(16)));
  int x=(width-w)/2,y=(height-h)/2;
  bool compact=height<d(256);
  // Full-size buttons never drop below the 44px touch minimum.
  int control=compact?d(36):std::max(44,d(44)),header=d(compact?48:60),pad=d(12),gap=d(8);
  int buttons=y+h-gap-control,edit=buttons-gap-control;
  int body_end=(prompt?edit:buttons)-gap;
  int half=(w-2*pad-gap)/2;
  return {{x,y,w,h},{x+pad,y+gap,w-2*pad,d(compact?20:24)},
    {x+pad,y+d(compact?28:32),w-2*pad,d(compact?16:20)},
    {x+pad,y+header,w-2*pad,std::max(0,body_end-y-header)},
    {x+pad,edit,w-2*pad,control},
    {cancel?x+w-pad-half:x+pad,buttons,cancel?half:w-2*pad,control},
    {x+pad,buttons,half,control}};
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
