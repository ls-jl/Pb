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
#include "pen_internal_history.h"

#include <utility>

namespace pen {
InternalHistory::InternalHistory() = default;
InternalHistory::~InternalHistory() = default;

void InternalHistory::Push(Entry entry) {
  const auto* old = current();
  if (old && old->panel == entry.panel && old->choice == entry.choice &&
      old->extension == entry.extension && old->global == entry.global)
    return;
  entries_.resize(position_);
  if (entries_.size() >= 32)
    entries_.erase(entries_.begin());
  entry.key = ++next_key_;
  entries_.push_back(std::move(entry));
  position_ = entries_.size();
}

void InternalHistory::Clear() {
  entries_.clear();
  position_ = 0;
}

void InternalHistory::Step(bool forward) {
  if (forward && CanForward())
    ++position_;
  else if (!forward && position_)
    --position_;
}
}  // namespace pen
