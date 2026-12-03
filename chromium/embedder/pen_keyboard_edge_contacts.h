// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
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
