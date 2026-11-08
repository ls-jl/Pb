// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

#ifndef PEN_BROWSER_PEN_EXTENSIONS_EXTRA_API_H_
#define PEN_BROWSER_PEN_EXTENSIONS_EXTRA_API_H_

#include <memory>

#include "extensions/common/extensions_api_provider.h"

namespace pen {

// Register both providers before ExtensionsClient::Set(), core first. The core
// provider rejects test/test.* schemas and features in every process, even if
// an upstream generated bundle still includes test.json. No command-line flag
// can override this exclusion.
std::unique_ptr<::extensions::ExtensionsAPIProvider>
CreatePenExtensionsCoreAPIProvider();

// Adds only public tabs/windows/action/permissions schemas and their generated
// API features. The sole extra permission is tabs (with the upstream windows
// alias).
// Core already owns activeTab, permissions/optional_permissions manifest keys,
// and the action manifest feature/handler. No Chrome private/installer provider
// or duplicate manifest handlers are registered.
//
// This is definition registration, NOT a browser implementation. Handlers must
// derive from ExtensionFunction, validate generated Params, check permissions,
// resolve targets within the caller's BrowserContext, and call a profile-owned
// delegate. An asynchronous delegate should return a typed result/error through
// base::OnceCallback; its ExtensionFunction retains the request until
// Respond().
// Keep sender identity, user gesture and incognito checks in the browser, never
// in extension-supplied arguments. Emit real events via EventRouter.
//
// Clients supplies native tabs messaging hooks and action's upstream custom
// binding. Browser operations still require their corresponding native function
// providers and per-context UI delegates; schemas alone are not functionality.
// The two host-access-request methods remain unavailable until their UI exists.
// This provider supplies neither success stubs nor JS shims.
//
// Additional GN deps: //chrome/common/extensions/api,
// //chrome/common/extensions/api:extensions_features. Existing common deps:
// //base, //extensions/common, //extensions/common:core_api_provider,
// //chrome/common/extensions (public chrome_api_permissions.h). No private
// ChromeExtensionsAPIProvider header and no full Chrome API registration.
// No extra JSON pak is needed: selected generated Feature objects are the
// runtime authority. Chrome's raw test-introspection feature JSON is not added.
std::unique_ptr<::extensions::ExtensionsAPIProvider>
CreatePenExtensionsExtraAPIProvider();

}  // namespace pen

#endif  // PEN_BROWSER_PEN_EXTENSIONS_EXTRA_API_H_
