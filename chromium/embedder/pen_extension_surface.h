// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

#ifndef PEN_BROWSER_PEN_EXTENSION_SURFACE_H_
#define PEN_BROWSER_PEN_EXTENSION_SURFACE_H_

#include <memory>

#include "base/functional/callback.h"

class GURL;
namespace content {
class BrowserContext;
}
namespace gfx {
class Size;
}
namespace views {
class Widget;
}

namespace pen {

// UI-thread-only auxiliary extension UI, never a logical/session tab. The owner
// must Close() on Home and reset this object before switching/destroying its
// BrowserContext. Parent widget destruction and registry shutdown also close it.
class ExtensionSurface final {
 public:
  // |context| must be the embedder's pen::BrowserContext. |viewport| bounds
  // the panel; it starts at 300x220, shrinking on smaller
  // displays. |parent| is optional, non-owning, and observed until destruction.
  // |open_link| receives only user-activated HTTP(S) links. The native owner
  // decides how to open them; an absent callback rejects them. It is not a
  // renderer binding and cannot open an extension surface without Show's gate.
  ExtensionSurface(
      content::BrowserContext* context,
      const gfx::Size& viewport,
      views::Widget* parent = nullptr,
      bool dark = false,
      base::RepeatingCallback<void(const GURL&)> open_link = {});
  ~ExtensionSurface();

  ExtensionSurface(const ExtensionSurface&) = delete;
  ExtensionSurface& operator=(const ExtensionSurface&) = delete;

  // False for unauthorized URLs, shutdown contexts, or unavailable viewports.
  // AttachToWebContents and the content delegate are installed before loading.
  bool Show(const GURL& url);
  // Synchronously releases IME, WebContents, and the client-owned widget.
  // Idempotent; Show() can create a fresh surface after Close().
  void Close();

 private:
  class Impl;
  std::unique_ptr<Impl> impl_;
};

}  // namespace pen

#endif  // PEN_BROWSER_PEN_EXTENSION_SURFACE_H_
