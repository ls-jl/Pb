// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// ValidWarnings, PromptBounds
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.

#include "pen_extension_permission_prompt.h"

#include <algorithm>
#include <memory>
#include <string>
#include <utility>
#include <vector>

#include "base/check.h"
#include "base/functional/bind.h"
#include "base/memory/raw_ptr.h"
#include "base/memory/ref_counted.h"
#include "base/memory/weak_ptr.h"
#include "base/scoped_observation.h"
#include "base/strings/string_number_conversions.h"
#include "base/strings/utf_string_conversions.h"
#include "content/public/browser/browser_context.h"
#include "content/public/browser/browser_thread.h"
#include "extensions/browser/extension_registry.h"
#include "extensions/browser/extension_registry_observer.h"
#include "extensions/common/extension.h"
#include "pen_browser_context.h"
#include "pen_chrome_controls.h"
#include "pen_extensions_content.h"
#include "pen_strings.h"
#include "ui/accessibility/ax_enums.mojom.h"
#include "ui/base/accelerators/accelerator.h"
#include "ui/base/metadata/metadata_impl_macros.h"
#include "ui/base/mojom/ui_base_types.mojom-shared.h"
#include "ui/color/color_provider_key.h"
#include "ui/events/keycodes/keyboard_codes.h"
#include "ui/gfx/geometry/rect.h"
#include "ui/views/accessibility/view_accessibility.h"
#include "ui/views/background.h"
#include "ui/views/border.h"
#include "ui/views/controls/button/md_text_button.h"
#include "ui/views/controls/label.h"
#include "ui/views/controls/scroll_view.h"
#include "ui/views/view.h"
#include "ui/views/widget/widget.h"
#include "ui/views/widget/widget_delegate.h"
#include "ui/views/widget/widget_observer.h"

namespace pen {
namespace {

// Reject excessive input rather than hide/truncate any requested permission.
bool ValidWarnings(const std::vector<std::u16string>& permissions) {
  if (permissions.empty() || permissions.size() > 128) {
    return false;
  }
  size_t total = 0;
  for (const auto& permission : permissions) {
    if (permission.empty() || permission.size() > 4096 ||
        permission.find(u'\0') != std::u16string::npos) {
      return false;
    }
    total += permission.size();
    if (total > 32768) {
      return false;
    }
  }
  return true;
}

gfx::Rect PromptBounds(views::Widget* parent) {
  gfx::Rect available = parent->GetClientAreaBoundsInScreen();
  if (available.width() >= 256 && available.height() >= 216) {
    available.Inset(8);
  }
  // Keep the actions and a scrollable warning viewport visible, or deny.
  if (available.width() < 240 || available.height() < 200) {
    return gfx::Rect();
  }
  const int width = std::min(380, available.width());
  const int height = std::min(320, available.height());
  return gfx::Rect(available.x() + (available.width() - width) / 2,
                   available.y() + (available.height() - height) / 2,
                   width, height);
}

class PermissionPromptView final : public views::View {
  METADATA_HEADER(PermissionPromptView, views::View)

 public:
  PermissionPromptView(const std::u16string& name,
                       const std::vector<std::u16string>& permissions,
                       bool dark,
                       bool english,
                       base::RepeatingClosure accept,
                       base::RepeatingClosure deny)
      : deny_action_(std::move(deny)) {
    const SkColor foreground = dark ? SkColorSetRGB(232, 234, 237)
                                    : SkColorSetRGB(32, 33, 36);
    const SkColor surface = dark ? SkColorSetRGB(60, 64, 67) : SK_ColorWHITE;
    SetBackground(views::CreateRoundedRectBackground(surface, 8));
    SetBorder(views::CreateRoundedRectBorder(1, 8, ChromeOutlineColor(dark)));
    GetViewAccessibility().SetRole(ax::mojom::Role::kDialog);
    GetViewAccessibility().SetName(name);

    title_ = AddChildView(std::make_unique<views::Label>(name));
    title_->SetEnabledColor(foreground);
    title_->SetMultiLine(true);
    title_->SetMaxLines(2);
    title_->SetTooltipText(name);
    title_->SetHorizontalAlignment(gfx::ALIGN_LEFT);
    const std::u16string question = english
        ? u"Allow these additional permissions?"
        : u"\u5141\u8bb8\u4ee5\u4e0b\u989d\u5916\u6743\u9650\uff1f";
    question_ = AddChildView(std::make_unique<views::Label>(question));
    question_->SetEnabledColor(foreground);
    question_->SetMultiLine(true);
    question_->SetHorizontalAlignment(gfx::ALIGN_LEFT);

    scroll_ = AddChildView(std::make_unique<views::ScrollView>(
        views::ScrollView::ScrollWithLayers::kEnabled));
    scroll_->SetBackgroundColor(surface);
    scroll_->SetHorizontalScrollBarMode(
        views::ScrollView::ScrollBarMode::kDisabled);
    scroll_->SetFocusBehavior(views::View::FocusBehavior::ALWAYS);
    std::u16string text;
    for (size_t i = 0; i < permissions.size(); ++i) {
      if (i) {
        text += u"\n\n";
      }
      text += base::NumberToString16(i + 1) + u". " + permissions[i];
    }
    auto warnings = std::make_unique<views::Label>(text);
    warnings_ = warnings.get();
    warnings_->SetEnabledColor(foreground);
    warnings_->SetMultiLine(true);
    warnings_->SetAllowCharacterBreak(true);
    warnings_->SetHorizontalAlignment(gfx::ALIGN_LEFT);
    scroll_->SetContents(std::move(warnings));

    deny_ = AddChildView(std::make_unique<views::MdTextButton>(
        deny_action_, Localized("capture_deny", english)));
    accept_ = AddChildView(std::make_unique<views::MdTextButton>(
        std::move(accept), Localized("confirm", english)));
    for (auto* button : {deny_.get(), accept_.get()}) {
      StyleChromeAction(button);
      button->SetCornerRadius(8);
      button->SetEnabledTextColors(foreground);
      button->SetBgColorOverrideDeprecated(surface);
    }
    accept_->SetBgColorOverrideDeprecated(SkColorSetRGB(26, 115, 232));
    accept_->SetEnabledTextColors(SK_ColorWHITE);
    AddAccelerator(ui::Accelerator(ui::VKEY_ESCAPE, ui::EF_NONE));
  }
  ~PermissionPromptView() override = default;

  views::View* deny_button() { return deny_; }

 private:
  void Layout(PassKey) override {
    const int width = std::max(0, this->width() - 24);
    title_->SetBounds(12, 12, width, 40);
    question_->SetBounds(12, 56, width, 40);
    scroll_->SetBounds(12, 104, width, std::max(0, height() - 168));
    warnings_->SizeToFit(std::max(1, width - 20));
    const int button_width = std::max(0, (width - 8) / 2);
    deny_->SetBounds(12, height() - 52, button_width, 40);
    accept_->SetBounds(20 + button_width, height() - 52,
                       width - button_width - 8, 40);
  }

  bool AcceleratorPressed(const ui::Accelerator& accelerator) override {
    if (accelerator.key_code() != ui::VKEY_ESCAPE) {
      return false;
    }
    // The callback can destroy this view and its native widget.
    auto deny = deny_action_;
    deny.Run();
    return true;
  }

  const base::RepeatingClosure deny_action_;
  raw_ptr<views::Label> title_;
  raw_ptr<views::Label> question_;
  raw_ptr<views::ScrollView> scroll_;
  raw_ptr<views::Label> warnings_;
  raw_ptr<views::MdTextButton> deny_;
  raw_ptr<views::MdTextButton> accept_;
};

BEGIN_METADATA(PermissionPromptView)
END_METADATA

}  // namespace

// A callback may destroy the public owner from inside Show/Complete. Keep the
// UI-thread-only implementation alive through those stacks, not the dialog.
class ExtensionPermissionPrompt::Impl final
    : public base::RefCounted<Impl>,
      public views::WidgetObserver,
      public ::extensions::ExtensionRegistryObserver {
 public:
  Impl() = default;

  bool Show(views::Widget* parent,
            content::BrowserContext* context,
            const std::string& extension_id,
            const std::vector<std::u16string>& permissions,
            base::OnceCallback<void(bool)> callback) {
    DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
    scoped_refptr<Impl> keep_alive(this);
    if (!callback) {
      return false;
    }
    if (shutdown_ || callback_ || completing_ || !parent || !context ||
        context->ShutdownStarted() || parent->IsClosed() ||
        !parent->GetNativeWindow() || !parent->IsVisible() ||
        !ValidWarnings(permissions)) {
      std::move(callback).Run(false);
      return false;
    }
    auto* registry = ::extensions::ExtensionRegistry::Get(context);
    const auto* extension =
        registry->enabled_extensions().GetByID(extension_id);
    const gfx::Rect bounds = PromptBounds(parent);
    if (!extension || bounds.IsEmpty() ||
        !extensions_content::IsEnabledExtensionURL(context, extension->url())) {
      std::move(callback).Run(false);
      return false;
    }

    context_ = context->GetWeakPtr();
    extension_ = extension;
    callback_ = std::move(callback);
    opening_ = true;
    cancelled_ = false;
    parent_observation_.Observe(parent);
    registry_observation_.Observe(registry);
    const auto request = weak_factory_.GetWeakPtr();
    const bool dark =
        parent->GetColorMode() == ui::ColorProviderKey::ColorMode::kDark;
    const auto& preferences =
        static_cast<pen::BrowserContext*>(context)->preferences();
    const bool english = Preference(preferences, "language") == "en-US";
    const auto title = base::UTF8ToUTF16(extension->name());
    auto root = std::make_unique<PermissionPromptView>(
        title, permissions, dark, english,
        base::BindRepeating(&Impl::Complete, request, true),
        base::BindRepeating(&Impl::Complete, request, false));
    auto* deny = root->deny_button();
    delegate_ = std::make_unique<views::WidgetDelegate>();
    delegate_->SetTitle(title);
    delegate_->SetModalType(ui::mojom::ModalType::kWindow);
    delegate_->SetFocusTraversesOut(false);
    delegate_->SetInitiallyFocusedView(deny);
    delegate_->SetContentsView(std::move(root));
    widget_ = std::make_unique<views::Widget>();
    views::Widget::InitParams params(
        views::Widget::InitParams::CLIENT_OWNS_WIDGET);
    params.type = views::Widget::InitParams::TYPE_WINDOW_FRAMELESS;
    params.name = "PenExtensionPermissionPrompt";
    params.bounds = bounds;
    params.delegate = delegate_.get();
    params.SetParent(parent);
    widget_->Init(std::move(params));
    widget_->SetColorModeOverride(
        dark ? ui::ColorProviderKey::ColorMode::kDark
             : ui::ColorProviderKey::ColorMode::kLight);
    widget_->MakeCloseSynchronous(base::BindOnce(
        [](base::WeakPtr<Impl> self, views::Widget::ClosedReason) {
          if (self) {
            self->Complete(false);
          }
        }, request));
    widget_->Show();
    if (!cancelled_ && !shutdown_) {
      deny->RequestFocus();
    }
    opening_ = false;
    if (cancelled_ || shutdown_) {
      Complete(false);
      return false;
    }
    return true;
  }

  void Complete(bool accepted) {
    DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
    scoped_refptr<Impl> keep_alive(this);
    if (opening_ || completing_) {
      // Never destroy a widget from inside its initialization/show stack. Any
      // action during opening denies; cancellation during teardown wins too.
      cancelled_ = true;
      return;
    }
    if (!callback_) {
      return;
    }
    const bool was_visible = widget_ && widget_->IsVisible();
    completing_ = true;
    auto callback = std::move(callback_);
    weak_factory_.InvalidateWeakPtrs();
    auto widget = std::move(widget_);
    auto delegate = std::move(delegate_);
    if (widget) {
      widget->CloseNow();
      widget.reset();
    }
    delegate.reset();

    // Keep observing until native teardown finishes: focus/window callbacks
    // can unload the extension, destroy the owner, or begin context shutdown.
    // None of those may turn an interrupted acceptance into a grant decision.
    bool allowed = accepted && was_visible && !cancelled_ && !shutdown_ &&
        context_ && !context_->ShutdownStarted() && extension_ &&
        parent_observation_.IsObserving() &&
        !parent_observation_.GetSource()->IsClosed() &&
        parent_observation_.GetSource()->IsVisible() &&
        registry_observation_.IsObserving();
    if (allowed) {
      allowed = registry_observation_.GetSource()->enabled_extensions().GetByID(
                    extension_->id()) == extension_.get() &&
          extensions_content::IsEnabledExtensionURL(context_.get(),
                                                    extension_->url());
    }

    // No active callback/widget or observations remain when caller code runs.
    parent_observation_.Reset();
    registry_observation_.Reset();
    context_.reset();
    extension_.reset();
    completing_ = false;
    std::move(callback).Run(allowed);
  }

  void Shutdown() {
    scoped_refptr<Impl> keep_alive(this);
    shutdown_ = true;
    Complete(false);
  }

 private:
  friend class base::RefCounted<Impl>;
  ~Impl() override {
    CHECK(!callback_);
    CHECK(!widget_);
  }

  void OnWidgetClosing(views::Widget* widget) override {
    Complete(false);
  }

  void OnWidgetDestroying(views::Widget* widget) override {
    parent_observation_.Reset();
    Complete(false);
  }

  void OnWidgetVisibilityChanged(views::Widget* widget, bool visible) override {
    if (!visible) {
      Complete(false);
    }
  }

  void OnWidgetBoundsChanged(views::Widget* parent,
                             const gfx::Rect& new_bounds) override {
    if (opening_) {
      cancelled_ = true;
      return;
    }
    if (widget_) {
      const auto bounds = PromptBounds(parent);
      if (bounds.IsEmpty()) {
        Complete(false);
      } else {
        widget_->SetBounds(bounds);
      }
    }
  }

  void OnExtensionUnloaded(
      content::BrowserContext* context,
      const ::extensions::Extension* extension,
      ::extensions::UnloadedExtensionReason reason) override {
    if (context == context_.get() && extension_.get() == extension) {
      Complete(false);
    }
  }

  void OnShutdown(::extensions::ExtensionRegistry* registry) override {
    registry_observation_.Reset();
    Complete(false);
  }

  bool shutdown_ = false;
  bool opening_ = false;
  bool completing_ = false;
  bool cancelled_ = false;
  base::WeakPtr<content::BrowserContext> context_;
  scoped_refptr<const ::extensions::Extension> extension_;
  base::OnceCallback<void(bool)> callback_;
  std::unique_ptr<views::WidgetDelegate> delegate_;
  std::unique_ptr<views::Widget> widget_;
  base::ScopedObservation<views::Widget, views::WidgetObserver>
      parent_observation_{this};
  base::ScopedObservation<::extensions::ExtensionRegistry,
                          ::extensions::ExtensionRegistryObserver>
      registry_observation_{this};
  base::WeakPtrFactory<Impl> weak_factory_{this};
};

ExtensionPermissionPrompt::ExtensionPermissionPrompt()
    : impl_(base::MakeRefCounted<Impl>()) {}

ExtensionPermissionPrompt::~ExtensionPermissionPrompt() {
  impl_->Shutdown();
}

bool ExtensionPermissionPrompt::Show(
    views::Widget* parent,
    content::BrowserContext* context,
    const std::string& extension_id,
    const std::vector<std::u16string>& permissions,
    base::OnceCallback<void(bool)> callback) {
  return impl_->Show(parent, context, extension_id, permissions,
                      std::move(callback));
}

void ExtensionPermissionPrompt::Close() {
  impl_->Complete(false);
}

}  // namespace pen
