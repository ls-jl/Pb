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
// Execute full production Run/ScopeValid/Completed methods. Schema decoding,
// ExtensionFunction, task posting and registry are explicit host boundaries.
struct URLPattern { static constexpr int SCHEME_ALL=0; };
namespace api::tabs {
namespace Get {
struct Params {
  int tab_id=0;
  static std::optional<Params> Create(const ParseArgs& args) { return Params{args.ids.at(0)}; }
};
}
namespace Create {
struct Params {
  struct Properties {
    std::optional<int> index,opener_tab_id,window_id;
    std::optional<bool> pinned,active,selected;
    std::optional<std::string> url;
  } create_properties;
  static std::optional<Params> Create(const ParseArgs& args) {
    Params params;params.create_properties.active=args.active;params.create_properties.url=args.url;return params;
  }
};
}
namespace Update {
struct Params {
  std::optional<int> tab_id;
  struct Properties {
    std::optional<bool> highlighted,pinned,muted,auto_discardable,active,selected;
    std::optional<int> opener_tab_id;
    std::optional<std::string> url;
  } update_properties;
  static std::optional<Params> Create(const ParseArgs&) { return Params{}; }
};
}
namespace Remove {
struct Params {
  struct IDs { std::optional<int> as_integer;std::optional<std::vector<int>> as_integers; } tab_ids;
  static std::optional<Params> Create(const ParseArgs& args) {
    Params params;
    if (args.ids.size()==1) params.tab_ids.as_integer=args.ids.front();
    else params.tab_ids.as_integers=args.ids;
    return params;
  }
};
}
namespace Reload {
struct Params {
  std::optional<int> tab_id;
  struct Properties { std::optional<bool> bypass_cache; };
  std::optional<Properties> reload_properties;
  static std::optional<Params> Create(const ParseArgs&) { return Params{}; }
};
}
}
namespace api::windows {
struct QueryOptions { std::optional<std::vector<WindowType>> window_types;std::optional<bool> populate; };
struct WindowParams {
  int window_id=1;
  std::optional<QueryOptions> query_options;
  static std::optional<WindowParams> Create(const ParseArgs&) { return WindowParams{}; }
};
namespace Get { using Params=WindowParams; }
namespace GetCurrent { using Params=WindowParams; }
namespace GetLastFocused { using Params=WindowParams; }
namespace GetAll { using Params=WindowParams; }
namespace Create { using Params=WindowParams; }
namespace Update { using Params=WindowParams; }
namespace Remove { using Params=WindowParams; }
}
namespace base {
template<class T> T* RetainedRef(T* pointer) { return pointer; }
template<class F,class... Args> auto BindOnce(F f,Args... args) {
  return [f,args...] { std::invoke(f,args...); };
}
}
namespace content {
struct TaskRunner {
  std::vector<std::function<void()>> queue;
  void PostTask(int,std::function<void()> callback) { queue.push_back(std::move(callback)); }
  void Drain() { auto tasks=std::move(queue);queue.clear();for (auto& task:tasks) task(); }
};
TaskRunner* GetUIThreadTaskRunner(std::initializer_list<int>) { static TaskRunner runner;return &runner; }
}
#define FROM_HERE 0
#define EXTENSION_FUNCTION_VALIDATE(condition) if (!(condition)) return RespondNow(Error("Invalid arguments"))
class ExtensionFunction {
 public:
  enum class ResponseAction { kNow,kLater };
};
namespace pen {
class TabFunction : public ExtensionFunction {
 public:
  explicit TabFunction(Window& window):window_(window) { window_.context_->extension=&extension_; }
  ~TabFunction() { weak_factory_.alive.reset(); }
  Window& window_;
  extensions::Extension extension_;
  bool responded=false,permission=true;
  unsigned replies=0;
  std::string method_,error;
  ParseArgs args_;
  base::ListValue arguments;
  ExtensionTabCommand command_;
  base::WeakPtr<DelegateData> delegate_{nullptr,{}};
  std::optional<api::tabs::Query::Params::QueryInfo> query_;
  std::optional<api::windows::QueryOptions> window_options_;
  std::optional<int> requested_tab_,requested_window_;
  extensions::URLPatternSet urls_;
  bool pending_=false;
  base::WeakFactory<TabFunction> weak_factory_{this};
  const char* name() const { return method_.c_str(); }
  const ParseArgs& args() const { return args_; }
  content::BrowserContext* browser_context() const { return window_.context_; }
  const extensions::Extension* extension() const { return &extension_; }
  std::string extension_id() const { return "fixture"; }
  bool user_gesture() const { return false; }
  content::RenderFrameHost* render_frame_host() const { return nullptr; }
  bool is_from_service_worker() const { return true; }
  bool HasPermission() const { return permission; }
  bool did_respond() const { return responded; }
  std::string Error(std::string message) { return message; }
  std::string NoArguments() { return {}; }
  std::string ArgumentList(base::ListValue value) { arguments=std::move(value);return {}; }
  void Respond(std::string message) { assert(!responded);responded=true;++replies;error=std::move(message); }
  ResponseAction RespondNow(std::string message) { Respond(std::move(message));return ResponseAction::kNow; }
  ResponseAction RespondLater() { return ResponseAction::kLater; }
  ResponseAction Run();
  bool ScopeValid() const;
  bool CanContinue();
  void Completed(ExtensionTabResult);
  void Dispatch() {
    if (CanContinue()) window_.RunExtensionTabCommand(command_,[this](auto result) { Completed(std::move(result)); });
  }
};
PRODUCTION_RUN
PRODUCTION_SCOPE_VALID
PRODUCTION_CAN_CONTINUE
PRODUCTION_COMPLETED
}
int main() {
  using namespace pen;
  DelegateData delegate;current_delegate=&delegate;
  auto drain=[] { content::GetUIThreadTaskRunner({})->Drain(); };
  {
    Window window;
    TabFunction query(window);query.method_="tabs.query";
    for (int i=2;i<=17;++i) window.state_.tabs.push_back({i,false,"https://allowed.test/","Private title"});
    window.state_.next_tab_id=18;
    assert(query.Run()==ExtensionFunction::ResponseAction::kLater);drain();
    assert(query.responded && query.error.empty() && query.replies==1);
    const auto& tabs=std::get<std::vector<base::DictValue>>(query.arguments.values.at(0));
    assert(tabs.size()==17);
    for (const auto& tab:tabs) assert(!tab.fields.contains("url") && !tab.fields.contains("title"));
    TabFunction create(window);create.method_="tabs.create";create.args_.active=false;
    assert(create.Run()==ExtensionFunction::ResponseAction::kLater);drain();
    assert(create.responded && create.error.empty() && window.state_.tabs.size()==18);
    assert(create.arguments.values.size()==1);
    TabFunction remove(window);remove.method_="tabs.remove";
    for (int i=2;i<=17;++i) remove.args_.ids.push_back(i);
    assert(remove.Run()==ExtensionFunction::ResponseAction::kLater);drain();
    assert(remove.responded && remove.error.empty() && remove.replies==1 && window.state_.tabs.size()==2);
    remove.Completed(window.ExtensionTabsSnapshot(ExtensionTabCaller{}));
    assert(remove.replies==1);
    TabFunction missing(window);missing.method_="tabs.get";missing.args_.ids={2};
    assert(missing.Run()==ExtensionFunction::ResponseAction::kLater);drain();
    assert(missing.responded && !missing.error.empty());
  }
  for (const auto& ids:{std::vector<int>{},std::vector<int>{2,2},std::vector<int>{2,-1}}) {
    Window window;
    TabFunction remove(window);remove.method_="tabs.remove";remove.args_.ids=ids;
    assert(remove.Run()==ExtensionFunction::ResponseAction::kNow);
    assert(remove.responded && !remove.error.empty() && window.changes==0);
  }
  // More than eight distinct IDs, with one stale ID, must fail before mutation.
  {
    Window window;
    for (int i=2;i<=17;++i) window.state_.tabs.push_back({i,false,"about:blank",""});
    TabFunction remove(window);remove.method_="tabs.remove";
    for (int i=2;i<=18;++i) remove.args_.ids.push_back(i);
    assert(remove.Run()==ExtensionFunction::ResponseAction::kLater);drain();
    assert(remove.responded && !remove.error.empty() && window.changes==0 && window.state_.tabs.size()==17);
  }
  for (int guard=0;guard<4;++guard) {
    Window window;TabFunction create(window);create.method_="tabs.create";
    assert(create.Run()==ExtensionFunction::ResponseAction::kLater);drain();
    assert(!create.responded && window.tab_departure_.busy());
    DelegateData replacement;
    if (guard==0) create.permission=false;
    if (guard==1) window.context_->enabled=false;
    if (guard==2) current_delegate=&replacement;
    if (guard==3) window.context_->shutdown=true;
    window.Resolve(true);
    assert(create.responded && !create.error.empty() && create.replies==1 && window.changes==0);
    current_delegate=&delegate;
  }
}
