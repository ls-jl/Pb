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
#ifndef PEN_BROWSER_ORIENTATION_CLIENT_H_
#define PEN_BROWSER_ORIENTATION_CLIENT_H_
#include "pen_browser/pen-orientation.h"
#include "base/functional/callback.h"
#include "base/memory/weak_ptr.h"
#include "base/task/sequenced_task_runner.h"
#include "base/threading/sequence_bound.h"
#include "base/time/time.h"
#include "base/timer/timer.h"
#include <optional>
#include <string>

namespace pen {
std::string CurrentBrowserMode();
int CurrentPageToolsInset();
std::optional<pen_orientation_state> CurrentOrientation();

class OrientationClient {
 public:
  OrientationClient(scoped_refptr<base::SequencedTaskRunner>,
      base::RepeatingCallback<bool(const pen_orientation_state&)>,
      base::RepeatingCallback<bool()> keyboard_open);
  ~OrientationClient();
  void KeyboardChanged() { if (timer_.IsRunning()) PublishKeyboard(); }
  void Request(unsigned action,unsigned mode=0);
  const std::optional<pen_orientation_state>& state() const { return state_; }
 private:
  class Watch;
  enum class Change { kState, kKeyboard, kWatchLost };
  void Notified(Change);
  void Poll();
  void PublishKeyboard();
  void KeyboardWritten(base::TimeTicks observed,bool written);
  void Refresh();
  void Read(std::optional<pen_orientation_state>);
  std::string directory_,session_;
  uint32_t generation_=0,sequence_=0;
  bool pending_=false,refresh_again_=false,watch_lost_=false;
  bool keyboard_pending_=false,keyboard_value_=false;
  base::TimeTicks keyboard_observed_,next_read_;
  std::optional<pen_orientation_state> state_;
  scoped_refptr<base::SequencedTaskRunner> io_;
  base::RepeatingCallback<bool(const pen_orientation_state&)> changed_;
  base::RepeatingCallback<bool()> keyboard_open_;
  base::SequenceBound<Watch> watch_;
  base::RepeatingTimer timer_;
  base::WeakPtrFactory<OrientationClient> weak_factory_{this};
};
}  // namespace pen
#endif
