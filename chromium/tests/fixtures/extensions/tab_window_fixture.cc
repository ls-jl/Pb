// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 Pb 测试场景、预期结果及断言，不含提取方法和接口模拟。
// Only Pb scenarios, expected results and assertions; excludes extracted methods and interface mocks.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
// Host boundaries for the production Window extension-tab methods. The actual
// TabDeparture and completion object run; Views/WebContents/mutation are stubs.
#include "pen_ui_model.h"
#include "pen_tab_departure.h"
#include <bit>
#include <cstdint>
#include <expected>
#include <functional>
#include <iostream>
#include <memory>

namespace base {
template<class F,class... Args> auto BindRepeating(F f,Args... args) {
  return std::bind_front(f,std::move(args)...);
}
using std::unexpected;
template<class Signature> struct Callback;
template<class R,class... Args> struct Callback<R(Args...)> {
  std::function<R(Args...)> function;
  Callback() = default;
  template<class F> Callback(F f):function(std::move(f)) {}
  bool is_null() const { return !function; }
  bool IsCancelled() const { return !function; }
  explicit operator bool() const { return !!function; }
  R Run(Args... args) const { return function(std::forward<Args>(args)...); }
};
template<class T> struct WeakPtr {
  T* pointer;
  std::weak_ptr<int> alive;
  explicit operator bool() const { return !alive.expired(); }
  T* operator->() const { assert(!alive.expired());return pointer; }
  T* get() const { return alive.expired()?nullptr:pointer; }
};
template<class T> struct WeakFactory {
  T* pointer;
  std::shared_ptr<int> alive=std::make_shared<int>(0);
  WeakPtr<T> GetWeakPtr() { return {pointer,alive}; }
};
struct Time {
  bool is_null() const { return false; }
  double InMillisecondsFSinceUnixEpoch() const { return 123; }
};
std::string UTF16ToUTF8(const std::string& value) { return value; }
}
namespace ui { enum class ZOrderLevel { kNormal }; }
struct Rect {
  int x() const { return 0; } int y() const { return 0; }
  int width() const { return 936; } int height() const { return 280; }
};
struct Widget {
  Rect GetWindowBoundsInScreen() const { return {}; }
  bool IsActive() const { return true; }
  bool IsFullscreen() const { return false; }
  bool IsMinimized() const { return false; }
  bool IsMaximized() const { return false; }
  ui::ZOrderLevel GetZOrderLevel() const { return ui::ZOrderLevel::kNormal; }
};
namespace content {
struct BrowserContext {
  bool shutdown=false,guest=false,enabled=true;
  const extensions::Extension* extension=nullptr;
  bool ShutdownStarted() const { return shutdown; }
  bool IsOffTheRecord() const { return guest; }
};
struct WeakDocumentPtr;
struct RenderFrameHost {
  BrowserContext* context;
  BrowserContext* GetBrowserContext() const { return context; }
  WeakDocumentPtr GetWeakDocumentPtr() const;
};
struct WeakDocumentPtr {
  RenderFrameHost* frame=nullptr;
  bool* valid=nullptr;
  RenderFrameHost* AsRenderFrameHostIfValid() const { return valid && *valid?frame:nullptr; }
};
WeakDocumentPtr RenderFrameHost::GetWeakDocumentPtr() const {
  static bool valid=true;
  return {const_cast<RenderFrameHost*>(this),&valid};
}
enum class ReloadType { BYPASSING_CACHE,NORMAL };
struct Entry {
  GURL url{""};
  GURL GetURL() const { return url; }
  const Entry& GetFavicon() const { return *this; }
};
struct Controller {
  Entry* GetPendingEntry() const { return nullptr; }
  Entry* GetLastCommittedEntry() const { return nullptr; }
  void Reload(ReloadType,bool) {}
};
struct WebContents {
  static WebContents* FromRenderFrameHost(RenderFrameHost*) { return nullptr; }
  bool IsLoading() const { return false; }
  GURL GetLastCommittedURL() const { return GURL(""); }
  std::string GetTitle() const { return "Active"; }
  bool IsCurrentlyAudible() const { return false; }
  bool IsAudioMuted() const { return false; }
  Rect GetContainerBounds() const { return {}; }
  base::Time GetLastActiveTime() const { return {}; }
  Controller& GetController() { return controller; }
  Controller controller;
};
}
namespace extensions {
using ExtensionId=std::string;
struct ExtensionRegistry {
  content::BrowserContext* context;
  static ExtensionRegistry* Get(content::BrowserContext* c) {
    static ExtensionRegistry registry;registry.context=c;return &registry;
  }
  const ExtensionRegistry& enabled_extensions() const { return *this; }
  auto begin() const { return &context->extension; }
  auto end() const { return begin()+(context->enabled && context->extension?1:0); }
  bool Contains(const std::string& id) const { return context->enabled && id=="fixture"; }
  const Extension* GetByID(const std::string& id) const { return Contains(id)?context->extension:nullptr; }
};
namespace mojom {
enum class ContextType { kWorker };
struct EventFilteringInfoPtr {};
}
struct Event {
  std::string name;
  base::ListValue arguments;
  std::function<bool(content::BrowserContext*,mojom::ContextType,const Extension*,const base::DictValue*,
      std::optional<base::ListValue>&,mojom::EventFilteringInfoPtr&,bool*)> will_dispatch_callback;
  Event(events::HistogramValue,const std::string& name,base::ListValue arguments,content::BrowserContext*)
      :name(name),arguments(std::move(arguments)) {}
  std::optional<base::ListValue> Deliver(content::BrowserContext* context,const Extension* listener) {
    std::optional<base::ListValue> args;
    mojom::EventFilteringInfoPtr filter;
    if (!will_dispatch_callback(context,mojom::ContextType::kWorker,listener,nullptr,args,filter,nullptr))
      return std::nullopt;
    return args;
  }
};
struct EventRouter {
  static EventRouter* Get(content::BrowserContext*) { static EventRouter router;return &router; }
  std::set<std::string> listeners;
  std::vector<std::unique_ptr<Event>> sent;
  std::function<void()> reenter;
  bool ExtensionHasEventListener(const std::string& id,const std::string& name) const {
    return id=="fixture" && listeners.contains(name);
  }
  void DispatchEventToExtension(const std::string& id,std::unique_ptr<Event> event) {
    assert(ExtensionHasEventListener(id,event->name));
    sent.push_back(std::move(event));
    if (auto callback=std::exchange(reenter,{})) callback();
  }
};
}
#define DCHECK_CURRENTLY_ON(thread) do {} while (false)
namespace pen {
PRODUCTION_COMMAND_TYPES
using ExtensionTabResult=std::expected<ExtensionTabSnapshot,std::string>;
using ExtensionTabCallback=base::Callback<void(ExtensionTabResult)>;
struct StoredTab {
  int64_t id=0;
  bool active=false;
  std::string url="about:blank",title;
};
struct State { std::vector<StoredTab> tabs{{1,true,"about:blank",""}}; int64_t next_tab_id=2; };
struct DelegateData {
  bool cancelled=false;
  struct Callback {
    bool* cancelled;
    bool IsCancelled() const { return *cancelled; }
  } callback{&cancelled};
  base::WeakFactory<DelegateData> weak_factory{this};
};
DelegateData* current_delegate=nullptr;
DelegateData* DelegateFor(content::BrowserContext*) { return current_delegate; }
PRODUCTION_DISPATCH_EVENTS
class Window {
 public:
  State state_;
  size_t active_tab_=0,pending_popups_=0;
  bool closing_=false,exiting_=false,pending_restart_=false,restoration_valid_=true;
  bool extension_tab_events_ready_=false;
  content::BrowserContext context_storage_;
  content::BrowserContext* context_=&context_storage_;
  std::unique_ptr<content::WebContents> contents_=std::make_unique<content::WebContents>();
  std::unique_ptr<Widget> widget_=std::make_unique<Widget>();
  TabDeparture tab_departure_;
  base::WeakFactory<Window> weak_factory_{this};
  std::map<int64_t,base::Time,CountingLess> extension_tab_last_accessed_;
  std::optional<ExtensionTabSnapshot> extension_tab_event_snapshot_;
  unsigned changes=0,requests=0;
  ~Window() { weak_factory_.alive.reset();tab_departure_.Cancel(); }
  bool CanApplyExtensionTabCommand(const ExtensionTabCommand&) const;
  ExtensionTabResult ExtensionTabsSnapshot(const ExtensionTabCaller&,std::optional<int> = std::nullopt);
  void RunExtensionTabCommand(ExtensionTabCommand,ExtensionTabCallback);
  void RemoveExtensionTabs(ExtensionTabCommand,ExtensionTabCallback);
  void FinishExtensionTabChange(ExtensionTabCommand,ExtensionTabCallback,int64_t);
  void NotifyExtensionTabsChanged();
  void CaptureTab() {} void Persist(const char*) {} void UpdateToolbar() {}
  void RestoreTab(bool=true) {} void Load(const GURL&) {}
  void RequestTabChange(TabChange change) { ++requests;assert(tab_departure_.Begin(std::move(change),1)); }
  void ApplyTabChange(TabChange change) {
    if (!change.completion->CanApply()) return;
    int64_t id=change.target;
    if (change.action==TabAction::kNew) {
      for (auto& tab:state_.tabs) tab.active=false;
      id=state_.next_tab_id++;
      state_.tabs.push_back({id,true,change.destination.value_or("about:blank"),""});
    } else if (change.action==TabAction::kClose) {
      std::erase_if(state_.tabs,[id](const auto& tab) { return tab.id==id; });
      // Keep one active logical tab, just as the lifecycle boundary requires.
      if (state_.tabs.empty()) state_.tabs.push_back({state_.next_tab_id++,true,"about:blank",""});
      if (std::none_of(state_.tabs.begin(),state_.tabs.end(),[](const auto& tab) { return tab.active; }))
        state_.tabs.front().active=true;
    }
    auto active=std::find_if(state_.tabs.begin(),state_.tabs.end(),[](const auto& tab) { return tab.active; });
    active_tab_=active-state_.tabs.begin();
    ++changes;change.completion->Succeeded(id);
  }
  void Resolve(bool proceed) {
    if (!tab_departure_.ResolveBefore(1,proceed)) return;
    auto serial=tab_departure_.Closed(1);assert(serial);
    auto change=tab_departure_.Take(*serial,1);assert(change);
    ApplyTabChange(std::move(*change));
  }
};
}
PRODUCTION_WINDOW_SOURCE

void CompareSnapshotWork() {
  using namespace pen;
  DelegateData delegate;current_delegate=&delegate;
  extensions::Extension extension;
  for (int n:{8,50,100,500}) {
    Window window;
    window.context_->extension=&extension;
    auto& router=*extensions::EventRouter::Get(window.context_);
    router.listeners={"tabs.onRemoved","tabs.onCreated","tabs.onUpdated","tabs.onActivated"};
    router.sent.clear();
    auto& stored=window.state_.tabs;
    for (int i=2;i<=n;++i) stored.push_back({i,false,"about:blank","same"});
    for (int i=1;i<=n;++i) window.extension_tab_last_accessed_[i]={};
    auto before=window.ExtensionTabsSnapshot({});
    assert(before);
    // Reverse the survivors, replace a quarter of the IDs and add a stale
    // timestamp whose 64-bit key has the same low bits as a live tab.
    std::reverse(stored.begin()+1,stored.end());
    const int replaced=n/4;
    for (int i=1;i<=replaced;++i) stored[i].id=n+i;
    window.extension_tab_last_accessed_[(int64_t{1}<<32)+1]={};
    // Reproduce the old cleanup scan and timestamp map lookups on the same keys.
    auto old_times=window.extension_tab_last_accessed_;
    CountingLess::comparisons=0;
    std::erase_if(old_times,[&](const auto& entry) {
      return std::none_of(stored.begin(),stored.end(),[&](const auto& tab) {
        ++CountingLess::comparisons;
        return tab.id==entry.first;
      });
    });
    for (const auto& tab:stored) {
      if (tab.active) old_times[tab.id]={};
      (void)old_times.find(tab.id);
    }
    const auto old_cleanup=CountingLess::comparisons;
    CountingLess::comparisons=0;
    auto after=window.ExtensionTabsSnapshot({});
    const auto snapshot_work=CountingLess::comparisons;
    assert(after && window.extension_tab_last_accessed_.size()==static_cast<size_t>(n-replaced));
    for (const auto& tab:after->tabs)
      assert(after->by_id.at(*tab.id).known_last_accessed==(*tab.id<=n));
    // Include the original validation set and lastAccessed searches for the
    // created events, as well as the two directional ID scans.
    CountingLess::comparisons=0;
    std::set<int,CountingLess> old_ids;
    std::vector<int> known;
    for (const auto& tab:after->tabs) {
      old_ids.insert(*tab.id);
      if (*tab.id<=n) known.push_back(*tab.id);
    }
    auto scan=[&](const auto& source,const auto& target) {
      for (const auto& tab:source.tabs) for (const auto& candidate:target.tabs) {
        ++CountingLess::comparisons;
        if (tab.id==candidate.id) break;
      }
    };
    scan(*before,*after);scan(*after,*before);
    for (const auto& tab:after->tabs) if (*tab.id>n) for (int id:known) {
      ++CountingLess::comparisons;
      if (id==tab.id) break;
    }
    const auto old_matching=CountingLess::comparisons;
    CountingLess::comparisons=0;api::tabs::Tab::clones=0;
    DispatchExtensionTabEvents(window.context_,&*before,*after);
    const auto dispatch_work=CountingLess::comparisons;
    assert(router.sent.size()==static_cast<size_t>(2*replaced));
    assert(api::tabs::Tab::clones==static_cast<size_t>(replaced));
    for (int i=0;i<replaced;++i) {
      const auto& removed=*router.sent[i];
      assert(removed.name=="tabs.onRemoved" && std::get<int>(removed.arguments.values[0])==n-replaced+i+1);
      const auto& created=*router.sent[replaced+i];
      assert(created.name=="tabs.onCreated");
      assert(!std::get<base::DictValue>(created.arguments.values[0]).fields.contains("lastAccessed"));
    }
    std::cout<<"tabs="<<n<<" snapshot_old="<<old_cleanup<<" snapshot_index="<<snapshot_work
             <<" dispatch_old="<<old_matching<<" dispatch_index="<<dispatch_work<<'\n';
    const auto budget=8u*n*std::bit_width(static_cast<unsigned>(n));
    assert(snapshot_work>0 && snapshot_work<=budget && dispatch_work>0 && dispatch_work<=budget);
    if (n>=50) assert(snapshot_work<old_cleanup && dispatch_work<old_matching);
  }
}

void CheckEventDelivery() {
  using namespace pen;
  DelegateData delegate;current_delegate=&delegate;
  extensions::Extension extension;
  Window window;
  window.extension_tab_events_ready_=true;
  window.context_->extension=&extension;
  auto& router=*extensions::EventRouter::Get(window.context_);
  window.state_.tabs.push_back({2,false,"https://allowed.test/","old"});
  window.NotifyExtensionTabsChanged();
  window.state_.tabs[1].id=3;
  window.state_.tabs.push_back({4,false,"https://other.test/","other"});
  window.NotifyExtensionTabsChanged();
  assert(router.sent.empty() && !api::tabs::Tab::clones && !base::DictValue::constructed);
  router.listeners={"tabs.onCreated","tabs.onRemoved","tabs.onActivated","tabs.onUpdated"};
  window.NotifyExtensionTabsChanged();
  assert(router.sent.empty() && !api::tabs::Tab::clones);
  // An unrelated listener must not cause tab payloads to be cloned.
  router.listeners={"tabs.onActivated"};
  window.state_.tabs[1].title="unobserved";
  window.NotifyExtensionTabsChanged();
  assert(router.sent.empty() && !api::tabs::Tab::clones);
  router.listeners={"tabs.onUpdated"};
  extension.permissions.tab_grants={3,4};
  window.state_.tabs[1].title="outer";
  window.state_.tabs[2].title="second";
  router.reenter=[&] {
    window.state_.tabs[1].title="nested";
    window.NotifyExtensionTabsChanged();
  };
  window.NotifyExtensionTabsChanged();
  assert(router.sent.size()==3 && api::tabs::Tab::clones==3);
  auto check=[&](size_t i,int id,const std::string& title) {
    auto args=router.sent[i]->Deliver(window.context_,&extension);
    assert(args && std::get<int>(args->values[0])==id);
    assert(std::get<base::DictValue>(args->values[1]).fields.at("title")==title);
    const auto& tab=std::get<base::DictValue>(args->values[2]).fields;
    assert(tab.at("title")==title && !tab.contains("lastAccessed"));
  };
  check(0,3,"outer");check(1,3,"nested");check(2,4,"second");
  window.NotifyExtensionTabsChanged();assert(router.sent.size()==3);
  extension.permissions.tab_grants.clear();
  assert(!router.sent[0]->Deliver(window.context_,&extension));
  extension.permissions.tab_grants.insert(3);
  content::BrowserContext other;extensions::Extension replacement;
  assert(!router.sent[0]->Deliver(&other,&extension));
  assert(!router.sent[0]->Deliver(window.context_,&replacement));
  window.context_->enabled=false;
  assert(!router.sent[0]->Deliver(window.context_,&extension));
  window.context_->enabled=true;
  delegate.cancelled=true;
  assert(!router.sent[0]->Deliver(window.context_,&extension));
  delegate.cancelled=false;
  router.sent.clear();
  router.listeners={"tabs.onCreated","tabs.onActivated"};
  auto owner=std::make_unique<Window>();
  owner->context_->extension=&extension;
  owner->extension_tab_events_ready_=true;
  owner->state_.tabs.push_back({2,false,"about:blank",""});
  router.reenter=[&] { delegate.weak_factory.alive.reset();owner.reset(); };
  owner->NotifyExtensionTabsChanged();
  assert(!owner && router.sent.size()==1 && router.sent[0]->name=="tabs.onCreated");
  assert(std::get<base::DictValue>(router.sent[0]->arguments.values[0]).fields.contains("lastAccessed"));
  assert(!router.sent[0]->Deliver(window.context_,&extension));
}

int main(int argc,char** argv) {
  using namespace pen;
  assert(argc==2);
  const std::string scenario=argv[1];
  Window window;
  bool permitted=true,document_valid=true;
  content::RenderFrameHost frame{window.context_};
  ExtensionTabCaller caller;
  caller.extension_id="fixture";
  caller.still_valid=[&] { return permitted; };
  caller.document=content::WeakDocumentPtr{&frame,&document_valid};
  ExtensionTabCommand command;command.caller=caller;
  std::optional<ExtensionTabResult> result;
  int replies=0;
  auto done=[&](ExtensionTabResult value) { ++replies;result=std::move(value); };
  auto populate=[&] {
    for (int i=2;i<=17;++i) window.state_.tabs.push_back({i,false,"about:blank",""});
    window.state_.next_tab_id=18;
  };
  if (scenario=="comparisons") {
    CompareSnapshotWork();
  } else if (scenario=="events") {
    CheckEventDelivery();
  } else if (scenario=="many") {
    // Exercise production background create and snapshot for every size through 17.
    command.operation=ExtensionTabOperation::kCreate;command.active=false;
    for (int i=2;i<=17;++i) {
      result.reset();window.RunExtensionTabCommand(command,done);
      assert(result && result->has_value() && (*result)->tabs.size()==static_cast<size_t>(i));
      assert((*result)->result_tab_id==i && ValidSnapshot(**result,false));
      for (int j=0;j<i;++j) assert((*result)->tabs[j].index==j && (*result)->tabs[j].id==j+1);
    }
    command.active=true;result.reset();window.RunExtensionTabCommand(command,done);
    assert(!result && window.tab_departure_.busy() && window.state_.tabs.size()==17);
    window.Resolve(true);assert(result && result->has_value() && (*result)->tabs.size()==18);
    assert((*result)->result_tab_id==18 && (*result)->tabs.back().active);
    // 16 background removals complete once, retaining the active and first tab.
    command.operation=ExtensionTabOperation::kRemove;command.tab_ids.clear();
    for (int i=2;i<=17;++i) command.tab_ids.push_back(i);
    result.reset();replies=0;window.RunExtensionTabCommand(command,done);
    assert(replies==1 && result->has_value() && (*result)->tabs.size()==2);
    assert((*result)->tabs[0].id==1 && (*result)->tabs[1].id==18);
  } else if (scenario=="remove_beforeunload") {
    populate();command.operation=ExtensionTabOperation::kRemove;
    for (int i=1;i<=16;++i) command.tab_ids.push_back(i);
    window.RunExtensionTabCommand(command,done);
    assert(!result && window.state_.tabs.size()==17 && window.requests==1);
    while (window.tab_departure_.busy()) window.Resolve(true);
    assert(replies==1 && result->has_value() && (*result)->tabs.size()==1);
    assert((*result)->tabs.front().id==17 && window.changes==16 && window.requests==16);
  } else if (scenario=="remove_cursor") {
    command.operation=ExtensionTabOperation::kRemove;
    for (int i=1;i<=500;++i) {
      window.state_.tabs.push_back({i+1,false,"about:blank",""});
      command.tab_ids.push_back(i);
    }
    window.state_.next_tab_id=502;
    window.RunExtensionTabCommand(command,done);
    for (int id:command.tab_ids) {
      assert(!result && window.tab_departure_.busy() && window.state_.tabs.front().id==id);
      window.Resolve(true);
    }
    assert(replies==1 && result->has_value() && (*result)->tabs.front().id==501);
    assert(window.requests==500 && window.changes==500 && window.state_.tabs.size()==1);
  } else if (scenario=="ids") {
    constexpr int64_t max=std::numeric_limits<int32_t>::max();
    assert(CanCreateLogicalTab(max-2) && !CanCreateLogicalTab(max-1));
    assert(CanCreateLogicalTab(max-3,1) && !CanCreateLogicalTab(max-2,1));
    assert(!CanCreateLogicalTab(1,std::numeric_limits<size_t>::max()));
    for (int64_t next:{int64_t{-1},int64_t{0},max-1,max,std::numeric_limits<int64_t>::max()}) {
      window.state_.next_tab_id=next;command.operation=ExtensionTabOperation::kCreate;
      for (bool active:{false,true}) {
        command.active=active;result.reset();window.RunExtensionTabCommand(command,done);
        assert(result && !result->has_value() && window.changes==0 && window.state_.tabs.size()==1);
      }
    }
    window.state_.next_tab_id=max-2;window.pending_popups_=1;command.active=false;
    result.reset();window.RunExtensionTabCommand(command,done);assert(result && !result->has_value());
    window.pending_popups_=0;result.reset();window.RunExtensionTabCommand(command,done);
    assert(result && result->has_value() && (*result)->result_tab_id==max-2);
    window.state_.tabs.back().id=max;
    assert(window.ExtensionTabsSnapshot(caller).has_value());
    window.state_.tabs.back().id=max+1;
    assert(!window.ExtensionTabsSnapshot(caller).has_value());
  } else if (scenario=="stale_create" || scenario=="stale_remove") {
    const bool create=scenario=="stale_create";
    for (int guard=0;guard<(create?6:5);++guard) {
      command.operation=scenario=="stale_create"?ExtensionTabOperation::kCreate:ExtensionTabOperation::kRemove;
      command.tab_ids={1};command.active=true;result.reset();replies=0;
      window.RunExtensionTabCommand(command,done);assert(!result && window.tab_departure_.busy());
      if (guard==0) permitted=false;
      if (guard==1) document_valid=false;
      if (guard==2) window.context_->enabled=false;
      if (guard==3) window.context_->shutdown=true;
      if (guard==4 && create) window.state_.next_tab_id=std::numeric_limits<int32_t>::max()-1;
      if (guard==4 && !create) window.state_.tabs.front().id=2;
      if (guard==5) window.pending_popups_=std::numeric_limits<size_t>::max();
      window.Resolve(true);
      assert(replies==1 && result && !result->has_value() && window.changes==0);
      permitted=document_valid=window.context_->enabled=true;
      window.context_->shutdown=false;window.state_.next_tab_id=2;window.pending_popups_=0;
      window.state_.tabs.front().id=1;
    }
  } else if (scenario=="cancel") {
    command.operation=ExtensionTabOperation::kCreate;
    window.RunExtensionTabCommand(command,done);assert(!result);
    window.Resolve(false);assert(replies==1 && !result->has_value() && window.changes==0);
    result.reset();replies=0;
    auto owner=std::make_unique<Window>();frame.context=owner->context_;
    owner->RunExtensionTabCommand(command,done);assert(!result);owner.reset();
    assert(replies==1 && !result->has_value());
  } else if (scenario=="invalid_remove") {
    populate();command.operation=ExtensionTabOperation::kRemove;
    for (auto ids:{std::vector<int>{},std::vector<int>{-1},std::vector<int>{2,999},
                   std::vector<int>{2,2},std::vector<int>{0}}) {
      command.tab_ids=std::move(ids);result.reset();window.RunExtensionTabCommand(command,done);
      assert(result && !result->has_value() && window.state_.tabs.size()==17 && window.changes==0);
    }
    permitted=false;command.operation=ExtensionTabOperation::kCreate;command.active=false;
    result.reset();window.RunExtensionTabCommand(command,done);
    assert(result && !result->has_value() && window.state_.tabs.size()==17);
    assert(!window.ExtensionTabsSnapshot(caller).has_value());
  } else return 2;
}
