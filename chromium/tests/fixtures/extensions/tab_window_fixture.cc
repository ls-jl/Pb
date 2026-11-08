// Host boundaries for the production Window extension-tab methods. The actual
// TabDeparture and completion object run; Views/WebContents/mutation are stubs.
#include "pen_ui_model.h"
#include "pen_tab_departure.h"
#include <cstdint>
#include <expected>
#include <functional>
#include <memory>

namespace base {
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
namespace api = ::api;
using ExtensionId=std::string;
struct ExtensionRegistry {
  content::BrowserContext* context;
  static ExtensionRegistry* Get(content::BrowserContext* c) {
    static ExtensionRegistry registry;registry.context=c;return &registry;
  }
  const ExtensionRegistry& enabled_extensions() const { return *this; }
  bool Contains(const std::string& id) const { return context->enabled && id=="fixture"; }
  const Extension* GetByID(const std::string& id) const { return Contains(id)?context->extension:nullptr; }
};
}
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
void DispatchExtensionTabEvents(content::BrowserContext*,const ExtensionTabSnapshot*,const ExtensionTabSnapshot&) {}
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
  std::map<int64_t,base::Time> extension_tab_last_accessed_;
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
  if (scenario=="many") {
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
    for (auto ids:{std::vector<int>{},std::vector<int>{-1},std::vector<int>{2,999},std::vector<int>{0}}) {
      command.tab_ids=std::move(ids);result.reset();window.RunExtensionTabCommand(command,done);
      assert(result && !result->has_value() && window.state_.tabs.size()==17 && window.changes==0);
    }
    permitted=false;command.operation=ExtensionTabOperation::kCreate;command.active=false;
    result.reset();window.RunExtensionTabCommand(command,done);
    assert(result && !result->has_value() && window.state_.tabs.size()==17);
    assert(!window.ExtensionTabsSnapshot(caller).has_value());
  } else return 2;
}
