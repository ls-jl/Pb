// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// Real Window methods/state machine; Content, UI, task and callback boundaries mocked.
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
  bool SchemeIsHTTPOrHTTPS() const {return value_.starts_with("http://")||value_.starts_with("https://");}
  bool SchemeIsFile() const {return value_.starts_with("file://");}
  bool SchemeIs(const char* scheme) const {return value_.starts_with(std::string(scheme)+":");}
  std::string spec() const {return value_;}
 private:std::string value_;
};
namespace content {
struct FrameTreeNodeId {int value=-1;bool operator==(const FrameTreeNodeId&) const=default;};
struct OpenURLParams {
  GURL url;WindowOpenDisposition disposition=WindowOpenDisposition::NEW_FOREGROUND_TAB;
  std::string post_data,extra_headers,initiator_origin;
  FrameTreeNodeId frame_tree_node_id{99};
};
struct NavigationHandle {GURL url;};
class NavigationController {
 public:
  static constexpr bool UA_OVERRIDE_TRUE=true;
  struct LoadURLParams {
    explicit LoadURLParams(const OpenURLParams& p):original(p),frame_tree_node_id(p.frame_tree_node_id) {}
    OpenURLParams original;FrameTreeNodeId frame_tree_node_id;bool override_user_agent=false;
  };
  std::vector<LoadURLParams> loads;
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
PRODUCTION_REQUEST
struct StoredTab {int64_t id=0;std::string url;bool active=false;};
struct Snapshot {std::vector<StoredTab> tabs{{1,"https://old.test/",true}};int64_t next_tab_id=2;};
class Window {
 public:
  Window():weak_factory_{this} {}
  ~Window(){weak_factory_.InvalidateWeakPtrs();tab_departure_.Cancel();}
  bool closing_=false,exiting_=false,tabs_open_=false;
  int pending_restart_=0;size_t active_tab_=0,pending_popups_=0;
  uint64_t tab_document_epoch_=1,close_epoch_=0,navigation_epoch_=0;
  TabDeparture tab_departure_;
  Snapshot state_;
  std::unique_ptr<content::WebContents> contents_=std::make_unique<content::WebContents>();
  base::WeakFactory<Window> weak_factory_;
  unsigned creations=0,updates=0,captures=0,extension_events=0;
  std::vector<std::string> saves;
  void CreateContents(){++creations;tab_departure_.Cancel();++tab_document_epoch_;contents_=std::make_unique<content::WebContents>();}
  void RestoreTab(){content::OpenURLParams params;params.url=GURL(state_.tabs[active_tab_].url);contents_->GetController().LoadURLWithParams(content::NavigationController::LoadURLParams(params));}
  void CaptureTab(){++captures;}
  void Persist(const char* why){saves.emplace_back(why);}
  void UpdateToolbar(){++updates;}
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
  content::WebContents* OpenURLFromTab(content::WebContents*,const content::OpenURLParams&,
      base::OnceCallback<void(content::NavigationHandle&)>);
};
PRODUCTION_OPEN
PRODUCTION_POST
PRODUCTION_CHANGE
PRODUCTION_BEFORE
PRODUCTION_CLOSED
PRODUCTION_APPLY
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
    window.ApplyTabChange({TabAction::kNew,0});
    assert(window.state_.tabs.size()==2 && window.creations==1 && window.saves.size()==1);
  }
  content::OpenURLParams params;params.url=GURL("https://new.test/");
  params.post_data="owned POST";params.extra_headers="X-Owned: original";params.initiator_origin="https://old.test";
  for(bool accept:{false,true}) {
    Window window;unsigned callbacks=0;auto old=window.contents_->GetWeakPtr();
    auto token=std::make_shared<int>(1);std::weak_ptr<int> pending=token;
    auto result=window.OpenURLFromTab(old.get(),params,[&callbacks,token](content::NavigationHandle& handle){++callbacks;assert(handle.url.spec()=="https://new.test/");});
    token.reset();assert(!result && !pending.expired() && !window.creations && window.state_.tabs.size()==1 && window.tab_departure_.busy());
    base::drain();assert(old && old->before_requests==1 && !window.creations && !callbacks);
    bool unload=true;window.BeforeUnloadFired(old.get(),accept,&unload);assert(unload==accept);
    if(accept) {
      window.CloseContents(old.get());assert(!window.creations);base::drain();
      assert(!old && window.creations==1 && window.state_.tabs.size()==2 && window.active_tab_==1 && callbacks==1);
      const auto& load=window.contents_->GetController().loads.back();
      assert(load.original.post_data==params.post_data && load.original.extra_headers==params.extra_headers && load.original.initiator_origin==params.initiator_origin);
      assert(load.frame_tree_node_id==content::FrameTreeNodeId() && load.override_user_agent);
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
    assert(!window.OpenURLFromTab(old.get(),background,[&](auto&){++callbacks;}));
    assert(old && !window.creations && !old->before_requests && !window.tab_departure_.busy());
    assert(window.state_.tabs.size()==2 && window.state_.tabs[0].active && !window.state_.tabs[1].active && !callbacks);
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
