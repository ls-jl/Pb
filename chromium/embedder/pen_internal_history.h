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
#ifndef PEN_BROWSER_INTERNAL_HISTORY_H_
#define PEN_BROWSER_INTERNAL_HISTORY_H_

#include <memory>
#include <vector>
#include "pen_ui_model.h"

namespace pen {
namespace licenses { struct View; }
// Position zero is the live tab, not an entry. Back from position one
// preserves forward navigation until an explicit close or a new document.
class InternalHistory {
 public:
  struct Entry {
    Panel panel;
    std::string choice, extension;
    bool global;
    uint64_t key = 0;
    // Only the bounded presentation, never an entire notice or a file path.
    std::shared_ptr<licenses::View> license = {};
  };

  InternalHistory();
  ~InternalHistory();
  void Push(Entry entry);
  void Clear();
  void Step(bool forward);
  bool empty() const { return entries_.empty(); }
  bool CanForward() const { return position_ < entries_.size(); }
  const Entry* current() const {
    return position_ ? &entries_[position_ - 1] : nullptr;
  }

 private:
  std::vector<Entry> entries_;
  size_t position_ = 0;
  uint64_t next_key_ = 0;
};
}  // namespace pen
#endif
