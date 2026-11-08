// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#ifndef PEN_BROWSER_EXTENSIONS_SYSTEM_H_
#define PEN_BROWSER_EXTENSIONS_SYSTEM_H_

#include <memory>
#include "base/functional/callback_forward.h"
#include "pen_browser/pen_extensions.h"

class PrefService;
namespace content { class BrowserContext; }
namespace extensions { class ExtensionSystemProvider; }

namespace pen {
class GuestDirectory;
::extensions::ExtensionSystemProvider* GetExtensionSystemFactory();
// Call after keyed-service destruction. Drain the ordered native extension
// file sequence before removing Guest's RAM tree, including DNR helper cleanup.
void RetireGuestDirectory(std::unique_ptr<GuestDirectory>);

// Owns the preferences and keyed services, outliving the native adapter and
// ending before BrowserContext's storage partitions are shut down.
class ExtensionContextServices {
 public:
  explicit ExtensionContextServices(content::BrowserContext* context);
  ~ExtensionContextServices();
  void Initialize(base::OnceCallback<void(bool)> done);
  std::unique_ptr<extensions::ExtensionsRuntime> CreateRuntime();
  PrefService* prefs();
  void Shutdown();
 private:
  class Impl;
  std::unique_ptr<Impl> impl_;
};
}  // namespace pen
#endif
