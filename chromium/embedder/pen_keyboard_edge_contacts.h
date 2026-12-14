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
#ifndef PEN_BROWSER_KEYBOARD_EDGE_CONTACTS_H_
#define PEN_BROWSER_KEYBOARD_EDGE_CONTACTS_H_
#include <cstdint>
#include <set>
#include <string>
#include <string_view>

namespace pen {
// These contacts may target only the live local keyboard, never a webpage.
// A swipe, second finger or target change consumes the remainder of the group.
class KeyboardEdgeContacts {
 public:
  KeyboardEdgeContacts();
  ~KeyboardEdgeContacts();
  enum class Event { kDown,kMove,kUp,kCancel };
  bool Feed(Event event,int id,int x,int y,int width,int inset,
            std::string_view target,bool over_keyboard) {
    if(event==Event::kCancel) {
      const bool consume=protected_;
      Reset();
      return consume;
    }
    if(event==Event::kDown) {
      if(contacts_.empty()) {
        protected_=inset>0 && width>inset && x>=width-inset;
        dropped_=false;target_=protected_?std::string(target):std::string();
        x_=x;y_=y;
      } else if(protected_) dropped_=true;
      if(contacts_.size()>=32 || !contacts_.insert(id).second) {
        if(protected_)dropped_=true;
      }
    } else if(!contacts_.contains(id)) return false;
    if(protected_) {
      if(!over_keyboard || target.empty() || target!=target_)dropped_=true;
      const int64_t dx=int64_t{x}-x_,dy=int64_t{y}-y_;
      if(dx>6 || dx< -6 || dy>6 || dy< -6 || dx*dx+dy*dy>36)dropped_=true;
    }
    const bool consume=protected_ && dropped_;
    if(event==Event::kUp) {
      contacts_.erase(id);
      if(contacts_.empty())Reset();
    }
    return consume;
  }
  bool protected_group() const { return protected_; }
  bool active() const { return !contacts_.empty(); }
 private:
  void Reset() { contacts_.clear();target_.clear();protected_=dropped_=false; }
  std::set<int> contacts_;
  std::string target_;
  int x_=0,y_=0;
  bool protected_=false,dropped_=false;
};
}  // namespace pen
#endif
