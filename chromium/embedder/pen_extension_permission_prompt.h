// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

#ifndef PEN_BROWSER_PEN_EXTENSION_PERMISSION_PROMPT_H_
#define PEN_BROWSER_PEN_EXTENSION_PERMISSION_PROMPT_H_

#include <string>
#include <vector>

#include "base/functional/callback.h"
#include "base/memory/scoped_refptr.h"

namespace content {
class BrowserContext;
}
namespace views {
class Widget;
}

namespace pen {

// Native UI-thread-only optional-permission consent. Own this helper alongside
// the parent Window and Close() before Home/profile/context transitions. There
// is no renderer/JavaScript binding, install prompt, or permission grant here.
class ExtensionPermissionPrompt final {
 public:
  ExtensionPermissionPrompt();
  ~ExtensionPermissionPrompt();

  ExtensionPermissionPrompt(const ExtensionPermissionPrompt&) = delete;
  ExtensionPermissionPrompt& operator=(const ExtensionPermissionPrompt&) =
      delete;

  // |context| is the embedder's pen::BrowserContext. |parent| must be a live,
  // visible native widget. |permissions| must contain complete, localized,
  // human-readable warnings computed by the trusted ExtensionFunction caller,
  // not manifest/webpage descriptions or a silently truncated subset.
  //
  // True means shown, not granted. False means rejected (including busy), and
  // the non-null callback has already received false. Every non-null callback
  // runs exactly once; true only follows an explicit native Accept action while
  // the same extension is still enabled. Escape, close, unload/disable,
  // registry shutdown, parent destruction, and helper destruction resolve false.
  // Completion may re-enter Show/Close or destroy this helper. The caller must
  // still validate its pending request and apply any grant after user consent.
  bool Show(views::Widget* parent,
            content::BrowserContext* context,
            const std::string& extension_id,
            const std::vector<std::u16string>& permissions,
            base::OnceCallback<void(bool)> callback);

  // Synchronously closes any live dialog and completes its callback with false.
  void Close();

 private:
  class Impl;
  scoped_refptr<Impl> impl_;
};

}  // namespace pen

#endif  // PEN_BROWSER_PEN_EXTENSION_PERMISSION_PROMPT_H_
