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

#include "../embedder/pen_extension_value_store.h"

#include <atomic>
#include <memory>
#include <string>
#include <thread>
#include <utility>
#include <vector>

#include "base/files/file_path.h"
#include "base/json/json_writer.h"
#include "base/threading/thread_restrictions.h"
#include "base/values.h"
#include "components/value_store/value_store.h"
#include "testing/gtest/include/gtest/gtest.h"

namespace pen {
namespace {

using value_store::ValueStore;

class EphemeralExtensionStoreTest : public testing::Test {
 protected:
  const base::FilePath directory_{
      FILE_PATH_LITERAL("Local Extension Settings/id")};
  scoped_refptr<value_store::ValueStoreFactory> factory_ =
      CreateEphemeralExtensionStoreFactory();
  std::unique_ptr<ValueStore> store_ =
      factory_->CreateValueStore(directory_, "Extensions.Settings");
};

TEST_F(EphemeralExtensionStoreTest, EmptyStoreAndMissingKeys) {
  EXPECT_FALSE(factory_->HasValueStore(directory_));
  EXPECT_FALSE(factory_->HasValueStore(base::FilePath("unknown")));
  factory_->DeleteValueStore(base::FilePath("unknown"));
  EXPECT_TRUE(store_->Get().status().ok());
  EXPECT_TRUE(store_->Get().settings().empty());
  EXPECT_TRUE(store_->Get("missing").settings().empty());
  EXPECT_TRUE(store_->Get(std::vector<std::string>{}).settings().empty());
  EXPECT_TRUE(store_->GetKeys().settings().empty());
  EXPECT_EQ(0u, store_->GetBytesInUse());
  EXPECT_EQ(0u, store_->GetBytesInUse("missing"));
  EXPECT_EQ(0u, store_->GetBytesInUse(std::vector<std::string>{"missing"}));
  EXPECT_TRUE(store_->Remove("missing").changes().empty());
  EXPECT_TRUE(store_->Clear().changes().empty());
}

TEST_F(EphemeralExtensionStoreTest, SetReportsOldAndNewSnapshotsAndNoOps) {
  auto added = store_->Set(ValueStore::DEFAULTS, "key", base::Value("first"));
  ASSERT_TRUE(added.status().ok());
  ASSERT_EQ(1u, added.changes().size());
  EXPECT_EQ("key", added.changes()[0].key);
  EXPECT_FALSE(added.changes()[0].old_value);
  ASSERT_TRUE(added.changes()[0].new_value);
  EXPECT_EQ(base::Value("first"), *added.changes()[0].new_value);
  EXPECT_TRUE(factory_->HasValueStore(directory_));

  auto replaced = store_->Set(ValueStore::DEFAULTS, "key", base::Value(42));
  ASSERT_TRUE(replaced.status().ok());
  ASSERT_EQ(1u, replaced.changes().size());
  ASSERT_TRUE(replaced.changes()[0].old_value);
  ASSERT_TRUE(replaced.changes()[0].new_value);
  EXPECT_EQ(base::Value("first"), *replaced.changes()[0].old_value);
  EXPECT_EQ(base::Value(42), *replaced.changes()[0].new_value);
  EXPECT_EQ(base::Value("first"), *added.changes()[0].new_value);
  EXPECT_TRUE(store_->Set(ValueStore::DEFAULTS, "key", base::Value(42))
                  .changes().empty());
}

TEST_F(EphemeralExtensionStoreTest, NullIsDistinctFromMissing) {
  auto added = store_->Set(ValueStore::DEFAULTS, "null", base::Value());
  ASSERT_EQ(1u, added.changes().size());
  EXPECT_FALSE(added.changes()[0].old_value);
  ASSERT_TRUE(added.changes()[0].new_value);
  EXPECT_TRUE(added.changes()[0].new_value->is_none());
  auto read = store_->Get("null");
  ASSERT_TRUE(read.settings().Find("null"));
  EXPECT_TRUE(read.settings().Find("null")->is_none());
  EXPECT_EQ(8u, store_->GetBytesInUse("null"));
  auto removed = store_->Remove("null");
  ASSERT_EQ(1u, removed.changes().size());
  ASSERT_TRUE(removed.changes()[0].old_value);
  EXPECT_TRUE(removed.changes()[0].old_value->is_none());
  EXPECT_FALSE(removed.changes()[0].new_value);
  EXPECT_FALSE(factory_->HasValueStore(directory_));
}

TEST_F(EphemeralExtensionStoreTest, BatchReadsAndKeysAreIndependentClones) {
  base::DictValue values;
  base::DictValue nested;
  base::ListValue list;
  list.Append("original");
  nested.Set("list", std::move(list));
  values.Set("literal.key", std::move(nested));
  values.Set("other", false);
  auto written = store_->Set(ValueStore::DEFAULTS, values);
  ASSERT_TRUE(written.status().ok());
  ASSERT_EQ(2u, written.changes().size());
  values.FindDict("literal.key")->Set("list", "mutated input");

  auto subset = store_->Get(
      std::vector<std::string>{"literal.key", "missing", "literal.key"});
  ASSERT_TRUE(subset.status().ok());
  EXPECT_EQ(1u, subset.settings().size());
  ASSERT_TRUE(subset.settings().FindDict("literal.key"));
  ASSERT_TRUE(subset.settings().FindDict("literal.key")->FindList("list"));
  EXPECT_EQ("original", subset.settings().FindDict("literal.key")
                            ->FindList("list")->front().GetString());
  subset.settings().FindDict("literal.key")->Set("list", "mutated output");
  EXPECT_TRUE(
      store_->Get().settings().FindDict("literal.key")->FindList("list"));
  EXPECT_FALSE(store_->Get().settings().Find("literal"));
  auto keys = store_->GetKeys();
  ASSERT_TRUE(keys.status().ok());
  ASSERT_EQ(2u, keys.settings().size());
  EXPECT_TRUE(keys.settings().Find("literal.key")->is_none());
  EXPECT_TRUE(keys.settings().Find("other")->is_none());
}

TEST_F(EphemeralExtensionStoreTest, StateStoreWriteOptionsStillCommit) {
  constexpr auto options =
      ValueStore::IGNORE_QUOTA | ValueStore::NO_GENERATE_CHANGES;
  auto first = store_->Set(options, "state", base::Value("one"));
  EXPECT_TRUE(first.status().ok());
  EXPECT_TRUE(first.changes().empty());
  base::DictValue batch;
  batch.Set("state", "two");
  batch.Set("scripts", 12);
  auto second = store_->Set(options, batch);
  EXPECT_TRUE(second.status().ok());
  EXPECT_TRUE(second.changes().empty());
  EXPECT_EQ(batch, store_->Get().settings());
  auto removed = store_->Remove("state");
  ASSERT_EQ(1u, removed.changes().size());
  EXPECT_EQ(base::Value("two"), *removed.changes()[0].old_value);
}

TEST_F(EphemeralExtensionStoreTest, InvalidJsonBatchDoesNotPartiallyCommit) {
  ASSERT_TRUE(store_->Set(ValueStore::DEFAULTS, "a", base::Value("old"))
                  .status().ok());
  base::DictValue batch;
  batch.Set("a", "new");
  batch.Set("z", base::Value(base::Value::BlobStorage{1, 2, 3}));
  for (ValueStore::WriteOptions options : std::vector<ValueStore::WriteOptions>{
           ValueStore::DEFAULTS,
           ValueStore::IGNORE_QUOTA | ValueStore::NO_GENERATE_CHANGES}) {
    auto result = store_->Set(options, batch);
    EXPECT_EQ(ValueStore::OTHER_ERROR, result.status().code);
    EXPECT_TRUE(result.changes().empty());
    EXPECT_EQ("old", *store_->Get("a").settings().FindString("a"));
    EXPECT_TRUE(store_->Get("z").settings().empty());
  }
}

TEST_F(EphemeralExtensionStoreTest, ByteAccountingMatchesExtensionQuota) {
  base::DictValue values;
  values.Set("escaped", "\"\\\n");
  values.Set("utf8", "\xc3\xa9");
  values.Set("number", 123);
  values.Set("empty", base::DictValue());
  ASSERT_TRUE(store_->Set(ValueStore::DEFAULTS, values).status().ok());
  size_t total = 0;
  for (const auto [key, value] : values) {
    auto json = base::WriteJson(value);
    ASSERT_TRUE(json);
    const size_t bytes = key.size() + json->size();
    EXPECT_EQ(bytes, store_->GetBytesInUse(key));
    total += bytes;
  }
  EXPECT_EQ(total, store_->GetBytesInUse());
  EXPECT_EQ(store_->GetBytesInUse("utf8") * 2,
            store_->GetBytesInUse(
                std::vector<std::string>{"utf8", "missing", "utf8"}));
  ASSERT_TRUE(store_->Set(ValueStore::DEFAULTS, "number", base::Value(1))
                  .status().ok());
  EXPECT_EQ(total - 2, store_->GetBytesInUse());
  ASSERT_TRUE(store_->Remove("number").status().ok());
  EXPECT_EQ(total - 9, store_->GetBytesInUse());
  ASSERT_TRUE(store_->Clear().status().ok());
  EXPECT_EQ(0u, store_->GetBytesInUse());
}

TEST_F(EphemeralExtensionStoreTest, RemoveAndClearReturnOnlyActualChanges) {
  base::DictValue values;
  values.Set("a", 1);
  values.Set("b", 2);
  values.Set("c", 3);
  ASSERT_TRUE(store_->Set(ValueStore::DEFAULTS, values).status().ok());
  auto removed = store_->Remove(std::vector<std::string>{"b", "missing", "b"});
  ASSERT_TRUE(removed.status().ok());
  ASSERT_EQ(1u, removed.changes().size());
  EXPECT_EQ("b", removed.changes()[0].key);
  EXPECT_EQ(base::Value(2), *removed.changes()[0].old_value);
  EXPECT_FALSE(removed.changes()[0].new_value);
  EXPECT_TRUE(factory_->HasValueStore(directory_));
  auto cleared = store_->Clear();
  ASSERT_TRUE(cleared.status().ok());
  ASSERT_EQ(2u, cleared.changes().size());
  for (const auto& change : cleared.changes()) {
    EXPECT_EQ(*values.Find(change.key), *change.old_value);
    EXPECT_FALSE(change.new_value);
  }
  EXPECT_TRUE(store_->Get().settings().empty());
  EXPECT_FALSE(factory_->HasValueStore(directory_));
  EXPECT_TRUE(store_->Clear().changes().empty());
}

TEST_F(EphemeralExtensionStoreTest,
       ReopeningAndConcurrentHandlesShareNamespace) {
  ASSERT_TRUE(store_->Set(ValueStore::DEFAULTS, "key", base::Value("value"))
                  .status().ok());
  store_.reset();
  EXPECT_TRUE(factory_->HasValueStore(directory_));
  store_ = factory_->CreateValueStore(directory_, "DifferentUmaName");
  EXPECT_EQ("value", *store_->Get("key").settings().FindString("key"));
  auto other = factory_->CreateValueStore(directory_, "Other");
  ASSERT_TRUE(other->Set(ValueStore::DEFAULTS, "key", base::Value(99))
                  .status().ok());
  EXPECT_EQ(99, store_->Get().settings().FindInt("key"));
  ASSERT_TRUE(store_->Clear().status().ok());
  EXPECT_TRUE(other->Get().settings().empty());
}

TEST_F(EphemeralExtensionStoreTest, DeleteClearsExistingAndFutureHandles) {
  ASSERT_TRUE(store_->Set(ValueStore::DEFAULTS, "old", base::Value(1))
                  .status().ok());
  factory_->DeleteValueStore(directory_);
  factory_->DeleteValueStore(directory_);
  EXPECT_FALSE(factory_->HasValueStore(directory_));
  EXPECT_TRUE(store_->Get().settings().empty());
  auto reopened = factory_->CreateValueStore(directory_, "Reopened");
  EXPECT_TRUE(reopened->Get().settings().empty());
  EXPECT_FALSE(factory_->HasValueStore(directory_));
  ASSERT_TRUE(store_->Set(ValueStore::DEFAULTS, "new", base::Value(2))
                  .status().ok());
  EXPECT_EQ(2, reopened->Get().settings().FindInt("new"));
  EXPECT_TRUE(factory_->HasValueStore(directory_));
  factory_->DeleteValueStore(directory_);
  EXPECT_EQ(0u, reopened->GetBytesInUse());
}

TEST_F(EphemeralExtensionStoreTest, FactoriesProfilesAndNamespacesAreIsolated) {
  auto next_profile = CreateEphemeralExtensionStoreFactory();
  auto next_store =
      next_profile->CreateValueStore(directory_, "Extensions.Settings");
  auto state =
      factory_->CreateValueStore(base::FilePath("Extension State"), "State");
  ASSERT_TRUE(store_->Set(ValueStore::DEFAULTS, "key", base::Value(1))
                  .status().ok());
  EXPECT_TRUE(next_store->Get().settings().empty());
  EXPECT_FALSE(next_profile->HasValueStore(directory_));
  EXPECT_TRUE(state->Get().settings().empty());
  next_profile->DeleteValueStore(directory_);
  factory_->DeleteValueStore(base::FilePath("Extension State"));
  EXPECT_EQ(1, store_->Get().settings().FindInt("key"));
  store_.reset();
  state.reset();
  factory_.reset();
  factory_ = CreateEphemeralExtensionStoreFactory();
  store_ = factory_->CreateValueStore(directory_, "Extensions.Settings");
  EXPECT_TRUE(store_->Get().settings().empty());
}

TEST_F(EphemeralExtensionStoreTest, HandlesRetainFactoryWithoutGlobalState) {
  ASSERT_TRUE(store_->Set(ValueStore::DEFAULTS, "key", base::Value(1))
                  .status().ok());
  factory_.reset();
  EXPECT_EQ(1, store_->Get().settings().FindInt("key"));
  EXPECT_TRUE(store_->Clear().status().ok());
  store_.reset();
  factory_ = CreateEphemeralExtensionStoreFactory();
  EXPECT_FALSE(factory_->HasValueStore(directory_));
}

TEST_F(EphemeralExtensionStoreTest, OpaquePathsRequireNoBlockingIO) {
  base::ScopedDisallowBlocking disallow_blocking;
  const base::FilePath path("/proc/pen-guest-must-not-create/../store");
  auto store = factory_->CreateValueStore(path, "StateStore");
  EXPECT_TRUE(store->Set(ValueStore::DEFAULTS, "key", base::Value(1))
                  .status().ok());
  EXPECT_TRUE(factory_->HasValueStore(path));
  EXPECT_EQ(4u, store->GetBytesInUse());
  EXPECT_EQ(1, store->Get().settings().FindInt("key"));
  EXPECT_EQ(1u, store->GetKeys().settings().size());
  EXPECT_TRUE(store->Remove("key").status().ok());
  EXPECT_TRUE(store->Clear().status().ok());
  factory_->DeleteValueStore(path);
  EXPECT_FALSE(factory_->HasValueStore(path));
}

TEST_F(EphemeralExtensionStoreTest, MultiThreadedCreationAndBatchSnapshots) {
  std::atomic<bool> failed{false};
  std::vector<std::thread> workers;
  for (int worker = 0; worker < 4; ++worker) {
    workers.emplace_back([&, worker] {
      auto store = factory_->CreateValueStore(directory_, "Concurrent");
      const std::string key = "worker" + std::to_string(worker);
      for (int i = 0; i < 200; ++i) {
        base::DictValue pair;
        pair.Set("left", i);
        pair.Set("right", i);
        if (!store->Set(ValueStore::DEFAULTS, pair).status().ok() ||
            !store->Set(ValueStore::DEFAULTS, key, base::Value(i))
                 .status().ok()) {
          failed = true;
        }
        auto read = store->Get(std::vector<std::string>{"left", "right"});
        if (!read.status().ok() || read.settings().FindInt("left") !=
                                      read.settings().FindInt("right")) {
          failed = true;
        }
        store->GetKeys();
        store->GetBytesInUse();
        factory_->HasValueStore(directory_);
      }
    });
  }
  for (auto& worker : workers) {
    worker.join();
  }
  EXPECT_FALSE(failed);
  for (int worker = 0; worker < 4; ++worker) {
    EXPECT_EQ(199, store_->Get().settings().FindInt(
                       "worker" + std::to_string(worker)));
  }
}

TEST_F(EphemeralExtensionStoreTest, DeleteRacesRemainOneSharedRecord) {
  std::thread deleter([&] {
    for (int i = 0; i < 200; ++i) {
      factory_->DeleteValueStore(directory_);
    }
  });
  for (int i = 0; i < 200; ++i) {
    auto reopened = factory_->CreateValueStore(directory_, "Concurrent");
    EXPECT_TRUE(reopened->Set(ValueStore::DEFAULTS, "key", base::Value(i))
                    .status().ok());
  }
  deleter.join();
  factory_->DeleteValueStore(directory_);
  EXPECT_TRUE(store_->Get().settings().empty());
  ASSERT_TRUE(store_->Set(ValueStore::DEFAULTS, "final", base::Value(1))
                  .status().ok());
  auto reopened = factory_->CreateValueStore(directory_, "Final");
  EXPECT_EQ(1, reopened->Get().settings().FindInt("final"));
}

}  // namespace
}  // namespace pen
