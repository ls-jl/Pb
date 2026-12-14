// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 Pb 测试场景、预期结果及断言，不含提取方法和接口模拟。
// Only Pb scenarios, expected results and assertions; excludes extracted methods and interface mocks.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
// Actual matcher/predicates are inserted by the source-bound test runner.
// Containers and layer resources below are controlled test boundaries.
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <iostream>
#include <random>
#include <span>
#include <unordered_map>
#include <utility>
#include <vector>

#define STACK_ALLOCATED()
using wtf_size_t = size_t;
template <class T> using Vector = std::vector<T>;
namespace base { template <class T> using span = std::span<T>; }
struct DisplayItem {
  struct Id {
    struct HashKey {
      uint64_t client;
      unsigned type, fragment;
      bool operator==(const HashKey&) const = default;
    };
    uint64_t client;
    unsigned type, fragment;
    bool operator==(const Id&) const = default;
    HashKey AsHashKey() const { return {client, type, fragment}; }
  };
};
struct Hash {
  size_t operator()(const DisplayItem::Id::HashKey& key) const {
    // Deliberate collisions still require full key equality.
    return key.client % 4;
  }
};
static size_t index_insertions;
template <class K, class V> class HashMap {
  struct Entry { V value; };
  using Map = std::unordered_map<K, Entry, Hash>;
  Map values_;
 public:
  struct Iterator {
    typename Map::iterator it;
    bool operator==(const Iterator&) const = default;
    Entry* operator->() const { return &it->second; }
  };
  struct Result { Entry* stored_value; };
  Result insert(K key, V value) {
    ++index_insertions;
    return {&values_.try_emplace(key, Entry{std::move(value)}).first->second};
  }
  Iterator find(const K& key) { return {values_.find(key)}; }
  Iterator end() { return {values_.end()}; }
};
struct PaintChunk {
  using Id = DisplayItem::Id;
  Id id;
  bool is_cacheable = true;
  bool client_is_just_created = false;
  /* CHUNK_METHODS */
};
struct PendingLayer {
  enum CompositingType { kScrollHitTestLayer, kForeignLayer, kScrollbarLayer, kOverlap, kOther };
  PaintChunk chunk;
  CompositingType compositing_type_ = kOther;
  int tag;
  const PaintChunk& FirstPaintChunk() const { return chunk; }
  bool ChunkRequiresOwnLayer() const { return RequiresOwnLayer(compositing_type_); }
  /* REQUIRES_OWN_LAYER */
  bool Matches(const PendingLayer& old_pending_layer) const;
};
/* LAYER_MATCHES */
static size_t layer_reads;
struct PendingLayers : Vector<PendingLayer> {
  using Vector<PendingLayer>::vector;
  PendingLayer& operator[](size_t i) { ++layer_reads; return Vector<PendingLayer>::operator[](i); }
};
class ReferenceCompositor { public: class OldPendingLayerMatcher; };
class CandidateCompositor { public: class OldPendingLayerMatcher; };
/* REFERENCE_MATCHER */
/* CANDIDATE_MATCHER */

PendingLayer Layer(unsigned client, unsigned type, unsigned fragment, int tag,
                   PendingLayer::CompositingType kind = PendingLayer::kOther) {
  return {{{client, type, fragment}, true, false}, kind, tag};
}
int Tag(const PendingLayer* layer) { return layer ? layer->tag : -1; }

void Compare(const PendingLayers& old, const Vector<PendingLayer>& queries) {
  ReferenceCompositor::OldPendingLayerMatcher reference(old);
  CandidateCompositor::OldPendingLayerMatcher candidate(old);
  for (const auto& query : queries)
    assert(Tag(reference.Find(query)) == Tag(candidate.Find(query)));
}

void Equivalence() {
  Compare({}, {Layer(1,0,0,0)});
  std::mt19937 rng(0x5147);
  for (unsigned round = 0; round < 256; ++round) {
    PendingLayers old;
    Vector<PendingLayer> queries;
    for (unsigned i = 0; i < round % 65; ++i) {
      auto layer = Layer(1+rng()%24,rng()%3,rng()%3,i,
          static_cast<PendingLayer::CompositingType>(rng()%5));
      layer.chunk.is_cacheable = rng()%5 != 0;
      old.push_back(layer);
    }
    for (unsigned i = 0; i < 512; ++i) {
      auto layer = Layer(1+rng()%32,rng()%3,rng()%3,0,
          static_cast<PendingLayer::CompositingType>(rng()%5));
      layer.chunk.is_cacheable = rng()%7 != 0;
      layer.chunk.client_is_just_created = rng()%7 == 0;
      queries.push_back(layer);
    }
    Compare(old, queries);
  }
  // Same ID, incompatible own-layer types and cacheability, repeated matches,
  // cyclic order and wrap must still return the original first matching layer.
  PendingLayers old;
  for (unsigned i = 0; i < 80; ++i)
    old.push_back(Layer(1+i%3,1,1,i,static_cast<PendingLayer::CompositingType>(i%5)));
  Vector<PendingLayer> queries;
  for (unsigned i = 0; i < 2048; ++i)
    queries.push_back(Layer(1+i%5,1,1,0,static_cast<PendingLayer::CompositingType>(i%5)));
  Compare(old, queries);
}

int main() {
  Equivalence();
  PendingLayers old;
  for (unsigned i = 0; i < 2048; ++i) old.push_back(Layer(1+i,1,0,i));
  CandidateCompositor::OldPendingLayerMatcher sequential(old);
  layer_reads = index_insertions = 0;
  for (unsigned cycle = 0; cycle < 3; ++cycle)
    for (unsigned i = 0; i < old.size(); ++i) {
      const auto query = Layer(1+i,1,0,0);
      assert(Tag(sequential.Find(query)) == static_cast<int>(i));
    }
  assert(index_insertions == 0 && layer_reads == 3*2048*2);
  ReferenceCompositor::OldPendingLayerMatcher reference(old);
  CandidateCompositor::OldPendingLayerMatcher candidate(old);
  size_t baseline = 0, improved = 0;
  index_insertions = 0;
  for (unsigned i = 0; i < 8192; ++i) {
    const auto query = Layer(10000+i,1,0,0);
    layer_reads = 0; assert(reference.Find(query) == nullptr); baseline += layer_reads;
    layer_reads = 0; assert(candidate.Find(query) == nullptr); improved += layer_reads;
  }
  std::cout << "real matcher missing-key reads baseline=" << baseline
            << " candidate=" << improved << " inserts=" << index_insertions << '\n';
  if (improved > 2048*2+8192) return 6;
  assert(index_insertions == 2048);
  // An index cannot hide a surviving old layer after a miss or consume it twice.
  for (unsigned i = 0; i < 2048; ++i) {
    const auto query = Layer(2048-i,1,0,0);
    assert(Tag(reference.Find(query)) == Tag(candidate.Find(query)));
  }
  std::cout << "actual matcher equivalence, collisions, cyclic duplicates, cacheability, "
               "own-layer types and sequential no-index cases passed\n";
}
