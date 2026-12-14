// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// SetOrigin
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include "pen_portal_login.h"
#include "pen_portal.h"
#include "pen_browser_context.h"
#include "pen_proxy_config.h"
#include "pen_native_keyboard.h"
#include "pen_local_keyboard_theme.h"
#include "pen_strings.h"
#include "base/command_line.h"
#include "base/functional/bind.h"
#include "base/memory/raw_ptr.h"
#include "base/memory/weak_ptr.h"
#include "base/scoped_observation.h"
#include "base/strings/utf_string_conversions.h"
#include "base/task/single_thread_task_runner.h"
#include "components/vector_icons/vector_icons.h"
#include "content/public/browser/navigation_controller.h"
#include "content/public/browser/navigation_handle.h"
#include "content/public/browser/page_navigator.h"
#include "content/public/browser/web_contents.h"
#include "content/public/browser/web_contents_delegate.h"
#include "content/public/browser/web_contents_observer.h"
#include "ui/base/metadata/metadata_impl_macros.h"
#include "ui/base/models/image_model.h"
#include "ui/views/background.h"
#include "ui/views/controls/button/image_button.h"
#include "ui/views/controls/label.h"
#include "ui/views/controls/textfield/textfield.h"
#include "ui/views/controls/webview/webview.h"
#include "ui/views/widget/widget.h"
#include "ui/views/widget/widget_delegate.h"
#include "ui/views/widget/widget_observer.h"
#include "url/origin.h"

namespace pen {
namespace {
class LoginRoot final : public views::View {
  METADATA_HEADER(LoginRoot,views::View)
 public:
  LoginRoot(bool dark,bool english,base::RepeatingClosure close,base::RepeatingClosure reload) {
    const auto colors=ChromePalette(dark);
    SetBackground(views::CreateSolidBackground(colors.page));
    title_=AddChildView(std::make_unique<views::Label>(Localized("portal_login",english)));
    title_->SetEnabledColor(colors.text);title_->SetElideBehavior(gfx::ELIDE_MIDDLE);
    close_=AddChildView(std::make_unique<views::ImageButton>(std::move(close)));
    reload_=AddChildView(std::make_unique<views::ImageButton>(std::move(reload)));
    close_->SetTooltipText(Localized("close",english));reload_->SetTooltipText(Localized("reload",english));
    close_->SetImageModel(views::Button::STATE_NORMAL,ui::ImageModel::FromVectorIcon(vector_icons::kCloseIcon,colors.text,22));
    reload_->SetImageModel(views::Button::STATE_NORMAL,ui::ImageModel::FromVectorIcon(vector_icons::kRefreshIcon,colors.text,22));
    web_=AddChildView(std::make_unique<views::WebView>());
    address_=AddChildView(std::make_unique<views::Textfield>());address_->SetVisible(false);
  }
  void SetOrigin(const GURL& url){title_->SetText(base::UTF8ToUTF16(url::Origin::Create(url).Serialize()));}
  views::WebView* web(){return web_;}
  views::Textfield* address(){return address_;}
 private:
  void Layout(PassKey) override {
    const int h=std::min(height(),height()>width()?60:40);
    close_->SetBounds(width()-h,0,h,h);reload_->SetBounds(0,0,h,h);
    title_->SetBounds(h,0,std::max(0,width()-2*h),h);
    web_->SetBounds(0,h,width(),std::max(0,height()-h));
  }
  raw_ptr<views::Label> title_;
  raw_ptr<views::ImageButton> close_,reload_;
  raw_ptr<views::WebView> web_;
  raw_ptr<views::Textfield> address_;
};
BEGIN_METADATA(LoginRoot)
END_METADATA
}
class PortalLogin::Impl final : public content::WebContentsDelegate,
    public content::WebContentsObserver,public views::WidgetObserver {
 public:
  Impl(views::Widget* parent,bool dark,bool english,base::RepeatingClosure recheck)
      :dark_(dark),english_(english),recheck_(std::move(recheck)) {if(parent)parent_.Observe(parent);}
  ~Impl() override {Close();}
  bool Show(const GURL& url, PortalRoute& route) {
    if(!route.valid || !PortalLoginUrl(url) || !parent_.IsObserving() || parent_closed_)return false;
    Close();
    const auto path=base::CommandLine::ForCurrentProcess()->GetSwitchValuePath("pen-workdir");
    // Start blocked until the guest's ProfileProxyConfig has the probe snapshot.
    context_=BrowserContext::Create(path,true,{{"proxy_mode","manual"},{"javascript_enabled","1"},
        {"cookie_policy","0"},{"site_profile","mobile"}});
    if(!context_)return false;
    std::static_pointer_cast<ProfileProxyConfig>(context_->proxy_config())->PinPortalRoute(route.config);
    automatic_recheck_=!route.one_shot;
    invalidation_=route.invalidated.Add(base::BindRepeating(&Impl::Close,weak_.GetWeakPtr()));
    auto view=std::make_unique<LoginRoot>(dark_,english_,base::BindRepeating(&Impl::RequestClose,weak_.GetWeakPtr()),
        base::BindRepeating(&Impl::Reload,weak_.GetWeakPtr()));
    root_=view.get();
    delegate_=std::make_unique<views::WidgetDelegate>();delegate_->SetContentsView(std::move(view));
    widget_=std::make_unique<views::Widget>();
    views::Widget::InitParams params(views::Widget::InitParams::CLIENT_OWNS_WIDGET);
    params.type=views::Widget::InitParams::TYPE_WINDOW_FRAMELESS;params.delegate=delegate_.get();
    params.bounds=parent_.GetSource()->GetClientAreaBoundsInScreen();params.SetParent(parent_.GetSource());
    params.name="PbNetworkLogin";widget_->Init(std::move(params));
    widget_->MakeCloseSynchronous(base::BindOnce([](base::WeakPtr<Impl> self,views::Widget::ClosedReason){if(self)self->Close();},weak_.GetWeakPtr()));
    own_.Observe(widget_.get());
    contents_=content::WebContents::Create(content::WebContents::CreateParams(context_.get()));
    contents_->SetDelegate(this);Observe(contents_.get());root_->web()->SetWebContents(contents_.get());
    keyboard_=std::make_unique<NativeKeyboard>(widget_.get(),root_->address(),contents_.get(),path,
        base::RepeatingCallback<void(std::u16string)>());
    keyboard_->SetLocalUi(dark_,{});
    SetWebContentsSiteMode(contents_.get(),SiteMode::kMobile);
    widget_->Show();contents_->GetController().LoadURLWithParams(content::NavigationController::LoadURLParams(url));
    contents_->Focus();return true;
  }
  bool IsOpen() const {return widget_ && contents_;}
  void Close() {
    if(closing_)return;
    closing_=true;invalidation_={};weak_.InvalidateWeakPtrs();Release();own_.Reset();root_=nullptr;
    if(widget_)widget_->CloseNow();
    widget_.reset();delegate_.reset();context_.reset();closing_=false;
  }
 private:
  void Release() {
    keyboard_.reset();Observe(nullptr);
    if(root_)root_->web()->SetWebContents(nullptr);
    if(contents_)contents_->SetDelegate(nullptr);
    contents_.reset();
  }
  void RequestClose() {
    base::SingleThreadTaskRunner::GetCurrentDefault()->PostTask(FROM_HERE,
      base::BindOnce([](base::WeakPtr<Impl> self){
        if(!self)return;
        const bool recheck=self->automatic_recheck_;
        auto done=self->recheck_;
        self->Close();
        if(recheck)done.Run();
      },weak_.GetWeakPtr()));
  }
  void Reload(){if(contents_)contents_->GetController().Reload(content::ReloadType::NORMAL,false);}
  void DidFinishNavigation(content::NavigationHandle* nav) override {
    if(nav->IsInPrimaryMainFrame() && nav->HasCommitted() && root_) {
      root_->SetOrigin(nav->GetURL());
      if(automatic_recheck_)recheck_.Run();
    }
  }
  void CloseContents(content::WebContents*) override {RequestClose();}
  content::WebContents* OpenURLFromTab(content::WebContents* source,const content::OpenURLParams& params,
      base::OnceCallback<void(content::NavigationHandle&)> callback) override {
    if(source!=contents_.get() || !PortalLoginUrl(params.url))return nullptr;
    auto handle=contents_->GetController().LoadURLWithParams(content::NavigationController::LoadURLParams(params));
    if(handle && callback)std::move(callback).Run(*handle);
    return contents_.get();
  }
  bool IsWebContentsCreationOverridden(content::RenderFrameHost* opener,content::SiteInstance*,
      content::mojom::WindowContainerType,const GURL&,const std::string&,const GURL& target) override {
    if(opener && content::WebContents::FromRenderFrameHost(opener)==contents_.get() &&
       opener->HasTransientUserActivation() && PortalLoginUrl(target))
      base::SingleThreadTaskRunner::GetCurrentDefault()->PostTask(FROM_HERE,base::BindOnce(
          [](base::WeakPtr<Impl> self,GURL url) {if(self && self->contents_)self->contents_->GetController().LoadURLWithParams(
            content::NavigationController::LoadURLParams(url));},weak_.GetWeakPtr(),target));
    return true;
  }
  void OnWidgetBoundsChanged(views::Widget* widget,const gfx::Rect&) override {
    if(parent_.IsObservingSource(widget) && widget_)widget_->SetBounds(widget->GetClientAreaBoundsInScreen());
  }
  void OnWidgetClosing(views::Widget* widget) override {
    if(parent_.IsObservingSource(widget)){parent_closed_=true;Close();}
  }
  void OnWidgetDestroying(views::Widget* widget) override {
    if(parent_.IsObservingSource(widget)){parent_closed_=true;parent_.Reset();Close();}
    else if(own_.IsObservingSource(widget)){Release();RequestClose();}
  }
  bool dark_,english_,closing_=false,parent_closed_=false;
  bool automatic_recheck_=false;
  base::RepeatingClosure recheck_;
  base::CallbackListSubscription invalidation_;
  std::unique_ptr<BrowserContext> context_;
  std::unique_ptr<views::WidgetDelegate> delegate_;
  std::unique_ptr<views::Widget> widget_;
  raw_ptr<LoginRoot> root_=nullptr;
  std::unique_ptr<content::WebContents> contents_;
  std::unique_ptr<NativeKeyboard> keyboard_;
  base::ScopedObservation<views::Widget,views::WidgetObserver> parent_{this},own_{this};
  base::WeakPtrFactory<Impl> weak_{this};
};
PortalLogin::PortalLogin(views::Widget* parent,bool dark,bool english,base::RepeatingClosure recheck)
    :impl_(std::make_unique<Impl>(parent,dark,english,std::move(recheck))){}
PortalLogin::~PortalLogin()=default;
bool PortalLogin::Show(const GURL& url, PortalRoute& route){return impl_->Show(url,route);}
void PortalLogin::Close(){impl_->Close();}
bool PortalLogin::IsOpen() const {return impl_->IsOpen();}
}  // namespace pen
