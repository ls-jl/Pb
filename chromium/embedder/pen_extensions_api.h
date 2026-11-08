// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

#ifndef PEN_BROWSER_PEN_EXTENSIONS_API_H_
#define PEN_BROWSER_PEN_EXTENSIONS_API_H_

#include <memory>
#include <optional>
#include <string>
#include <vector>

#include "base/functional/callback.h"
#include "base/memory/weak_ptr.h"
#include "base/types/expected.h"
#include "chrome/common/extensions/api/permissions.h"
#include "extensions/browser/extensions_browser_api_provider.h"
#include "extensions/common/extension_id.h"
#include "url/gurl.h"

namespace content {
class BrowserContext;
}

namespace pen {

struct PenExtensionPermissionPrompt {
  ::extensions::ExtensionId extension_id;
  std::string extension_name;
  ::extensions::api::permissions::Permissions requested;
  std::vector<std::u16string> warnings;
};

using PenExtensionPermissionPromptCallback = base::RepeatingCallback<void(
    content::BrowserContext*, PenExtensionPermissionPrompt,
    base::OnceCallback<void(bool)>)>;

// UI-thread, per-context registration. Weak-bind the native Window/Widget.
// Show the supplied permission list/warnings and finish once with true ONLY
// after affirmative user confirmation. Unload, owner destruction, cancellation
// or dropped callbacks must yield false. Missing callbacks never grant access.
// The handler checks the real ExtensionFunction gesture, optional/withheld
// manifest scope and policy before prompting and again before granting. No
// component/test/empty-warning bypass exists for new grants. PermissionsUpdater
// performs the real prefs/network/renderer/event updates before success reply.
void SetPenExtensionPermissionPromptCallback(
    content::BrowserContext* context,
    PenExtensionPermissionPromptCallback callback);

class PenExtensionActionDelegate {
 public:
  using PopupResult = base::expected<void, std::string>;
  using PopupCallback = base::OnceCallback<void(PopupResult)>;
  virtual ~PenExtensionActionDelegate() = default;
  // Validate against ALL logical tabs in this exact BrowserContext, not only
  // the loaded WebContents. Never activate a tab as a side effect of validation.
  virtual bool IsValidTabId(int tab_id) const = 0;
  virtual std::optional<int> GetActiveTabId(
      std::optional<int> window_id) const = 0;
  virtual bool IsActionOnToolbar(
      const ::extensions::ExtensionId& extension_id) const = 0;
  // State already belongs to core ExtensionActionManager. Refresh native UI;
  // do not create a second action-state model. tab_id == -1 means defaults.
  virtual void OnActionChanged(const ::extensions::ExtensionId& extension_id,
                                int tab_id) = 0;
  // Called on a posted UI task with a validated, same-extension popup URL.
  // Reply only when the popup actually opens, or with an error on failure.
  // No synthetic action.onClicked event or activeTab grant is performed here.
  virtual void OpenPopup(const ::extensions::ExtensionId& extension_id,
                         int tab_id, const GURL& popup_url,
                         PopupCallback done) = 0;
};

// UI-thread, per-context weak delegate. Clear before Window teardown. Popup
// callbacks may complete synchronously; responses are nevertheless posted.
void SetPenExtensionActionDelegate(
    content::BrowserContext* context,
    base::WeakPtr<PenExtensionActionDelegate> delegate);

// BrowserClient: AddAPIProvider(CreatePenExtensionsActionPermissionsAPIProvider())
// beside the core provider, before function registration. Registers action's 16
// public methods and permissions.getAll/contains/request/remove only. The two
// host-access-request UI methods are gated unavailable by the common provider.
// This provider registers NO tabs/windows handlers (owned by pen_extensions_tab_api).
// Native action.onClicked/onUserSettingsChanged routing belongs to the host;
// permission events come from the real PermissionsUpdater.
// Direct deps: //base, //chrome/common/extensions/api, //content/public/browser,
// //content/public/common, //extensions/browser, //extensions/common,
// //mojo/public/cpp/bindings, //skia, //ui/gfx, //url. No Chrome Profile or UI deps.
std::unique_ptr<::extensions::ExtensionsBrowserAPIProvider>
CreatePenExtensionsActionPermissionsAPIProvider();

}  // namespace pen

#endif  // PEN_BROWSER_PEN_EXTENSIONS_API_H_
