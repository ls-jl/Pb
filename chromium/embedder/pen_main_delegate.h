// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#ifndef PEN_BROWSER_MAIN_DELEGATE_H_
#define PEN_BROWSER_MAIN_DELEGATE_H_
#include <memory>
#include "base/files/scoped_file.h"
#include "content/public/app/content_main_delegate.h"
#include "components/memory_system/memory_system.h"

namespace content {
class ContentClient;
class ContentRendererClient;
class ContentUtilityClient;
}
namespace pen {
class BrowserClient;
class MainDelegate final : public content::ContentMainDelegate {
 public:
  MainDelegate();
  ~MainDelegate() override;
  std::optional<int> BasicStartupComplete() override;
  std::optional<int> PostEarlyInitialization(InvokedIn invoked_in) override;
  void PreSandboxStartup() override;
  content::ContentClient* CreateContentClient() override;
  content::ContentBrowserClient* CreateContentBrowserClient() override;
  content::ContentRendererClient* CreateContentRendererClient() override;
  content::ContentUtilityClient* CreateContentUtilityClient() override;
 private:
  memory_system::MemorySystem memory_system_;
  base::ScopedFD control_fd_;
  std::unique_ptr<content::ContentClient> content_client_;
  std::unique_ptr<BrowserClient> browser_client_;
  std::unique_ptr<content::ContentRendererClient> renderer_client_;
  std::unique_ptr<content::ContentUtilityClient> utility_client_;
};
}  // namespace pen
#endif
