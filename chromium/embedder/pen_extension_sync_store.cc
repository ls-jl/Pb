// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#include "pen_extension_sync_store.h"

#include <map>
#include <utility>

#include "base/check.h"
#include "base/functional/callback.h"
#include "components/value_store/value_store.h"
#include "components/value_store/value_store_factory.h"
#include "content/public/browser/browser_thread.h"
#include "extensions/browser/api/storage/backend_task_runner.h"
#include "extensions/browser/api/storage/settings_storage_quota_enforcer.h"
#include "extensions/browser/api/storage/value_store_cache.h"
#include "extensions/browser/api/storage/value_store_util.h"
#include "extensions/common/api/storage.h"
#include "extensions/common/extension.h"

namespace pen {
namespace {
namespace ext = ::extensions;

class LocalSyncValueStoreCache final : public ext::ValueStoreCache {
 public:
  explicit LocalSyncValueStoreCache(
      scoped_refptr<value_store::ValueStoreFactory> factory)
      : factory_(std::move(factory)) {
    DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
    CHECK(factory_);
  }
  ~LocalSyncValueStoreCache() override {
    DCHECK(ext::IsOnBackendSequence());
  }

  void RunWithValueStoreForExtension(
      StorageCallback callback, scoped_refptr<const ext::Extension> extension) override {
    DCHECK(ext::IsOnBackendSequence());
    CHECK(extension);
    const auto key = std::make_pair(extension->is_app(), extension->id());
    auto found = stores_.find(key);
    if (found == stores_.end()) {
      auto store = CreateLocalSyncSettingsStore(factory_, key.second, key.first);
      if (!store) {
        std::move(callback).Run(nullptr);
        return;
      }
      found = stores_.emplace(key, std::move(store)).first;
    }
    // Do not wrap in WeakUnlimitedSettingsStorage: unlimitedStorage exempts
    // LOCAL only. SYNC's item, total-size and key-count limits still apply.
    std::move(callback).Run(found->second.get());
  }

  void DeleteStorageSoon(const ext::ExtensionId& id) override {
    DCHECK(ext::IsOnBackendSequence());
    stores_.erase(std::make_pair(false, id));
    stores_.erase(std::make_pair(true, id));
    DeleteLocalSyncSettingsStores(factory_, id);
  }

 private:
  const scoped_refptr<value_store::ValueStoreFactory> factory_;
  std::map<std::pair<bool, ext::ExtensionId>,
           std::unique_ptr<value_store::ValueStore>> stores_;
};
}  // namespace

std::unique_ptr<::extensions::ValueStoreCache> CreateLocalSyncValueStoreCache(
    scoped_refptr<value_store::ValueStoreFactory> factory) {
  return std::make_unique<LocalSyncValueStoreCache>(std::move(factory));
}

std::unique_ptr<value_store::ValueStore> CreateLocalSyncSettingsStore(
    const scoped_refptr<value_store::ValueStoreFactory>& factory,
    const ::extensions::ExtensionId& id, bool is_app) {
  CHECK(factory);
  auto store = ext::value_store_util::CreateSettingsStore(
      ext::settings_namespace::SYNC,
      is_app ? ext::value_store_util::ModelType::APP
             : ext::value_store_util::ModelType::EXTENSION,
      id, factory);
  if (!store) return nullptr;
  const ext::SettingsStorageQuotaEnforcer::Limits limits{
      static_cast<size_t>(ext::api::storage::sync::QUOTA_BYTES),
      static_cast<size_t>(ext::api::storage::sync::QUOTA_BYTES_PER_ITEM),
      static_cast<size_t>(ext::api::storage::sync::MAX_ITEMS)};
  return std::make_unique<ext::SettingsStorageQuotaEnforcer>(limits, std::move(store));
}

void DeleteLocalSyncSettingsStores(
    const scoped_refptr<value_store::ValueStoreFactory>& factory,
    const ::extensions::ExtensionId& id) {
  CHECK(factory);
  ext::value_store_util::DeleteValueStore(ext::settings_namespace::SYNC,
      ext::value_store_util::ModelType::APP, id, factory);
  ext::value_store_util::DeleteValueStore(ext::settings_namespace::SYNC,
      ext::value_store_util::ModelType::EXTENSION, id, factory);
}

}  // namespace pen
