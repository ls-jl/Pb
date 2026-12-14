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
// Actual PaintController search methods are inserted by the source test.
// Storage, client and feature boundaries are fixtures; no search/reuse logic here.
#include <algorithm>
#include <array>
#include <cassert>
#include <cstdlib>
#include <cstdint>
#include <iostream>
#include <map>
#include <optional>
#include <random>
#include <string_view>
#include <tuple>
#include <vector>

#define DCHECK_IS_ON() 0
#define DCHECK(...) ((void)0)
#define DCHECK_EQ(...) ((void)0)
#define DUMP_WILL_BE_NOTREACHED() std::abort()
#define UNSAFE_TODO(value) (value)
#define TRACE_DISABLED_BY_DEFAULT(value) "disabled-by-default-" value

// Perfetto emission is an explicit mocked boundary, not its real implementation.
struct CacheTraceEvent {
  char phase;
  std::string_view name;
  std::array<uint64_t, 3> values;
};
bool cache_trace_enabled = false;
std::vector<CacheTraceEvent> cache_trace_events;
void cache_trace(char phase, const char* category, const char* name,
                 std::array<uint64_t, 3> values) {
  assert(std::string_view(category) == "disabled-by-default-pen.paint_cache");
  assert(cache_trace_events.size() < 16);
  cache_trace_events.push_back({phase, name, values});
}
struct CacheTraceScope {
  const char* category;
  const char* name;
  CacheTraceScope(const char* c, const char* n, uint64_t start, uint64_t size)
      : category(c), name(n) { cache_trace('B', category, name, {start, size, 0}); }
  ~CacheTraceScope() { cache_trace('E', category, name, {0, 0, 0}); }
};
#define TRACE_EVENT(category, name, key1, value1, key2, value2) \
  std::optional<CacheTraceScope> cache_trace_scope; \
  if (cache_trace_enabled) { \
    assert(std::string_view(key1) == "start_index" && std::string_view(key2) == "list_size"); \
    cache_trace_scope.emplace(category, name, value1, value2); \
  }
#define TRACE_EVENT_INSTANT(category, name, key1, value1, key2, value2, key3, value3) \
  do { if (cache_trace_enabled) { \
    assert(std::string_view(key1) == "scan_end" && std::string_view(key2) == "found" && \
           std::string_view(key3) == "next_index"); \
    cache_trace('I', category, name, {value1, value2, value3}); \
  } } while (0)

using wtf_size_t = uint32_t;
constexpr wtf_size_t kNotFound = UINT32_MAX;
struct DisplayItemClient {
  uint64_t Id() const { return 17; }
  bool IsJustCreated() const { return false; }
  bool IsCacheable() const { return true; }
};
enum class PaintBenchmarkMode { kNormal, kCachingDisabled, kSubsequenceCachingDisabled };
struct RuntimeEnabledFeatures {
  static bool PaintUnderInvalidationCheckingEnabled() { return false; }
};
struct UnderInvalidationChecker {
  void WouldUseCachedSubsequence(uint64_t) { std::abort(); }
};
struct DisplayItem {
  struct Id {
    uint64_t client;
    uint16_t type;
    uint32_t fragment;
    auto AsHashKey() const { return std::make_tuple(client, type, fragment); }
    bool operator==(const Id& other) const { return AsHashKey() == other.AsHashKey(); }
  };
  Id id;
  bool tombstone = false, cacheable = true;
  bool IsTombstone() const { return tombstone; }
  bool IsCacheable() const { return cacheable; }
  Id GetId() const { return id; }
};
struct DisplayItemList {
  std::vector<DisplayItem> items;
  mutable uint64_t reads = 0;
  wtf_size_t size() const { return static_cast<wtf_size_t>(items.size()); }
  const DisplayItem& operator[](wtf_size_t index) const {
    ++reads;
    return items.at(index);
  }
};
struct IdIndexMap {
  using Key = std::tuple<uint64_t, uint16_t, uint32_t>;
  struct Entry { wtf_size_t value; };
  std::map<Key, Entry> entries;
  struct Iterator {
    std::map<Key, Entry>::const_iterator current;
    const Entry* operator->() const { return &current->second; }
    bool operator==(const Iterator& other) const { return current == other.current; }
  };
  Iterator find(Key key) const { return {entries.find(key)}; }
  Iterator end() const { return {entries.end()}; }
  void insert(Key key, wtf_size_t value) { entries.emplace(key, Entry{value}); }
};
struct ControllerState {
  struct Chunk { wtf_size_t begin_index, end_index; };
  struct Markers { uint64_t client_id; wtf_size_t start_chunk_index, end_chunk_index; };
  struct Subsequences { std::vector<Markers> tree; } subsequences;
  std::vector<Chunk> chunks;
  DisplayItemList list;
  IdIndexMap out_of_order_item_id_index_map_;
  wtf_size_t next_item_to_match_ = 0, next_item_to_index_ = 0;
  bool persistent_data_ = true, checking_under_invalidation = false, client_valid = true;
  PaintBenchmarkMode benchmark_mode_ = PaintBenchmarkMode::kNormal;
  wtf_size_t num_cached_new_items_ = 0, num_cached_new_subsequences_ = 0;
  bool IsCheckingUnderInvalidation() const { return checking_under_invalidation; }
  bool ClientCacheIsValid(const DisplayItemClient&) const { return client_valid; }
  const Subsequences& CurrentSubsequences() const { return subsequences; }
  const auto& CurrentPaintChunks() const { return chunks; }
  wtf_size_t GetSubsequenceIndex(uint64_t id) const {
    for (wtf_size_t i = 0; i < subsequences.tree.size(); ++i)
      if (subsequences.tree[i].client_id == id) return i;
    return kNotFound;
  }
  UnderInvalidationChecker& EnsureUnderInvalidationChecker() {
    static UnderInvalidationChecker checker;
    return checker;
  }
  void AppendSubsequenceByMoving(const DisplayItemClient&, wtf_size_t,
                                wtf_size_t begin, wtf_size_t end) {
    // Model only the storage move's tombstones, not its caller's cursor logic.
    for (wtf_size_t i = chunks.at(begin).begin_index; i < chunks.at(end - 1).end_index; ++i) {
      assert(!list.items.at(i).tombstone);
      list.items[i].tombstone = true;
    }
  }
  const DisplayItemList& CurrentDisplayItemList() const { return list; }
  void consumed(wtf_size_t index, bool reuse) {
    next_item_to_match_ = index + 1;
    next_item_to_index_ = std::max(next_item_to_index_, next_item_to_match_);
    if (reuse && list.items[index].cacheable) list.items[index].tombstone = true;
  }
};
class BaselineController : public ControllerState {
 public:
  static wtf_size_t FindItemFromIdIndexMap(const DisplayItem::Id&, const IdIndexMap&, const DisplayItemList&);
  static void AddToIdIndexMap(const DisplayItem::Id&, wtf_size_t, IdIndexMap&);
  wtf_size_t FindCachedItem(const DisplayItemClient&, const DisplayItem::Id&);
  wtf_size_t FindOutOfOrderCachedItemForward(const DisplayItemClient&, const DisplayItem::Id&);
  bool UseCachedSubsequenceIfPossible(const DisplayItemClient&);
};
class CandidateController : public ControllerState {
 public:
  static wtf_size_t FindItemFromIdIndexMap(const DisplayItem::Id&, const IdIndexMap&, const DisplayItemList&);
  static void AddToIdIndexMap(const DisplayItem::Id&, wtf_size_t, IdIndexMap&);
  wtf_size_t FindCachedItem(const DisplayItemClient&, const DisplayItem::Id&);
  wtf_size_t FindOutOfOrderCachedItemForward(const DisplayItemClient&, const DisplayItem::Id&);
  bool UseCachedSubsequenceIfPossible(const DisplayItemClient&);
};

/* BASELINE_FUNCTIONS */
/* CANDIDATE_FUNCTIONS */

void actual_search_diagnostics() {
  assert(!cache_trace_enabled && cache_trace_events.empty());
  DisplayItemClient client;
  CandidateController current;
  current.list.items = {{{1, 1, 0}, false, true}, {{2, 1, 0}, true, true},
                        {{3, 1, 0}, false, true}, {{4, 1, 0}, false, true}};
  cache_trace_enabled = true;
  assert(current.FindCachedItem(client, {1, 1, 0}) == 0);
  assert(cache_trace_events.empty());
  assert(current.FindCachedItem(client, {3, 1, 0}) == 2);
  auto verify = [](uint64_t start, uint64_t size, uint64_t end, bool found, uint64_t next) {
    assert(cache_trace_events.size() == 3);
    assert(cache_trace_events[0].phase == 'B' && cache_trace_events[2].phase == 'E');
    assert(cache_trace_events[0].name == "Pen.PaintCacheSearch" &&
           cache_trace_events[2].name == "Pen.PaintCacheSearch");
    assert(cache_trace_events[0].values == (std::array<uint64_t, 3>{start, size, 0}));
    assert(cache_trace_events[1].phase == 'I' &&
           cache_trace_events[1].name == "Pen.PaintCacheSearchResult");
    assert(cache_trace_events[1].values == (std::array<uint64_t, 3>{end, found, next}));
    cache_trace_events.clear();
  };
  verify(0, 4, 3, true, 2);
  current.consumed(2, true);
  assert(current.FindCachedItem(client, {99, 1, 0}) == kNotFound);
  verify(3, 4, 4, false, 4);
  assert(current.FindCachedItem(client, {98, 1, 0}) == kNotFound);
  verify(4, 4, 4, false, 4);
  assert(current.FindCachedItem(client, {1, 1, 0}) == 0);
  assert(cache_trace_events.empty());
  cache_trace_enabled = false;
  assert(current.FindCachedItem(client, {97, 1, 0}) == kNotFound);
  assert(cache_trace_events.empty());
  std::cout << "actual-source cache diagnostics: found, miss, empty, indexed and disabled passed\n";
}

void reached_by_production_subsequence() {
  DisplayItemClient client;
  BaselineController old;
  for (unsigned i = 0; i < 2049; ++i)
    old.list.items.push_back({{i + 1, 1, 0}, false, true});
  old.chunks = {{1, 2049}};
  old.subsequences.tree = {{client.Id(), 0, 1}};
  CandidateController current;
  static_cast<ControllerState&>(current) = old;
  // Start with no dead items. The real production reuse method moves a later
  // subsequence without moving the sequential cursor past the preceding item.
  assert(old.UseCachedSubsequenceIfPossible(client));
  assert(current.UseCachedSubsequenceIfPossible(client));
  assert(old.next_item_to_index_ == 0 && current.next_item_to_index_ == 0);
  assert(!old.list.items[0].tombstone && !current.list.items[0].tombstone);
  for (unsigned i = 1; i < 2049; ++i)
    assert(old.list.items[i].tombstone && current.list.items[i].tombstone);
  assert(old.num_cached_new_items_ == 2048 && current.num_cached_new_items_ == 2048);
  assert(old.num_cached_new_subsequences_ == 1 && current.num_cached_new_subsequences_ == 1);
  old.list.reads = current.list.reads = 0;
  for (unsigned i = 0; i < 128; ++i) {
    DisplayItem::Id missing{10000 + i, 2, i};
    assert(old.FindCachedItem(client, missing) == kNotFound);
    assert(current.FindCachedItem(client, missing) == kNotFound);
  }
  auto baseline_reads = old.list.reads, candidate_reads = current.list.reads;
  std::cout << "reused_subsequence reads baseline=" << baseline_reads
            << " candidate=" << candidate_reads << std::endl;
  assert(baseline_reads == 262273);
  assert(candidate_reads <= 2049u + 128u);
  // The live item indexed before the reused sequence still matches normally.
  assert(old.FindCachedItem(client, {1, 1, 0}) == 0);
  assert(current.FindCachedItem(client, {1, 1, 0}) == 0);
  for (bool valid : {false, true}) {
    current = CandidateController{};
    current.list.items = {{{1, 1, 0}, false, true}, {{2, 1, 0}, false, true}};
    current.chunks = {{0, 2}};
    current.subsequences.tree = {{client.Id(), 0, 1}};
    current.client_valid = valid;
    assert(current.UseCachedSubsequenceIfPossible(client) == valid);
    assert(current.next_item_to_index_ == 2 && current.next_item_to_match_ == 2);
    assert(current.list.items[0].tombstone == valid && current.list.items[1].tombstone == valid);
  }
}

int main() {
  reached_by_production_subsequence();
  DisplayItemClient client;
  BaselineController old;
  CandidateController current;
  for (unsigned i = 0; i < 2048; ++i)
    old.list.items.push_back({{i + 1, 1, 0}, true, true});
  current.list = old.list;
  for (unsigned i = 0; i < 128; ++i) {
    DisplayItem::Id missing{10000 + i, 2, i};
    assert(old.FindCachedItem(client, missing) == kNotFound);
    assert(current.FindCachedItem(client, missing) == kNotFound);
  }
  const auto before = old.list.reads, after = current.list.reads;
  std::cout << "tombstone_tail reads baseline=" << before << " candidate=" << after << std::endl;
  assert(before >= 2048u * 128u);
  assert(after <= 2048u + 128u);
  assert(current.next_item_to_index_ == current.list.size());

  // An uncacheable live item must still be found after a preceding miss.
  current = CandidateController{};
  current.list.items = {{{1, 1, 0}, true, true}, {{2, 1, 0}, false, false}, {{3, 1, 0}, true, true}};
  assert(current.FindCachedItem(client, {4, 1, 0}) == kNotFound);
  assert(current.next_item_to_index_ == 1);
  assert(current.FindCachedItem(client, {2, 1, 0}) == 1);

  std::mt19937 random(0x5a17);
  uint64_t compared = 0;
  for (unsigned run = 0; run < 1000; ++run) {
    old = BaselineController{}; current = CandidateController{};
    const unsigned count = run % 257;
    for (unsigned i = 0; i < count; ++i) {
      DisplayItem::Id id{(uint64_t{1} << 40) + i + 1, static_cast<uint16_t>(i % 7), i % 3};
      old.list.items.push_back({id, random() % 4 == 0, random() % 5 != 0});
    }
    current.list = old.list;
    for (unsigned request = 0; request < 300; ++request) {
      DisplayItem::Id id{(uint64_t{1} << 40) + count + random() % 30 + 1, 8, 4};
      if (count && random() % 3) id = old.list.items[random() % count].id;
      auto previous = old.FindCachedItem(client, id), candidate = current.FindCachedItem(client, id);
      assert(previous == candidate);
      assert(current.next_item_to_index_ <= count);
      if (previous != kNotFound) {
        const bool reuse = random() % 2;
        old.consumed(previous, reuse); current.consumed(candidate, reuse);
      }
      assert(old.out_of_order_item_id_index_map_.entries.size() == current.out_of_order_item_id_index_map_.entries.size());
      for (const auto& [key, value] : old.out_of_order_item_id_index_map_.entries)
        assert(current.out_of_order_item_id_index_map_.entries.at(key).value == value.value);
      ++compared;
    }
  }
  std::cout << "actual-source cache lookup equivalence requests=" << compared << '\n';
  actual_search_diagnostics();
}
