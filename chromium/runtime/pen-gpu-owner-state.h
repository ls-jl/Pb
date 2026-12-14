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
#ifndef PEN_GPU_OWNER_STATE_H_
#define PEN_GPU_OWNER_STATE_H_
#include <array>
#include <cstdint>
#include <optional>
#include <string>

namespace pen::gpu {
enum class Phase { Idle, Admitting, Loading, Probing, Ready, Removing, Retained, Complete };
enum class Profile { Gpu, Unavailable, Fallback, Error };
enum class LoadResult { Loaded, Rejected, Unknown };
enum class ProbeResult { Ready, Failed, Unknown };
struct Identity {
  uint64_t device=0, inode=0;
  std::string note;
};
enum class RemovalStatus { Ready, Referenced, Rejected };
struct RemovalCheck {
  RemovalStatus status;
  const char* reason;
  uint64_t references=0;
};

// Only the explicit supervisor stop permits waiting for known references.
// Every sample must revalidate the full identity; unknown IO never becomes busy.
template<class Inspect,class Now,class Pause,class Report>
bool AwaitModuleRemoval(bool allowWait,Inspect inspect,Now now,Pause pause,Report report) {
  const uint64_t began=now(),budget=2000;
  bool waiting=false;
  for(;;) {
    const auto observed=inspect();
    const uint64_t elapsed=now()-began;
    if(observed.status==RemovalStatus::Ready) {report("ready",observed,elapsed);return true;}
    if(observed.status!=RemovalStatus::Referenced || !allowWait) {report("denied",observed,elapsed);return false;}
    if(!waiting) {report("wait",observed,elapsed);waiting=true;}
    if(elapsed>=budget) {report("timeout",observed,elapsed);return false;}
    pause(budget-elapsed<25?budget-elapsed:25);
  }
}
template<unsigned Count> struct ResourceSnapshot {
  static_assert(Count>0 && Count<=3,"Explicit bounded resource count required");
  Phase phase=Phase::Idle;
  int operation=-1;
  bool borrowed=false, uncertain=false;
  std::array<std::optional<Identity>,Count> owned;
  unsigned count() const {
    unsigned result=0;
    for(const auto& value:owned)if(value)++result;
    return result;
  }
};
template<unsigned Count> class ResourceOperations {
 public:
  virtual ~ResourceOperations()=default;
  virtual bool Existing()=0;
  virtual bool Admit()=0;
  virtual bool Cancelled()=0;
  virtual bool Journal(const ResourceSnapshot<Count>&)=0;
  // Rejected proves no new live/unknown owner. Ambiguous results are Unknown.
  virtual LoadResult Load(unsigned,Identity&)=0;
  virtual bool Verify(unsigned,const Identity&)=0;
  virtual bool Remove(unsigned,const Identity&)=0;
  virtual ProbeResult Probe()=0;
  virtual bool Returned()=0;
};

template<unsigned Count> class ResourceOwner {
 public:
  explicit ResourceOwner(ResourceOperations<Count>& operations):ops_(operations) {}
  const ResourceSnapshot<Count>& state() const {return state_;}
  Profile Start() {
    if(started_)return Profile::Error;
    started_=true;
    state_.phase=Phase::Admitting;
    if(!ops_.Journal(state_) || ops_.Cancelled())return Profile::Error;
    state_.borrowed=ops_.Existing();
    if(!state_.borrowed) {
      if(!ops_.Admit()) {
        state_.phase=Phase::Ready;
        return ops_.Journal(state_)?Profile::Unavailable:Profile::Error;
      }
      for(unsigned index=0;index<state_.owned.size();++index) {
        if(ops_.Cancelled())return Stop(false)?Profile::Error:Retain();
        state_.phase=Phase::Loading;state_.operation=static_cast<int>(index);
        if(!ops_.Journal(state_))return Retain();
        Identity identity;
        auto result=ops_.Load(index,identity);
        if(result==LoadResult::Unknown) {state_.uncertain=true;return Retain();}
        state_.operation=-1;
        if(result==LoadResult::Rejected)return Stop(false)?Profile::Unavailable:Retain();
        state_.owned[index]=identity;
        if(!ops_.Journal(state_))return Retain();
      }
    }
    if(ops_.Cancelled())return Stop(false)?Profile::Error:Retain();
    state_.phase=Phase::Probing;
    if(!ops_.Journal(state_))return Retain();
    const auto probe=ops_.Probe();
    if(probe==ProbeResult::Unknown) {state_.uncertain=true;return Retain();}
    if(probe==ProbeResult::Failed)return Stop(false)?Profile::Fallback:Retain();
    if(ops_.Cancelled())return Stop(false)?Profile::Error:Retain();
    state_.phase=Phase::Ready;
    return ops_.Journal(state_)?Profile::Gpu:Retain();
  }
  bool Stop(bool retain) {
    if(state_.uncertain || (retain && state_.count())) {Retain();return false;}
    for(int index=static_cast<int>(state_.owned.size())-1;index>=0;--index) {
      if(!state_.owned[index])continue;
      if(!ops_.Verify(static_cast<unsigned>(index),*state_.owned[index])) {Retain();return false;}
      state_.phase=Phase::Removing;state_.operation=index;
      if(!ops_.Journal(state_)) {Retain();return false;}
      if(!ops_.Remove(static_cast<unsigned>(index),*state_.owned[index])) {Retain();return false;}
      state_.owned[index].reset();state_.operation=-1;
      if(!ops_.Journal(state_)) {state_.uncertain=true;Retain();return false;}
    }
    if(!ops_.Returned()) {state_.uncertain=true;Retain();return false;}
    state_.phase=Phase::Complete;
    return ops_.Journal(state_);
  }
 private:
  Profile Retain() {
    state_.phase=Phase::Retained;
    ops_.Journal(state_);
    return Profile::Error;
  }
  ResourceOperations<Count>& ops_;
  ResourceSnapshot<Count> state_;
  bool started_=false;
};
using Snapshot=ResourceSnapshot<3>;
using Operations=ResourceOperations<3>;
using Owner=ResourceOwner<3>;
}  // namespace pen::gpu
#endif
