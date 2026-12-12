// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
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
