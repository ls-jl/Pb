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
#ifndef PEN_BROWSER_TAB_DEPARTURE_H_
#define PEN_BROWSER_TAB_DEPARTURE_H_
#include <cstdint>
#include <memory>
#include <optional>
#include <string>
#include <utility>

namespace pen {
struct TabOpenRequest;
class TabChangeCompletion {
 public:
  virtual ~TabChangeCompletion() = default;
  virtual bool CanApply() const = 0;
  virtual void Succeeded(int64_t tab_id) = 0;
};
enum class TabAction { kSelect, kNew, kClose, kOpen };
struct TabChange {
  TabAction action;
  int64_t target;
  std::shared_ptr<TabOpenRequest> open = nullptr;
  std::shared_ptr<TabChangeCompletion> completion = nullptr;
  std::optional<std::string> destination = std::nullopt;
  bool defer_load = false;
};

// One departing document owns both before-unload and unload. A posted UI
// mutation must still match the document epoch and the operation serial.
class TabDeparture {
 public:
  TabDeparture();
  ~TabDeparture();
  TabDeparture(const TabDeparture&)=delete;
  TabDeparture& operator=(const TabDeparture&)=delete;
  bool Begin(TabChange change,uint64_t epoch) {
    if(!Queue(std::move(change),epoch))return false;
    phase_=Phase::kBefore;return true;
  }
  bool Queue(TabChange change,uint64_t epoch) {
    if(busy())return false;
    ++serial_;epoch_=epoch;change_=std::move(change);phase_=Phase::kQueued;return true;
  }
  std::optional<TabChange> TakeQueued(uint64_t serial,uint64_t epoch) {
    if(serial!=serial_||epoch!=epoch_||phase_!=Phase::kQueued)return std::nullopt;
    auto result=std::move(change_);Cancel();return result;
  }
  bool ResolveBefore(uint64_t epoch,bool proceed) {
    if(epoch!=epoch_||phase_!=Phase::kBefore)return false;
    if(!proceed){Cancel();return false;}
    phase_=Phase::kUnload;return true;
  }
  std::optional<uint64_t> Closed(uint64_t epoch) {
    if(epoch!=epoch_||phase_!=Phase::kUnload)return std::nullopt;
    phase_=Phase::kReady;return serial_;
  }
  std::optional<TabChange> Take(uint64_t serial,uint64_t epoch) {
    if(serial!=serial_||epoch!=epoch_||phase_!=Phase::kReady)return std::nullopt;
    auto result=change_;Cancel();return result;
  }
  void Cancel(){
    // A dropped callback can re-enter. Retire it only after the state is empty.
    auto retired=std::move(change_);change_.reset();
    ++serial_;phase_=Phase::kIdle;
  }
  bool busy() const{return phase_!=Phase::kIdle;}
  uint64_t serial() const{return serial_;}
 private:
  enum class Phase { kIdle, kQueued, kBefore, kUnload, kReady };
  Phase phase_=Phase::kIdle;
  uint64_t serial_=0,epoch_=0;
  std::optional<TabChange> change_;
};
}  // namespace pen
#endif
