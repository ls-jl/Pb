// Copyright (c) 2026 ls-jl.
// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
//
// 本文件是 Pb 项目的一部分。
// 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
//
// This file is part of Pb.
// Choose GNU AGPL version 3 only, or separate written authorization
// from the applicable rightsholder(s), limited to the rights expressly granted.
//
// 第三方材料仍适用其原有许可。
// Third-party materials remain under their respective licenses.
// Real Window methods/state machine; Content, UI, task and callback boundaries mocked.
#include "pen_internal_history.h"
#include <algorithm>
#include <cassert>
#include <deque>
#include <functional>
#include <memory>
#include <sstream>
#include <string>
#include <utility>
#include <vector>
#include "pen_tab_departure.h"
#include "pen_preferences.h"
#include "pen_ui_model.h"
#define FROM_HERE 0
static std::ostringstream log_stream;
#define LOG(level) log_stream
namespace base {
template<class T> struct WeakPtr {
  T* ptr=nullptr;std::weak_ptr<int> life;
  T* get() const {return life.expired()?nullptr:ptr;}
  explicit operator bool() const {return get()!=nullptr;}
  T* operator->() const {assert(get());return get();}
  T& operator*() const {assert(get());return *get();}
};
template<class T> struct WeakFactory {
  T* owner;std::shared_ptr<int> life=std::make_shared<int>(1);
  WeakPtr<T> GetWeakPtr() {return {owner,life};}
  void InvalidateWeakPtrs() {life.reset();}
};
template<class> class OnceCallback;
template<class R,class... Args> class OnceCallback<R(Args...)> {
 public:
  OnceCallback()=default;
  template<class F> OnceCallback(F f):function_(std::move(f)) {}
  OnceCallback(OnceCallback&&)=default;
  OnceCallback& operator=(OnceCallback&&)=default;
  OnceCallback(const OnceCallback&)=delete;
  explicit operator bool() const {return bool(function_);}
  R Run(Args... args) {assert(function_);auto fn=std::move(function_);return fn(args...);}
 private:std::function<R(Args...)> function_;
};
static std::deque<std::function<void()>> tasks;
template<class Fn,class... Args> auto BindOnce(Fn fn,Args... args) {
  return [fn=std::move(fn),...args=std::move(args)]() mutable {fn(args...);};
}
template<class T,class... Args> auto BindOnce(void (T::*fn)(Args...),WeakPtr<T> owner,Args... args) {
  return [fn,owner,args...]{if(owner)std::invoke(fn,owner.get(),args...);};
}
int Seconds(int seconds) {return seconds;}
std::u16string UTF8ToUTF16(const std::string& text) {return {text.begin(),text.end()};}
std::string UTF16ToUTF8(const std::u16string& text) {return {text.begin(),text.end()};}
struct OneShotTimer {
  std::function<void()> callback;
  template<class T> void Start(int,int delay,T* owner,void(T::*fn)()) {
    assert(delay==8);callback=[owner,fn]{std::invoke(fn,owner);};
  }
  void Stop(){callback={};}
  void Fire(){assert(callback);auto task=std::move(callback);task();}
};
class SingleThreadTaskRunner {
 public:
  static SingleThreadTaskRunner* GetCurrentDefault() {static SingleThreadTaskRunner runner;return &runner;}
  template<class F> void PostTask(int,F f) {tasks.emplace_back(std::move(f));}
};
static void drain() {while(!tasks.empty()){auto fn=std::move(tasks.front());tasks.pop_front();fn();}}
}
enum class WindowOpenDisposition {CURRENT_TAB,NEW_FOREGROUND_TAB,NEW_BACKGROUND_TAB,NEW_POPUP,NEW_WINDOW,OFF_THE_RECORD,SAVE_TO_DISK};
class GURL {
 public:
  GURL(std::string v="about:blank"):value_(std::move(v)) {}
  bool is_valid() const {return !value_.empty();}
  bool is_empty() const {return value_.empty();}
  bool IsAboutBlank() const {return value_=="about:blank";}
  bool SchemeIsHTTPOrHTTPS() const {return value_.starts_with("http://")||value_.starts_with("https://");}
  bool SchemeIsFile() const {return value_.starts_with("file://");}
  bool SchemeIs(const char* scheme) const {return value_.starts_with(std::string(scheme)+":");}
  std::string spec() const {return value_;}
 private:std::string value_;
};
namespace blink::mojom {struct WindowFeatures {};}
namespace content {
using GlobalRenderFrameHostId=int;
class WebContents;
struct RenderFrameHost {
  WebContents* contents;
  GlobalRenderFrameHostId id;
  GlobalRenderFrameHostId GetGlobalId() const {return id;}
};
struct BrowserContext {};
struct SiteInstance {};
namespace mojom {enum class WindowContainerType { kNormal };}
struct FrameTreeNodeId {int value=-1;bool operator==(const FrameTreeNodeId&) const=default;};
struct OpenURLParams {
  GURL url;WindowOpenDisposition disposition=WindowOpenDisposition::NEW_FOREGROUND_TAB;
  std::string post_data,extra_headers,initiator_origin;
  FrameTreeNodeId frame_tree_node_id{99};
};
struct NavigationHandle {
  GURL url;
  bool primary=true,committed=true,error=false,same=false;
  bool IsInPrimaryMainFrame() const {return primary;}
  bool HasCommitted() const {return committed;}
  bool IsErrorPage() const {return error;}
  bool IsSameDocument() const {return same;}
  bool ShouldUpdateHistory() const {return true;}
  const GURL& GetURL() const {return url;}
};
enum PageType {PAGE_TYPE_NORMAL,PAGE_TYPE_ERROR};
struct NavigationEntry {
  GURL url;
  PageType page=PAGE_TYPE_NORMAL;
  int id=1;
  const GURL& GetURL() const {return url;}
  PageType GetPageType() const {return page;}
  int GetUniqueID() const {return id;}
};
class NavigationController {
 public:
  static constexpr bool UA_OVERRIDE_TRUE=true;
  struct LoadURLParams {
    explicit LoadURLParams(const OpenURLParams& p):original(p),frame_tree_node_id(p.frame_tree_node_id) {}
    OpenURLParams original;FrameTreeNodeId frame_tree_node_id;bool override_user_agent=false;
  };
  std::vector<LoadURLParams> loads;
  std::optional<NavigationEntry> last;
  NavigationEntry* GetLastCommittedEntry(){return last ? &*last : nullptr;}
  base::WeakPtr<NavigationHandle> LoadURLWithParams(const LoadURLParams& params) {
    loads.push_back(params);handle_=std::make_unique<NavigationHandle>(NavigationHandle{params.original.url});
    life_=std::make_shared<int>(1);return {handle_.get(),life_};
  }
 private:
  std::unique_ptr<NavigationHandle> handle_;
  std::shared_ptr<int> life_;
};
class WebContents {
 public:
  static inline unsigned live=0;
  WebContents(){++live;}
  ~WebContents(){--live;}
  bool crashed=false,needs_before=true;unsigned before_requests=0;
  BrowserContext* context=nullptr;
  RenderFrameHost* opener=nullptr;
  bool hidden=false,muted=false,focused=false;
  int ua=0;
  pen::SiteMode site_mode=pen::SiteMode::kMobile;
  unsigned preference_updates=0;
  static WebContents* FromRenderFrameHost(RenderFrameHost* host){return host->contents;}
  BrowserContext* GetBrowserContext() const {return context;}
  RenderFrameHost* GetOpener() const {return opener;}
  void SetDelegate(void*){}
  void WasHidden(){hidden=true;}
  void SetAudioMuted(bool value){muted=value;}
  int GetUserAgentOverride() const{return ua;}
  void SetUserAgentOverride(int value,bool){ua=value;}
  void NotifyPreferencesChanged(){++preference_updates;}
  std::u16string GetTitle() const{return u"Player";}
  void Focus(){focused=true;}
  base::WeakPtr<WebContents> GetWeakPtr() {return {this,life_};}
  bool IsCrashed() const {return crashed;}
  bool NeedToFireBeforeUnloadOrUnloadEvents() const {return needs_before;}
  void DispatchBeforeUnload(bool automatic) {assert(!automatic);++before_requests;}
  NavigationController& GetController() {return controller;}
  NavigationController controller;
 private:std::shared_ptr<int> life_=std::make_shared<int>(1);
};
}
namespace pen {
void SetWebContentsSiteMode(content::WebContents* contents,SiteMode value) {contents->site_mode=value;}
SiteMode WebContentsSiteMode(content::WebContents* contents) {return contents->site_mode;}
PRODUCTION_REQUEST
struct StoredTab {int64_t id=0;std::string url;bool active=false;std::string title;};
struct Snapshot {
  std::vector<StoredTab> tabs{{1,"https://old.test/",true,"Opener"}};
  int64_t next_tab_id=2;
  struct {int id=1;Preferences settings;} profile;
};
class Window {
 public:
  Window():weak_factory_{this} {}
  ~Window(){weak_factory_.InvalidateWeakPtrs();tab_departure_.Cancel();}
  bool closing_=false,exiting_=false,tabs_open_=false;
  int pending_restart_=0;size_t active_tab_=0,pending_popups_=0;
  uint64_t tab_document_epoch_=1,close_epoch_=0,navigation_epoch_=0;
  uint64_t deferred_popup_sequence_=0;
  std::optional<content::GlobalRenderFrameHostId> deferred_popup_ticket_,deferred_popup_creation_;
  std::unique_ptr<content::BrowserContext> context_=std::make_unique<content::BrowserContext>();
  std::unique_ptr<content::WebContents> deferred_popup_,live_popup_opener_;
  base::OneShotTimer deferred_popup_timeout_;
  struct DeferredPopupObserver {
    DeferredPopupObserver(content::WebContents* child,base::WeakPtr<Window> window,uint64_t sequence)
        :child_(child),window_(window),sequence_(sequence){}
    void DidFinishNavigation(content::NavigationHandle*);
    content::WebContents* web_contents(){return child_;}
    content::WebContents* child_;
    base::WeakPtr<Window> window_;
    uint64_t sequence_;
  };
  std::unique_ptr<DeferredPopupObserver> deferred_popup_observer_;
  struct Field {std::u16string text;void SetText(std::u16string value){text=std::move(value);}};
  std::unique_ptr<Field> address_=std::make_unique<Field>();
  TabDeparture tab_departure_;
  InternalHistory internal_history_;
  TabSiteModes tab_site_modes_;
  Snapshot state_;
  std::unique_ptr<content::WebContents> contents_=std::make_unique<content::WebContents>();
  base::WeakFactory<Window> weak_factory_;
  unsigned creations=0,updates=0,captures=0,extension_events=0,visits=0;
  std::vector<std::string> saves;
  void CreateContents(std::unique_ptr<content::WebContents> replacement=nullptr){
    CancelDeferredPopup();++creations;tab_departure_.Cancel();++tab_document_epoch_;
    live_popup_opener_.reset();
    if(replacement){live_popup_opener_=std::move(contents_);live_popup_opener_->WasHidden();live_popup_opener_->SetAudioMuted(true);}
    contents_=replacement ? std::move(replacement) : std::make_unique<content::WebContents>();
  }
  void RestoreTab(){content::OpenURLParams params;params.url=GURL(state_.tabs[active_tab_].url);contents_->GetController().LoadURLWithParams(content::NavigationController::LoadURLParams(params));}
  void CaptureTab(){++captures;}
  void QueueVisit(bool create){assert(create);++visits;}
  void Persist(const char* why){saves.emplace_back(why);}
  void UpdateToolbar(){++updates;}
  void UpdatePermissionStatus(){}
  void ToggleTabs(){tabs_open_=!tabs_open_;}
  void ClosePanel(){tabs_open_=false;}
  void RebuildTabs(){}
  void NotifyExtensionTabsChanged(){++extension_events;}
  std::string home="https://home.test/";
  std::string Home() const {return home;}
  void RequestTabChange(TabChange);
  void PostTabChange(TabChange);
  void ApplyTabChange(TabChange);
  void BeforeUnloadFired(content::WebContents*,bool,bool*);
  void CloseContents(content::WebContents*);
  bool CanStageDeferredPopup(content::RenderFrameHost*,const GURL&) const;
  bool ArmDeferredPopup(content::RenderFrameHost*,const GURL&,bool);
  bool IsWebContentsCreationOverridden(content::RenderFrameHost*,content::SiteInstance*,
      content::mojom::WindowContainerType,const GURL&,const std::string&,const GURL&);
  content::WebContents* AddNewContents(content::WebContents*,std::unique_ptr<content::WebContents>,
      const GURL&,WindowOpenDisposition,const blink::mojom::WindowFeatures&,bool,bool*);
  void CancelDeferredPopup();
  void PresentDeferredPopup(uint64_t,int,bool);
  void DidStartNavigation(content::NavigationHandle*);
  content::WebContents* OpenURLFromTab(content::WebContents*,const content::OpenURLParams&,
      base::OnceCallback<void(content::NavigationHandle&)>);
  content::WebContents* OpenURLWithSiteMode(content::WebContents*,const content::OpenURLParams&,
      base::OnceCallback<void(content::NavigationHandle&)>,SiteMode);
  SiteMode EffectiveSiteMode() const;
};
PRODUCTION_OPEN
PRODUCTION_INHERITED_OPEN
PRODUCTION_SITE_MODE
PRODUCTION_POST
PRODUCTION_CHANGE
PRODUCTION_BEFORE
PRODUCTION_CLOSED
PRODUCTION_APPLY
PRODUCTION_CAN_STAGE
PRODUCTION_ARM
PRODUCTION_OVERRIDE
PRODUCTION_ADD
PRODUCTION_CANCEL
PRODUCTION_PRESENT
PRODUCTION_BEGIN_NAV
PRODUCTION_OBSERVER
struct Completion final : TabChangeCompletion {
  Completion(Window* owner,unsigned* success,unsigned* cancelled,bool* valid)
      :owner(owner),success(success),cancelled(cancelled),valid(valid) {}
  ~Completion() override {if(!finished)++*cancelled;}
  bool CanApply() const override {return *valid;}
  void Succeeded(int64_t id) override {
    assert(!finished && owner->state_.tabs[owner->active_tab_].id==id);
    assert(owner->creations==1 && owner->extension_events==1);
    finished=true;++*success;
  }
  Window* owner;unsigned* success;unsigned* cancelled;bool* valid;bool finished=false;
};
}

int main(){
  using namespace pen;
  constexpr auto kNormal=content::mojom::WindowContainerType::kNormal;
  auto override_popup=[](Window& w,content::RenderFrameHost& frame,const GURL& target) {
    return w.IsWebContentsCreationOverridden(&frame,nullptr,kNormal,GURL("https://old.test/"),"player",target);
  };
  auto child_for=[](Window& w,content::RenderFrameHost& opener) {
    auto child=std::make_unique<content::WebContents>();
    child->opener=&opener;
    child->context=w.context_.get();
    return child;
  };
  {
    Window w;
    content::RenderFrameHost opener{w.contents_.get(),1},other_frame{w.contents_.get(),2};
    const GURL blank;
    bool blocked=false;
    assert(!w.ArmDeferredPopup(&opener,blank,false));
    assert(override_popup(w,opener,blank));
    assert(!w.AddNewContents(w.contents_.get(),child_for(w,opener),blank,
        WindowOpenDisposition::NEW_POPUP,{},true,&blocked) && blocked);
    assert(!w.ArmDeferredPopup(&opener,GURL("https://player.test/"),true));
    assert(w.ArmDeferredPopup(&opener,blank,true));
    assert(override_popup(w,other_frame,blank));
    assert(override_popup(w,opener,blank));
    assert(w.ArmDeferredPopup(&opener,blank,true));
    assert(!override_popup(w,opener,blank));
    assert(override_popup(w,opener,blank));
    assert(!w.AddNewContents(w.contents_.get(),child_for(w,other_frame),blank,
        WindowOpenDisposition::NEW_POPUP,{},true,&blocked) && blocked);
    w.contents_->ua=73;
    w.tab_site_modes_.Set(1,SiteMode::kDesktop);
    auto child=child_for(w,opener);
    auto* child_ptr=child.get();
    assert(w.AddNewContents(w.contents_.get(),std::move(child),blank,
        WindowOpenDisposition::NEW_POPUP,{},true,&blocked)==child_ptr && !blocked);
    assert(child_ptr->hidden && child_ptr->muted && child_ptr->ua==73);
    assert(child_ptr->site_mode==SiteMode::kDesktop && child_ptr->preference_updates==1);
    w.tab_site_modes_.Set(1,SiteMode::kMobile);
    assert(w.state_.tabs.size()==1 && w.saves.empty());
    for (const auto& nav : {content::NavigationHandle{blank},
        content::NavigationHandle{GURL("https://player.test/iframe"),false},
        content::NavigationHandle{GURL("https://player.test/error"),true,true,true}})
    {
      auto copy=nav;
      w.deferred_popup_observer_->DidFinishNavigation(&copy);
      assert(base::tasks.empty());
    }
    content::NavigationHandle nav{GURL("https://player.test/ready")};
    child_ptr->controller.last=content::NavigationEntry{nav.url};
    w.deferred_popup_observer_->DidFinishNavigation(&nav);
    child_ptr->controller.last=content::NavigationEntry{nav.url,content::PAGE_TYPE_ERROR};
    base::drain();
    assert(w.state_.tabs.size()==1 && w.saves.empty());
    child_ptr->controller.last=content::NavigationEntry{nav.url};
    w.deferred_popup_observer_->DidFinishNavigation(&nav);
    child_ptr->controller.last=content::NavigationEntry{nav.url,content::PAGE_TYPE_NORMAL,2};
    base::drain();
    assert(w.state_.tabs.size()==1 && w.saves.empty());
    w.deferred_popup_observer_->DidFinishNavigation(&nav);
    base::drain();
    assert(w.contents_.get()==child_ptr && child_ptr->focused && !child_ptr->muted);
    assert(child_ptr->controller.loads.empty() && w.live_popup_opener_.get()==opener.contents);
    assert(w.live_popup_opener_->hidden && w.live_popup_opener_->muted);
    assert(w.state_.tabs.back().url=="https://player.test/ready" && w.state_.tabs.front().url=="https://old.test/");
    assert(w.state_.tabs.back().active && !w.state_.tabs.front().active && w.saves.size()==1);
    assert(w.EffectiveSiteMode()==SiteMode::kDesktop);
    assert(w.state_.tabs.back().title=="Player" && w.visits==1);
    w.CloseContents(child_ptr);
    base::drain();
    assert(w.state_.tabs.size()==1 && !w.live_popup_opener_);
    assert(w.tab_site_modes_.Resolve(2,SiteMode::kMobile)==SiteMode::kMobile);
  }
  for(unsigned reason=0;reason<4;++reason){
    Window w;
    content::RenderFrameHost opener{w.contents_.get(),1};
    const GURL blank;
    assert(w.ArmDeferredPopup(&opener,blank,true) && !override_popup(w,opener,blank));
    auto* child=w.AddNewContents(w.contents_.get(),child_for(w,opener),blank,
        WindowOpenDisposition::NEW_FOREGROUND_TAB,{},true,nullptr);
    assert(child);
    auto pending=child->GetWeakPtr();
    content::NavigationHandle nav{GURL("https://player.test/late")};
    child->controller.last=content::NavigationEntry{nav.url};
    if(reason==0)w.deferred_popup_timeout_.Fire();
    if(reason==1)w.DidStartNavigation(&nav);
    if(reason==2)w.CloseContents(child);
    if(reason==3){
      w.deferred_popup_observer_->DidFinishNavigation(&nav);
      w.CreateContents();
    }
    base::drain();
    assert(!pending && w.state_.tabs.size()==1 && w.saves.empty());
  }
  // Only state/ownership coverage: validity is a boundary here, not IPv4 parsing.
  for (TabAction action : {TabAction::kNew, TabAction::kClose}) {
    Window window; window.home.clear();
    auto* original=window.contents_.get();
    window.ApplyTabChange({action,1});
    assert(window.state_.tabs.size()==1 && window.state_.next_tab_id==2);
    assert(window.state_.tabs[0].id==1 && window.state_.tabs[0].active);
    assert(window.contents_.get()==original && window.creations==0);
    assert(window.captures==0 && window.saves.empty() && window.close_epoch_==0);
    window.home="https://home.test/";
    window.tab_site_modes_.Set(1,SiteMode::kDesktop);
    window.ApplyTabChange({TabAction::kNew,0});
    assert(window.state_.tabs.size()==2 && window.creations==1 && window.saves.size()==1);
    assert(window.EffectiveSiteMode()==SiteMode::kMobile);
  }
  content::OpenURLParams params;params.url=GURL("https://new.test/");
  params.post_data="owned POST";params.extra_headers="X-Owned: original";params.initiator_origin="https://old.test";
  for(bool accept:{false,true}) {
    Window window;unsigned callbacks=0;auto old=window.contents_->GetWeakPtr();
    window.tab_site_modes_.Set(1,SiteMode::kDesktop);
    auto token=std::make_shared<int>(1);std::weak_ptr<int> pending=token;
    auto result=window.OpenURLFromTab(old.get(),params,[&callbacks,token](content::NavigationHandle& handle){++callbacks;assert(handle.url.spec()=="https://new.test/");});
    token.reset();assert(!result && !pending.expired() && !window.creations && window.state_.tabs.size()==1 && window.tab_departure_.busy());
    window.tab_site_modes_.Set(1,SiteMode::kMobile);
    base::drain();assert(old && old->before_requests==1 && !window.creations && !callbacks);
    bool unload=true;window.BeforeUnloadFired(old.get(),accept,&unload);assert(unload==accept);
    if(accept) {
      window.CloseContents(old.get());assert(!window.creations);base::drain();
      assert(!old && window.creations==1 && window.state_.tabs.size()==2 && window.active_tab_==1 && callbacks==1);
      const auto& load=window.contents_->GetController().loads.back();
      assert(load.original.post_data==params.post_data && load.original.extra_headers==params.extra_headers && load.original.initiator_origin==params.initiator_origin);
      assert(load.frame_tree_node_id==content::FrameTreeNodeId() && load.override_user_agent);
      assert(window.EffectiveSiteMode()==SiteMode::kDesktop);
    }else {base::drain();assert(old && !window.creations && window.state_.tabs.size()==1 && !callbacks);}
    assert(pending.expired() && !window.tab_departure_.busy());
  }
  {
    Window window;window.contents_->needs_before=false;auto old=window.contents_->GetWeakPtr();unsigned callbacks=0;
    window.OpenURLFromTab(old.get(),params,[&](auto&){++callbacks;});
    assert(old && !window.creations);base::drain();assert(!old && window.creations==1 && callbacks==1);
  }
  for(unsigned mode=0;mode<4;++mode) {
    Window window;window.contents_->needs_before=false;unsigned callbacks=0;
    window.OpenURLFromTab(window.contents_.get(),params,[&](auto&){++callbacks;});
    if(mode==0){window.tab_departure_.Cancel();++window.tab_document_epoch_;}
    if(mode==1){window.exiting_=true;window.tab_departure_.Cancel();}
    if(mode==2){window.pending_restart_=72;}
    if(mode==3)window.CreateContents();
    const auto creations=window.creations;base::drain();assert(!callbacks && window.creations==creations && window.state_.tabs.size()==1);
  }
  {
    Window window;window.contents_->needs_before=false;unsigned old=0,fresh=0;
    window.OpenURLFromTab(window.contents_.get(),params,[&](auto&){++old;});window.tab_departure_.Cancel();
    window.OpenURLFromTab(window.contents_.get(),params,[&](auto&){++fresh;});base::drain();
    assert(!old && fresh==1 && window.creations==1 && window.state_.tabs.size()==2);
  }
  for(unsigned reason=0;reason<8;++reason) {
    Window window;content::WebContents foreign;auto request=params;unsigned callbacks=0;
    auto* source=window.contents_.get();
    if(reason==0)window.exiting_=true;
    if(reason==1)window.pending_restart_=73;
    if(reason==2)source=&foreign;
    if(reason==3)source=nullptr;
    if(reason==4)request.disposition=WindowOpenDisposition::OFF_THE_RECORD;
    if(reason==5)request.disposition=WindowOpenDisposition::SAVE_TO_DISK;
    if(reason==6)request.url=GURL("intent://owned");
    if(reason==7)assert(window.tab_departure_.Begin({TabAction::kNew,0},window.tab_document_epoch_));
    assert(!window.OpenURLFromTab(source,request,[&](auto&){++callbacks;}));base::drain();
    assert(!callbacks && !window.creations && window.state_.tabs.size()==1);
  }
  {
    Window window;auto background=params;background.disposition=WindowOpenDisposition::NEW_BACKGROUND_TAB;
    unsigned callbacks=0;auto old=window.contents_->GetWeakPtr();
    window.tab_site_modes_.Set(1,SiteMode::kDesktop);
    assert(!window.OpenURLFromTab(old.get(),background,[&](auto&){++callbacks;}));
    assert(old && !window.creations && !old->before_requests && !window.tab_departure_.busy());
    assert(window.state_.tabs.size()==2 && window.state_.tabs[0].active && !window.state_.tabs[1].active && !callbacks);
    assert(window.tab_site_modes_.Resolve(2,SiteMode::kMobile)==SiteMode::kDesktop);
    while(window.state_.tabs.size()<64)window.OpenURLFromTab(old.get(),background,{});
    assert(window.state_.tabs.size()==64 && !window.creations);
    old->needs_before=false;
    window.OpenURLFromTab(old.get(),params,{});base::drain();
    assert(window.state_.tabs.size()==65 && window.creations==1);
  }
  {
    Window window;window.contents_->needs_before=false;
    window.state_.next_tab_id=std::numeric_limits<int32_t>::max()-1;
    auto background=params;background.disposition=WindowOpenDisposition::NEW_BACKGROUND_TAB;
    assert(!window.OpenURLFromTab(window.contents_.get(),background,{}));
    window.ApplyTabChange({TabAction::kNew,0});
    assert(window.state_.tabs.size()==1 && !window.creations);
    assert(!CanCreateLogicalTab(0) && !CanCreateLogicalTab(-1));
    assert(CanCreateLogicalTab(1,128));
    assert(CanCreateLogicalTab(std::numeric_limits<int32_t>::max()-2));
    assert(!CanCreateLogicalTab(std::numeric_limits<int32_t>::max()-2,1));
    assert(!CanCreateLogicalTab(1,std::numeric_limits<size_t>::max()));
  }
  {
    auto window=std::make_unique<Window>();auto current=params;current.disposition=WindowOpenDisposition::CURRENT_TAB;
    auto* old=window->contents_.get();unsigned callbacks=0;
    assert(window->OpenURLFromTab(old,current,[&](auto&){++callbacks;})==old && callbacks==1);
    assert(!window->OpenURLFromTab(old,current,[&](auto&){++callbacks;window.reset();}));
    assert(!window && callbacks==2);
  }
  for(unsigned mode=0;mode<5;++mode) {
    unsigned success=0,cancelled=0;bool valid=true;
    Window window;
    TabChange change{TabAction::kNew,0};
    change.destination="https://api-created.test/";
    change.defer_load=true;
    change.completion=std::make_shared<Completion>(&window,&success,&cancelled,&valid);
    window.RequestTabChange(std::move(change));
    assert(window.tab_departure_.busy() && !success && !cancelled && !window.extension_events);
    auto* original=window.contents_.get();
    bool unload=false;
    if(mode==0)window.BeforeUnloadFired(original,false,&unload);
    else if(mode==1){window.tab_departure_.Cancel();++window.tab_document_epoch_;}
    else {
      window.BeforeUnloadFired(original,true,&unload);assert(unload);
      window.CloseContents(original);
      if(mode==2)valid=false;
      if(mode==3){window.pending_restart_=75;window.tab_departure_.Cancel();}
      base::drain();
    }
    base::drain();
    if(mode==4) {
      assert(success==1 && !cancelled && window.state_.tabs.size()==2);
      assert(window.state_.tabs.back().url=="https://api-created.test/");
      assert(window.contents_->GetController().loads.empty());
    } else assert(!success && cancelled==1 && window.state_.tabs.size()==1 && !window.extension_events);
  }
  assert(base::tasks.empty() && content::WebContents::live==0);
}
