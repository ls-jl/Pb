// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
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
