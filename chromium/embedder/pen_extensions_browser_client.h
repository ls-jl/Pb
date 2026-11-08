// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#ifndef PEN_BROWSER_EXTENSIONS_BROWSER_CLIENT_H_
#define PEN_BROWSER_EXTENSIONS_BROWSER_CLIENT_H_

#include <memory>

#include "base/functional/callback_forward.h"
#include "ui/base/window_open_disposition.h"

class GURL;
class PrefService;

namespace blink::mojom {
class WindowFeatures;
}

namespace content {
class BrowserContext;
class WebContents;
}

namespace pen {

// Initialize on the browser main thread after ExtensionsClient, before creating
// any keyed-service factories (also allowed before BrowserThread UI startup).
// All other calls run on BrowserThread UI. Tear down after all contexts/services.
// Direct deps: //base:i18n, //components/prefs, //components/user_prefs,
// //components/version_info, //extensions/browser, //extensions/browser/updater,
// //extensions/common, and existing Content/Network/Mojo/UI targets. Also link
// the independent pen_extensions_content and pen_extensions_system adapters.
void InitializeExtensionsBrowserClient();
void StartExtensionsBrowserClientTearDown();
void ShutdownExtensionsBrowserClient();

// Register before keyed-service creation; unregister AFTER service destruction.
// Each context is an independent root, including the memory-only Guest context.
// There is deliberately no persistent/Guest parent relationship.
void RegisterExtensionBrowserContext(content::BrowserContext* context);
// After profile prefs load, before any eager extension keyed service is built.
void InitializeExtensionProtocolRegistry(content::BrowserContext* context,
                                         PrefService* prefs);
void UnregisterExtensionBrowserContext(content::BrowserContext* context);

// A true result means the native host actually accepted the navigation.
using ExtensionBrowserOpenURLCallback = base::RepeatingCallback<bool(
    content::BrowserContext*, const GURL&)>;
using ExtensionBrowserAddContentsCallback = base::RepeatingCallback<void(
    content::BrowserContext*, std::unique_ptr<content::WebContents>, const GURL&,
    WindowOpenDisposition, const blink::mojom::WindowFeatures&, bool)>;
void SetExtensionBrowserOpenURLCallback(ExtensionBrowserOpenURLCallback callback);
void SetExtensionBrowserAddContentsCallback(
    ExtensionBrowserAddContentsCallback callback);

// Trusted native calls only. Return false/null for an unknown or shutting-down
// context. URL success is the configured native callback's actual acceptance;
// absence of a callback is failure. The tab must be a registered root contents.
bool OpenExtensionBrowserURL(content::BrowserContext* context, const GURL& url);
content::WebContents* GetActiveExtensionTab(content::BrowserContext* context);

// Attach extension helpers immediately after WebContents creation, before any
// navigation/child frames. IDs are stable and context-local. A different logical
// tab needs new WebContents: ActiveTabPermissionGranter captures an immutable
// tab ID. Background/offscreen contents are NOT tabs. Attaching grants nothing.
void RegisterExtensionsWebContents(content::WebContents* contents,
                                   int tab_id,
                                   int window_id);
void UnregisterExtensionsWebContents(content::WebContents* contents);

}  // namespace pen

#endif  // PEN_BROWSER_EXTENSIONS_BROWSER_CLIENT_H_
