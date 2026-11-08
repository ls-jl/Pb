// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

#ifndef PEN_BROWSER_PEN_EXTENSION_VALUE_STORE_H_
#define PEN_BROWSER_PEN_EXTENSION_VALUE_STORE_H_

#include "base/memory/scoped_refptr.h"
#include "components/value_store/value_store_factory.h"

namespace pen {

// Create one factory per Guest profile and pass the same instance to the
// ExtensionSystem's store_factory(), StateStores, and StorageFrontend. Paths
// are opaque namespace identifiers, never filesystem locations; UMA names do
// not affect identity. There is no disk-backed fallback.
//
// Reopening a namespace shares its data until this factory is destroyed. Store
// handles retain the factory, so teardown must release those handles too.
// DeleteValueStore clears data even for existing handles. HasValueStore means
// the namespace contains at least one value (false after Clear or Delete).
scoped_refptr<value_store::ValueStoreFactory>
CreateEphemeralExtensionStoreFactory();

}  // namespace pen

#endif  // PEN_BROWSER_PEN_EXTENSION_VALUE_STORE_H_
