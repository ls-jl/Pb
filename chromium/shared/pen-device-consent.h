// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#pragma once
#include "pen-private-state.h"

namespace pen { namespace device_consent {
struct State {std::string choice="unset",epoch;bool enabled()const{return choice=="on";}bool decided()const{return choice!="unset";}};
inline bool Decode(const std::string& text,State& out) {
  const auto split=text.find(' ',3);
  if(text.compare(0,3,"v2 ") || split==std::string::npos)return false;
  State state;state.choice=text.substr(3,split-3);state.epoch=text.substr(split+1);
  if((state.choice!="on" && state.choice!="off" && state.choice!="unset") || !private_state::IsId(state.epoch))return false;
  out=state;return true;
}
inline bool Load(int dir,State& out) {
  out={};private_state::Lock lock(dir,"device-consent.lock");if(!lock)return false;
  const auto bytes=private_state::Read(dir,"device-consent-v2",80);
  if(Decode(bytes,out))return !out.enabled() || private_state::Read(dir,"launch-consent",37)==out.epoch;
  // Reset both historical auto-grants before publishing the new undecided state.
  if(!private_state::Atomic(dir,"launch-consent","off") || !private_state::Atomic(dir,"manual-upload","off"))return false;
  State state;state.epoch=private_state::Id();
  if(state.epoch.empty() || !private_state::Atomic(dir,"device-consent-v2","v2 unset "+state.epoch))return false;
  out=state;return true;
}
inline bool Set(int dir,bool enabled,State& out) {
  private_state::Lock lock(dir,"device-consent.lock");if(!lock)return false;
  State state;state.choice=enabled?"on":"off";state.epoch=private_state::Id();
  if(state.epoch.empty() || !private_state::Atomic(dir,"launch-consent","off") ||
      !private_state::Atomic(dir,"manual-upload","off") ||
      !private_state::Atomic(dir,"device-consent-v2","v2 "+state.choice+" "+state.epoch))return false;
  if(enabled && !private_state::Atomic(dir,"launch-consent",state.epoch)) {
    private_state::Atomic(dir,"device-consent-v2","v2 off "+state.epoch);return false;
  }
  out=state;return true;
}
inline bool Permitted(int dir,const std::string& epoch) {
  State state;return Decode(private_state::Read(dir,"device-consent-v2",80),state) && state.enabled() &&
      state.epoch==epoch && private_state::Read(dir,"launch-consent",37)==epoch;
}
}} // namespace pen::device_consent
