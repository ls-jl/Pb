// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#ifndef PEN_BROWSER_MAIN_PARTS_H_
#define PEN_BROWSER_MAIN_PARTS_H_
#include <memory>
#include <string>
#include "base/files/file_descriptor_watcher_posix.h"
#include "base/files/scoped_file.h"
#include "pen_control.h"
#include "content/public/browser/browser_main_parts.h"
#include "base/memory/weak_ptr.h"
#include "base/task/sequenced_task_runner.h"
#include "base/files/file_path.h"
#include "base/functional/callback.h"

namespace display { class Screen; }
namespace content { class BrowserContext; class RenderFrameHost; }
class GURL;
namespace views { class ViewsDelegate; class LayoutProvider; }
namespace wm { class WMState; }
namespace url { class Origin; }
namespace pen {
struct CaptureRequestKey;
class BrowserContext;
class Window;
class BrowserStore;
struct BrowserSnapshot;
class BrowserMainParts final : public content::BrowserMainParts {
 public:
  explicit BrowserMainParts(base::ScopedFD control = {},
      base::OnceCallback<void(base::FilePath)> shader_cache_ready = {});
  ~BrowserMainParts() override;
  int PreEarlyInitialization() override;
  void PostCreateThreads() override;
  int PreMainMessageLoopRun() override;
  void WillRunMainMessageLoop(std::unique_ptr<base::RunLoop>&) override;
  void PostMainMessageLoopRun() override;
  void PostDestroyThreads() override;
  content::BrowserContext* GetContext();
  bool ArmDeferredPopup(content::RenderFrameHost*, const GURL&, bool eligible);
  base::WeakPtr<BrowserMainParts> GetWeakPtr();
  void CaptureDeviceClosed(const CaptureRequestKey&, unsigned, const url::Origin&);
 private:
  void PrepareStartupState();
  void OnControlReadable();
  base::OnceCallback<void(base::FilePath)> shader_cache_ready_;
  std::unique_ptr<BrowserSnapshot> startup_state_;
  base::FilePath startup_directory_;
  base::FilePath shader_cache_root_;
  std::string startup_error_;
  int panel_width_ = 960;
  int panel_height_ = 266;
  bool startup_prepared_ = false;
  base::ScopedFD control_fd_;
  std::unique_ptr<base::FileDescriptorWatcher> fd_watcher_;
  std::unique_ptr<base::FileDescriptorWatcher::Controller> control_watcher_;
  std::unique_ptr<ControlDecoder> control_decoder_;
  std::unique_ptr<BrowserContext> context_;
  std::unique_ptr<Window> window_;
  std::shared_ptr<BrowserStore> store_;
  scoped_refptr<base::SequencedTaskRunner> store_io_;
  std::unique_ptr<wm::WMState> wm_state_;
  std::unique_ptr<display::Screen> screen_;
  std::unique_ptr<views::ViewsDelegate> views_delegate_;
  std::unique_ptr<views::LayoutProvider> layout_provider_;
  bool pressure_active_ = false;
  base::WeakPtrFactory<BrowserMainParts> weak_factory_{this};
};
}  // namespace pen
#endif
