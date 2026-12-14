// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// PanelBounds
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.

#include "pen_extension_surface.h"

#include <algorithm>
#include <memory>
#include <string>
#include <utility>

#include "base/check.h"
#include "base/command_line.h"
#include "base/functional/bind.h"
#include "base/location.h"
#include "base/memory/raw_ptr.h"
#include "base/memory/weak_ptr.h"
#include "base/numerics/clamped_math.h"
#include "base/scoped_observation.h"
#include "base/strings/utf_string_conversions.h"
#include "base/task/single_thread_task_runner.h"
#include "components/vector_icons/vector_icons.h"
#include "content/public/browser/browser_context.h"
#include "content/public/browser/browser_thread.h"
#include "content/public/browser/navigation_controller.h"
#include "content/public/browser/navigation_handle.h"
#include "content/public/browser/page_navigator.h"
#include "content/public/browser/render_frame_host.h"
#include "content/public/browser/web_contents.h"
#include "content/public/browser/web_contents_delegate.h"
#include "extensions/browser/extension_registry.h"
#include "extensions/browser/extension_registry_observer.h"
#include "extensions/browser/view_type_utils.h"
#include "extensions/common/extension.h"
#include "pen_browser_context.h"
#include "pen_extensions_content.h"
#include "pen_native_keyboard.h"
#include "pen_strings.h"
#include "ui/base/metadata/metadata_impl_macros.h"
#include "ui/base/models/image_model.h"
#include "ui/color/color_provider_key.h"
#include "ui/gfx/geometry/rect.h"
#include "ui/gfx/geometry/size.h"
#include "ui/views/background.h"
#include "ui/views/controls/button/image_button.h"
#include "ui/views/controls/label.h"
#include "ui/views/controls/textfield/textfield.h"
#include "ui/views/controls/webview/webview.h"
#include "ui/views/view.h"
#include "ui/views/widget/widget.h"
#include "ui/views/widget/widget_delegate.h"
#include "ui/views/widget/widget_observer.h"
#include "url/gurl.h"

namespace pen {
namespace {

class SurfaceView final : public views::View {
  METADATA_HEADER(SurfaceView, views::View)

 public:
  SurfaceView(bool dark,
              const std::u16string& title,
              const std::u16string& close_label,
              base::RepeatingClosure close) {
    const SkColor background = dark ? SkColorSetRGB(41, 42, 45)
                                    : SkColorSetRGB(241, 243, 244);
    const SkColor foreground = dark ? SkColorSetRGB(232, 234, 237)
                                    : SkColorSetRGB(32, 33, 36);
    SetBackground(views::CreateSolidBackground(background));
    title_ = AddChildView(std::make_unique<views::Label>(title));
    title_->SetEnabledColor(foreground);
    title_->SetHorizontalAlignment(gfx::ALIGN_LEFT);
    close_ = AddChildView(std::make_unique<views::ImageButton>(std::move(close)));
    close_->SetTooltipText(close_label);
    close_->SetAccessibleName(close_label);
    close_->SetImageHorizontalAlignment(views::ImageButton::ALIGN_CENTER);
    close_->SetImageVerticalAlignment(views::ImageButton::ALIGN_MIDDLE);
    close_->SetBackground(views::CreateRoundedRectBackground(background, 6));
    const auto icon = ui::ImageModel::FromVectorIcon(
        vector_icons::kCloseIcon, foreground, 20);
    for (auto state : {views::Button::STATE_NORMAL, views::Button::STATE_HOVERED,
                       views::Button::STATE_PRESSED}) {
      close_->SetImageModel(state, icon);
    }
    // No implicit WebContents creation: the owner attaches an initialized one.
    web_view_ = AddChildView(std::make_unique<views::WebView>());
    address_ = AddChildView(std::make_unique<views::Textfield>());
    address_->SetFocusBehavior(views::View::FocusBehavior::NEVER);
    address_->SetVisible(false);
  }
  ~SurfaceView() override = default;

  views::WebView* web_view() { return web_view_; }
  views::Textfield* address() { return address_; }
  void SetTitle(const std::u16string& title) { title_->SetText(title); }

 private:
  void Layout(PassKey) override {
    const int header = std::min(40, height());
    const int button = std::min(40, width());
    title_->SetBounds(12, 0, std::max(0, width() - button - 16), header);
    close_->SetBounds(width() - button, 0, button, header);
    web_view_->SetBounds(0, header, width(), std::max(0, height() - header));
    // NativeKeyboard adds its own overlay child and lays that child out itself.
  }

  raw_ptr<views::Label> title_;
  raw_ptr<views::ImageButton> close_;
  raw_ptr<views::WebView> web_view_;
  raw_ptr<views::Textfield> address_;
};

BEGIN_METADATA(SurfaceView)
END_METADATA

}  // namespace

class ExtensionSurface::Impl final
    : public content::WebContentsDelegate,
      public views::WidgetObserver,
      public ::extensions::ExtensionRegistryObserver {
 public:
  Impl(content::BrowserContext* context,
       const gfx::Size& viewport,
       views::Widget* parent,
       bool dark,
       base::RepeatingCallback<void(const GURL&)> open_link)
      : viewport_(viewport), dark_(dark), open_link_(std::move(open_link)) {
    DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
    CHECK(context);
    context_ = context->GetWeakPtr();
    if (parent) {
      parent_observation_.Observe(parent);
    }
  }

  ~Impl() override { Close(); }

  bool Show(const GURL& url) {
    DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
    if (!context_ || context_->ShutdownStarted() || parent_closed_ ||
        !extensions_content::IsEnabledExtensionURL(context_.get(), url)) {
      return false;
    }
    const gfx::Rect bounds = PanelBounds(gfx::Size(300, 220));
    if (bounds.IsEmpty()) {
      return false;
    }
    Close();
    // Closing an old renderer may re-enter extension services. Revalidate after
    // teardown, and use the registry only for display data, not authorization.
    if (!context_ || context_->ShutdownStarted() || parent_closed_ ||
        !extensions_content::IsEnabledExtensionURL(context_.get(), url)) {
      return false;
    }
    auto* registry = ::extensions::ExtensionRegistry::Get(context_.get());
    const auto* extension =
        registry->enabled_extensions().GetByID(std::string(url.host()));
    if (!extension) {
      return false;
    }
    if (!registry_observation_.IsObserving()) {
      registry_observation_.Observe(registry);
    }
    requested_url_ = url;
    const auto& preferences =
        static_cast<pen::BrowserContext*>(context_.get())->preferences();
    const auto close_label =
        Localized("dismiss_tabs", Preference(preferences, "language") == "en-US");
    auto root = std::make_unique<SurfaceView>(
        dark_, base::UTF8ToUTF16(extension->name()), close_label,
        base::BindRepeating(&Impl::Close, weak_factory_.GetWeakPtr()));
    root_ = root.get();
    delegate_ = std::make_unique<views::WidgetDelegate>();
    delegate_->SetContentsView(std::move(root));
    widget_ = std::make_unique<views::Widget>();
    views::Widget::InitParams params(
        views::Widget::InitParams::CLIENT_OWNS_WIDGET);
    params.type = views::Widget::InitParams::TYPE_WINDOW_FRAMELESS;
    params.bounds = bounds;
    params.delegate = delegate_.get();
    params.name = "PenExtensionSurface";
    if (parent_observation_.IsObserving()) {
      params.SetParent(parent_observation_.GetSource());
    }
    widget_->Init(std::move(params));
    widget_->SetColorModeOverride(dark_ ? ui::ColorProviderKey::ColorMode::kDark
                                       : ui::ColorProviderKey::ColorMode::kLight);
    widget_->MakeCloseSynchronous(base::BindOnce(
        [](base::WeakPtr<Impl> self, views::Widget::ClosedReason) {
          if (self) {
            self->Close();
          }
        },
        weak_factory_.GetWeakPtr()));
    widget_observation_.Observe(widget_.get());

    contents_ = content::WebContents::Create(
        content::WebContents::CreateParams(context_.get()));
    ::extensions::SetViewType(contents_.get(),
                             ::extensions::mojom::ViewType::kExtensionPopup);
    extensions_content::AttachToWebContents(contents_.get());
    contents_->SetDelegate(this);
    root_->web_view()->SetWebContents(contents_.get());
    const gfx::Size maximum = PanelBounds(viewport_).size();
    if (maximum.height() > 40) {
      root_->web_view()->EnableSizingFromWebContents(
          gfx::Size(std::min(300, maximum.width()),
                    std::min(180, maximum.height() - 40)),
          gfx::Size(maximum.width(), maximum.height() - 40));
    }
    const auto workdir = base::CommandLine::ForCurrentProcess()->GetSwitchValuePath(
        "pen-workdir");
    if (!workdir.empty()) {
      keyboard_ = std::make_unique<NativeKeyboard>(
          widget_.get(), root_->address(), contents_.get(), workdir,
          base::RepeatingCallback<void(std::u16string)>());
      keyboard_->SetLocalUi(dark_, base::RepeatingClosure());
    }
    widget_->Show();
    contents_->GetController().LoadURLWithParams(
        content::NavigationController::LoadURLParams(url));
    contents_->Focus();
    return true;
  }

  void Close() {
    DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
    if (closing_) {
      return;
    }
    closing_ = true;
    weak_factory_.InvalidateWeakPtrs();
    ReleaseContents();
    widget_observation_.Reset();
    root_ = nullptr;
    // Close the native window synchronously before resetting its client-owned
    // Widget, so no native child outlives Home/context teardown.
    if (widget_) {
      widget_->CloseNow();
    }
    widget_.reset();
    delegate_.reset();
    requested_url_ = GURL();
    closing_ = false;
  }

 private:
  gfx::Rect PanelBounds(const gfx::Size& preferred) const {
    gfx::Rect available(viewport_);
    if (parent_observation_.IsObserving()) {
      const auto parent = parent_observation_.GetSource()
                              ->GetClientAreaBoundsInScreen();
      available = gfx::Rect(parent.origin(),
                            gfx::Size(std::min(viewport_.width(), parent.width()),
                                      std::min(viewport_.height(), parent.height())));
    }
    const gfx::Size size(std::min(available.width(), std::max(300, preferred.width())),
                         std::min(available.height(), std::max(220, preferred.height())));
    return gfx::Rect(available.x() + (available.width() - size.width()) / 2,
                     available.y() + (available.height() - size.height()) / 2,
                     size.width(), size.height());
  }

  void ReleaseContents() {
    // NativeKeyboard must detach input-method/window handlers while both the
    // native widget and its observed WebContents are still alive.
    keyboard_.reset();
    if (root_) {
      root_->web_view()->SetWebContents(nullptr);
    }
    if (contents_) {
      contents_->SetDelegate(nullptr);
      contents_.reset();
    }
  }

  void RequestClose() {
    base::SingleThreadTaskRunner::GetCurrentDefault()->PostTask(
        FROM_HERE, base::BindOnce(&Impl::Close, weak_factory_.GetWeakPtr()));
  }

  void OpenLink(const GURL& url) {
    if (context_ && !context_->ShutdownStarted() && open_link_) {
      // Copy before calling: the native owner may Close or destroy this surface.
      auto callback = open_link_;
      callback.Run(url);
    }
  }

  content::WebContents* OpenURLFromTab(
      content::WebContents* source,
      const content::OpenURLParams& params,
      base::OnceCallback<void(content::NavigationHandle&)> callback) override {
    if (source != contents_.get() || !context_ || context_->ShutdownStarted()) {
      return nullptr;
    }
    if (extensions_content::IsEnabledExtensionURL(context_.get(), params.url)) {
      requested_url_ = params.url;
      const auto* registry = ::extensions::ExtensionRegistry::Get(context_.get());
      if (const auto* extension = registry->enabled_extensions().GetByID(
              std::string(params.url.host()))) {
        root_->SetTitle(base::UTF8ToUTF16(extension->name()));
      }
      auto contents = contents_->GetWeakPtr();
      auto handle = contents_->GetController().LoadURLWithParams(
          content::NavigationController::LoadURLParams(params));
      if (handle && callback) {
        std::move(callback).Run(*handle);
      }
      return contents.get();
    }
    if (params.user_gesture && params.url.SchemeIsHTTPOrHTTPS() && open_link_) {
      base::SingleThreadTaskRunner::GetCurrentDefault()->PostTask(
          FROM_HERE, base::BindOnce(&Impl::OpenLink, weak_factory_.GetWeakPtr(),
                                    params.url));
    }
    return nullptr;
  }

  void CloseContents(content::WebContents* source) override {
    if (source == contents_.get()) {
      RequestClose();
    }
  }

  bool IsWebContentsCreationOverridden(
      content::RenderFrameHost* opener,
      content::SiteInstance* source_site_instance,
      content::mojom::WindowContainerType window_container_type,
      const GURL& opener_url,
      const std::string& frame_name,
      const GURL& target_url) override {
    // Suppress unowned child WebContents, including script-created about:blank.
    // Authorized, user-activated links use our existing auxiliary surface or
    // the native link callback; no renderer gets an opener to another window.
    if (opener && content::WebContents::FromRenderFrameHost(opener) == contents_.get() &&
        opener->HasTransientUserActivation() && context_ &&
        !context_->ShutdownStarted()) {
      if (extensions_content::IsEnabledExtensionURL(context_.get(), target_url)) {
        base::SingleThreadTaskRunner::GetCurrentDefault()->PostTask(
            FROM_HERE,
            base::BindOnce(base::IgnoreResult(&Impl::Show),
                           weak_factory_.GetWeakPtr(), target_url));
      } else if (target_url.SchemeIsHTTPOrHTTPS() && open_link_) {
        base::SingleThreadTaskRunner::GetCurrentDefault()->PostTask(
            FROM_HERE, base::BindOnce(&Impl::OpenLink, weak_factory_.GetWeakPtr(),
                                      target_url));
      }
    }
    return true;
  }

  void ResizeDueToAutoResize(content::WebContents* source,
                             const gfx::Size& size) override {
    if (source == contents_.get() && widget_) {
      widget_->SetBounds(PanelBounds(
          gfx::Size(size.width(), base::ClampAdd(size.height(), 40))));
    }
  }

  void OnWidgetClosing(views::Widget* widget) override {
    if (parent_observation_.IsObservingSource(widget)) {
      parent_closed_ = true;
      Close();
    }
  }

  void OnWidgetDestroying(views::Widget* widget) override {
    if (parent_observation_.IsObservingSource(widget)) {
      parent_closed_ = true;
      parent_observation_.Reset();
      Close();
    } else if (widget_observation_.IsObservingSource(widget)) {
      // Native teardown can precede destruction of the client-owned Widget.
      // Release the keyboard now, not after GetNativeWindow becomes invalid.
      ReleaseContents();
      RequestClose();
    }
  }

  void OnExtensionUnloaded(content::BrowserContext* context,
                           const ::extensions::Extension* extension,
                           ::extensions::UnloadedExtensionReason reason) override {
    if (context == context_.get() && contents_ &&
        !extensions_content::IsEnabledExtensionURL(context, requested_url_)) {
      Close();
    }
  }

  void OnShutdown(::extensions::ExtensionRegistry* registry) override {
    registry_observation_.Reset();
    Close();
    context_.reset();
  }

  base::WeakPtr<content::BrowserContext> context_;
  const gfx::Size viewport_;
  const bool dark_;
  const base::RepeatingCallback<void(const GURL&)> open_link_;
  bool closing_ = false;
  bool parent_closed_ = false;
  GURL requested_url_;
  std::unique_ptr<views::WidgetDelegate> delegate_;
  std::unique_ptr<views::Widget> widget_;
  raw_ptr<SurfaceView> root_ = nullptr;
  std::unique_ptr<content::WebContents> contents_;
  std::unique_ptr<NativeKeyboard> keyboard_;
  base::ScopedObservation<views::Widget, views::WidgetObserver>
      parent_observation_{this};
  base::ScopedObservation<views::Widget, views::WidgetObserver>
      widget_observation_{this};
  base::ScopedObservation<::extensions::ExtensionRegistry,
                          ::extensions::ExtensionRegistryObserver>
      registry_observation_{this};
  base::WeakPtrFactory<Impl> weak_factory_{this};
};

ExtensionSurface::ExtensionSurface(
    content::BrowserContext* context,
    const gfx::Size& viewport,
    views::Widget* parent,
    bool dark,
    base::RepeatingCallback<void(const GURL&)> open_link)
    : impl_(std::make_unique<Impl>(context, viewport, parent, dark,
                                  std::move(open_link))) {}

ExtensionSurface::~ExtensionSurface() = default;

bool ExtensionSurface::Show(const GURL& url) {
  return impl_->Show(url);
}

void ExtensionSurface::Close() {
  impl_->Close();
}

}  // namespace pen
