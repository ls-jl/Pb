// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#ifndef PEN_CAPTURE_LEASES_H_
#define PEN_CAPTURE_LEASES_H_
#include <cstdint>
#include <map>
#include <utility>
#include <vector>
namespace pen {
template<class Context, class Stop> class CaptureLeases {
 public:
  struct Entry { Context context; Stop stop; bool started = false; };
  uint64_t Reserve(Context context) {
    if (entries_.size() >= 4 || !next_) return 0;
    auto id = next_++;
    entries_.emplace(id, Entry{std::move(context), Stop(), false});
    return id;
  }
  const Entry* Find(uint64_t id) const {
    auto found = entries_.find(id);
    return found == entries_.end() ? nullptr : &found->second;
  }
  Entry* Find(uint64_t id) {
    auto found = entries_.find(id);
    return found == entries_.end() ? nullptr : &found->second;
  }
  bool Start(uint64_t id, Stop stop) {
    auto found = entries_.find(id);
    if (found == entries_.end() || found->second.started) return false;
    found->second.started = true;
    found->second.stop = std::move(stop);
    return true;
  }
  bool Retire(uint64_t id) { return entries_.erase(id) != 0; }
  template<class Predicate> std::vector<Stop> Cancel(Predicate predicate) {
    std::vector<Stop> stops;
    for (auto it = entries_.begin(); it != entries_.end();) {
      if (!predicate(it->second.context)) { ++it; continue; }
      if (it->second.stop) stops.push_back(std::move(it->second.stop));
      it = entries_.erase(it);
    }
    return stops;
  }
  const auto& entries() const { return entries_; }
 private:
  uint64_t next_ = 1;
  std::map<uint64_t, Entry> entries_;
};
class CaptureActivation {
 public:
  void Mark(uint64_t now) { available_ = true; observed_ = now; }
  void Clear() { available_ = false; }
  bool Consume(uint64_t now) {
    bool valid = available_ && observed_ && now >= observed_ && now - observed_ <= 5000000;
    available_ = false;
    return valid;
  }
 private:
  uint64_t observed_ = 0;
  bool available_ = false;
};
}  // namespace pen
#endif
