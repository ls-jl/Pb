// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#ifndef PEN_BROWSER_PEN_EXTENSION_SYNC_STORE_H_
#define PEN_BROWSER_PEN_EXTENSION_SYNC_STORE_H_

#include <memory>

#include "base/memory/scoped_refptr.h"
#include "extensions/common/extension_id.h"

namespace extensions {
class ValueStoreCache;
}
namespace value_store {
class ValueStore;
class ValueStoreFactory;
}

namespace pen {

// Local-only implementation of the storage.sync namespace, NOT a cloud sync
// service. Pass the SAME context factory used by storage.local/StateStores:
// persistent profiles use their disk factory; Guest uses its memory factory.
// Chromium selects distinct SYNC app/extension paths, never LOCAL paths.
// The cache is created on UI and owned/deleted by StorageFrontend on its backend
// sequence. Successful writes use StorageFrontend's normal onChanged dispatch.
std::unique_ptr<::extensions::ValueStoreCache> CreateLocalSyncValueStoreCache(
    scoped_refptr<value_store::ValueStoreFactory> factory);

// Backend-only store construction/cleanup shared by the cache and real-store
// tests. Size/item quotas come from the upstream sync schema and are enforced
// even for unlimitedStorage. API write-rate quotas stay in QuotaService.
std::unique_ptr<value_store::ValueStore> CreateLocalSyncSettingsStore(
    const scoped_refptr<value_store::ValueStoreFactory>& factory,
    const ::extensions::ExtensionId& id,
    bool is_app = false);
void DeleteLocalSyncSettingsStores(
    const scoped_refptr<value_store::ValueStoreFactory>& factory,
    const ::extensions::ExtensionId& id);

}  // namespace pen

#endif  // PEN_BROWSER_PEN_EXTENSION_SYNC_STORE_H_
