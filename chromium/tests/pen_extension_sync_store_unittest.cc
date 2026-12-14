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
#include "../embedder/pen_extension_sync_store.h"
#include "../embedder/pen_extension_value_store.h"

#include <memory>
#include <string>
#include <utility>

#include "base/files/file_path.h"
#include "base/threading/thread_restrictions.h"
#include "base/values.h"
#include "components/value_store/value_store.h"
#include "extensions/browser/api/storage/value_store_util.h"
#include "extensions/common/api/storage.h"
#include "testing/gtest/include/gtest/gtest.h"

namespace pen {
namespace {
namespace ext = ::extensions;
using value_store::ValueStore;

class LocalSyncStoreTest : public testing::Test {
 protected:
  const ext::ExtensionId id_ = std::string(32, 'a');
  scoped_refptr<value_store::ValueStoreFactory> factory_ =
      CreateEphemeralExtensionStoreFactory();
  std::unique_ptr<ValueStore> store_ = CreateLocalSyncSettingsStore(factory_, id_);

  base::Value ItemWithBytes(const std::string& key, size_t bytes) {
    return base::Value(std::string(bytes - key.size() - 2, 'x'));
  }
};

TEST_F(LocalSyncStoreTest, NamespacesModelsAndExtensionsAreSeparate) {
  auto local = ext::value_store_util::CreateSettingsStore(
      ext::settings_namespace::LOCAL, ext::value_store_util::ModelType::EXTENSION,
      id_, factory_);
  auto app_sync = CreateLocalSyncSettingsStore(factory_, id_, true);
  auto other = CreateLocalSyncSettingsStore(factory_, std::string(32, 'b'));
  ASSERT_TRUE(store_->Set(ValueStore::DEFAULTS, "key", base::Value("sync")).status().ok());
  ASSERT_TRUE(local->Set(ValueStore::DEFAULTS, "key", base::Value("local")).status().ok());
  ASSERT_TRUE(app_sync->Set(ValueStore::DEFAULTS, "key", base::Value("app")).status().ok());
  EXPECT_EQ("sync", *store_->Get().settings().FindString("key"));
  EXPECT_EQ("local", *local->Get().settings().FindString("key"));
  EXPECT_EQ("app", *app_sync->Get().settings().FindString("key"));
  EXPECT_TRUE(other->Get().settings().empty());
  EXPECT_NE(ext::value_store_util::GetValueStoreDir(ext::settings_namespace::LOCAL,
      ext::value_store_util::ModelType::EXTENSION, id_),
      ext::value_store_util::GetValueStoreDir(ext::settings_namespace::SYNC,
      ext::value_store_util::ModelType::EXTENSION, id_));
}

TEST_F(LocalSyncStoreTest, PerItemBoundaryAndFailedOverwriteAreAtomic) {
  const size_t limit = static_cast<size_t>(ext::api::storage::sync::QUOTA_BYTES_PER_ITEM);
  ASSERT_TRUE(store_->Set(ValueStore::DEFAULTS, "k", ItemWithBytes("k", limit))
                  .status().ok());
  EXPECT_EQ(limit, store_->GetBytesInUse("k"));
  auto rejected = store_->Set(ValueStore::DEFAULTS, "k", ItemWithBytes("k", limit + 1));
  EXPECT_EQ(ValueStore::QUOTA_EXCEEDED, rejected.status().code);
  EXPECT_EQ(limit, store_->GetBytesInUse("k"));
  EXPECT_EQ(ItemWithBytes("k", limit), *store_->Get().settings().Find("k"));
  ASSERT_TRUE(store_->Set(ValueStore::DEFAULTS, "k", base::Value("short")).status().ok());
  EXPECT_EQ(8u, store_->GetBytesInUse());
}

TEST_F(LocalSyncStoreTest, TotalQuotaBoundaryAndFailedBatchAreAtomic) {
  size_t remaining = static_cast<size_t>(ext::api::storage::sync::QUOTA_BYTES);
  const size_t per_item = static_cast<size_t>(ext::api::storage::sync::QUOTA_BYTES_PER_ITEM);
  base::DictValue values;
  for (int i = 0; remaining; ++i) {
    const std::string key = "item" + std::to_string(i);
    const size_t bytes = remaining < per_item ? remaining : per_item;
    values.Set(key, ItemWithBytes(key, bytes));
    remaining -= bytes;
  }
  ASSERT_TRUE(store_->Set(ValueStore::DEFAULTS, values).status().ok());
  EXPECT_EQ(static_cast<size_t>(ext::api::storage::sync::QUOTA_BYTES), store_->GetBytesInUse());
  auto rejected = store_->Set(ValueStore::DEFAULTS, "extra", base::Value());
  EXPECT_EQ(ValueStore::QUOTA_EXCEEDED, rejected.status().code);
  EXPECT_EQ(values, store_->Get().settings());

  base::DictValue batch;
  batch.Set("item0", "changed");
  batch.Set("oversized", ItemWithBytes("oversized", per_item + 1));
  EXPECT_EQ(ValueStore::QUOTA_EXCEEDED,
            store_->Set(ValueStore::DEFAULTS, batch).status().code);
  EXPECT_EQ(values, store_->Get().settings());
  ASSERT_TRUE(store_->Remove("item0").status().ok());
  EXPECT_TRUE(store_->Set(ValueStore::DEFAULTS, "extra", base::Value(1)).status().ok());
}

TEST_F(LocalSyncStoreTest, MaximumItemsAndCapacityRecoveredAfterRemove) {
  base::DictValue values;
  for (int i = 0; i < ext::api::storage::sync::MAX_ITEMS; ++i)
    values.Set("key" + std::to_string(i), false);
  ASSERT_TRUE(store_->Set(ValueStore::DEFAULTS, values).status().ok());
  EXPECT_EQ(ValueStore::QUOTA_EXCEEDED,
      store_->Set(ValueStore::DEFAULTS, "extra", base::Value(false)).status().code);
  EXPECT_EQ(values, store_->Get().settings());
  ASSERT_TRUE(store_->Remove("key0").status().ok());
  EXPECT_TRUE(store_->Set(ValueStore::DEFAULTS, "extra", base::Value(false)).status().ok());
  EXPECT_TRUE(store_->Clear().status().ok());
  EXPECT_EQ(0u, store_->GetBytesInUse());
  EXPECT_TRUE(store_->Set(ValueStore::DEFAULTS, values).status().ok());
}

TEST_F(LocalSyncStoreTest, ReopeningKeepsValuesAndRecalculatesQuota) {
  const size_t limit = static_cast<size_t>(ext::api::storage::sync::QUOTA_BYTES_PER_ITEM);
  ASSERT_TRUE(store_->Set(ValueStore::DEFAULTS, "k", ItemWithBytes("k", limit)).status().ok());
  store_.reset();
  store_ = CreateLocalSyncSettingsStore(factory_, id_);
  EXPECT_EQ(ItemWithBytes("k", limit), *store_->Get().settings().Find("k"));
  EXPECT_EQ(limit, store_->GetBytesInUse());
  EXPECT_EQ(ValueStore::QUOTA_EXCEEDED,
      store_->Set(ValueStore::DEFAULTS, "k", ItemWithBytes("k", limit + 1)).status().code);
}

TEST_F(LocalSyncStoreTest, DeleteBothSyncModelsWithoutDeletingLocalOrOtherIds) {
  auto local = ext::value_store_util::CreateSettingsStore(
      ext::settings_namespace::LOCAL, ext::value_store_util::ModelType::EXTENSION,
      id_, factory_);
  auto app = CreateLocalSyncSettingsStore(factory_, id_, true);
  auto other = CreateLocalSyncSettingsStore(factory_, std::string(32, 'b'));
  for (auto* value_store : {store_.get(), local.get(), app.get(), other.get()})
    ASSERT_TRUE(value_store->Set(ValueStore::DEFAULTS, "key", base::Value(1)).status().ok());
  store_.reset();
  app.reset();
  DeleteLocalSyncSettingsStores(factory_, id_);
  DeleteLocalSyncSettingsStores(factory_, id_);
  EXPECT_TRUE(CreateLocalSyncSettingsStore(factory_, id_)->Get().settings().empty());
  EXPECT_TRUE(CreateLocalSyncSettingsStore(factory_, id_, true)->Get().settings().empty());
  EXPECT_EQ(1, local->Get().settings().FindInt("key"));
  EXPECT_EQ(1, other->Get().settings().FindInt("key"));
}

TEST_F(LocalSyncStoreTest, GuestFactoriesAreIsolatedAndNeverRequireBlockingIO) {
  base::ScopedDisallowBlocking no_disk_access;
  ASSERT_TRUE(store_->Set(ValueStore::DEFAULTS, "key", base::Value("guest")).status().ok());
  auto next_guest = CreateEphemeralExtensionStoreFactory();
  auto next_store = CreateLocalSyncSettingsStore(next_guest, id_);
  EXPECT_TRUE(next_store->Get().settings().empty());
  DeleteLocalSyncSettingsStores(next_guest, id_);
  EXPECT_EQ("guest", *store_->Get().settings().FindString("key"));
  factory_.reset();
  EXPECT_EQ("guest", *store_->Get().settings().FindString("key"));
  store_.reset();
  factory_ = CreateEphemeralExtensionStoreFactory();
  store_ = CreateLocalSyncSettingsStore(factory_, id_);
  EXPECT_TRUE(store_->Get().settings().empty());
}

TEST_F(LocalSyncStoreTest, ChangesRemainAvailableToStorageFrontend) {
  auto added = store_->Set(ValueStore::DEFAULTS, "key", base::Value(1));
  ASSERT_TRUE(added.status().ok());
  ASSERT_EQ(1u, added.changes().size());
  EXPECT_FALSE(added.changes()[0].old_value);
  EXPECT_EQ(base::Value(1), *added.changes()[0].new_value);
  EXPECT_TRUE(store_->Set(ValueStore::DEFAULTS, "key", base::Value(1)).changes().empty());
  auto changed = store_->Set(ValueStore::DEFAULTS, "key", base::Value(2));
  ASSERT_EQ(1u, changed.changes().size());
  EXPECT_EQ(base::Value(1), *changed.changes()[0].old_value);
  EXPECT_EQ(base::Value(2), *changed.changes()[0].new_value);
  auto removed = store_->Remove("key");
  ASSERT_EQ(1u, removed.changes().size());
  EXPECT_EQ(base::Value(2), *removed.changes()[0].old_value);
  EXPECT_FALSE(removed.changes()[0].new_value);
}

}  // namespace
}  // namespace pen
