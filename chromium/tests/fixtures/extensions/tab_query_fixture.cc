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
// Executes production query/redaction helpers; Chromium types are boundaries.
#include <algorithm>
#include <cassert>
#include <limits>
#include <map>
#include <optional>
#include <set>
#include <string>
#include <string_view>
#include <utility>
#include <variant>
#include <vector>

struct GURL {
  explicit GURL(std::string value): value(std::move(value)) {}
  std::string value;
  bool is_valid() const { return value == "about:blank" || SchemeIsHTTPOrHTTPS(); }
  bool SchemeIsHTTPOrHTTPS() const { return value.starts_with("http://") || value.starts_with("https://"); }
  bool is_empty() const { return value.empty(); }
  const std::string& spec() const { return value; }
  bool operator==(const GURL&) const = default;
};
namespace base {
struct DictValue {
  inline static size_t constructed=0;
  DictValue() { ++constructed; }
  std::map<std::string,std::string> fields;
  DictValue Clone() const { return *this; }
  void Remove(const char* key) { fields.erase(key); }
  void Set(const char* key, bool value) { fields[key]=value?"true":"false"; }
  void Set(const char* key, int value) { fields[key]=std::to_string(value); }
  void Set(const char* key,const std::string& value) { fields[key]=value; }
  void Set(const char* key,const char* value) { fields[key]=value; }
  void Set(const char* key,const DictValue& value) { fields[key]=value.fields.at("muted"); }
  template<class T> void Set(const char* key,T value) { fields[key]=std::to_string(value.values.size()); }
  bool empty() const { return fields.empty(); }
};
struct ListValue {
  std::vector<std::variant<int,DictValue,std::vector<DictValue>>> values;
  void Append(int value) { values.emplace_back(value); }
  void Append(DictValue value) { values.emplace_back(std::move(value)); }
  void Append(ListValue value) {
    std::vector<DictValue> list;
    for (auto& entry:value.values) list.push_back(std::get<DictValue>(std::move(entry)));
    values.emplace_back(std::move(list));
  }
};
std::string UTF8ToUTF16(const std::string& value) { return value; }
bool MatchPattern(const std::string& value,const std::string& pattern) {
  return pattern=="*" || pattern==value;
}
}
struct ParseArgs {
  std::vector<int> ids;
  std::optional<bool> active;
  std::optional<std::string> url;
  bool empty() const { return ids.empty() && !active && !url; }
};
namespace extensions {
namespace events {
enum HistogramValue { TABS_ON_REMOVED,TABS_ON_CREATED,TABS_ON_ACTIVATED,TABS_ON_UPDATED };
}
namespace mojom { enum class APIPermissionID { kTab }; }
struct Permissions {
  std::set<int> tab_grants;
  std::set<std::string> hosts;
  bool HasAPIPermissionForTab(int tab,mojom::APIPermissionID) const { return tab_grants.contains(tab); }
  bool HasHostPermission(const GURL& url) const { return hosts.contains(url.value); }
};
struct Extension {
  Permissions permissions;
  std::string id() const { return "fixture"; }
  const Permissions* permissions_data() const { return &permissions; }
};
struct URLPatternSet {
  std::set<std::string> patterns;
  bool is_empty() const { return patterns.empty(); }
  bool MatchesURL(const GURL& url) const { return patterns.contains(url.value); }
  bool Populate(const std::vector<std::string>& values,int,bool,std::string*) {
    patterns.insert(values.begin(),values.end());return true;
  }
};
}
namespace api {
namespace windows {
constexpr int WINDOW_ID_CURRENT=-2, WINDOW_ID_NONE=-1;
enum class WindowType { kNormal };
enum class WindowState { kNone,kNormal,kFullscreen,kMinimized,kMaximized };
const char* ToString(WindowType) { return "normal"; }
struct Window {
  std::optional<int> id=1;
  std::optional<std::vector<int>> tabs;
  bool focused=true,incognito=false,always_on_top=false;
  int left=0,top=0,width=936,height=280;
  WindowType type=WindowType::kNormal;
  WindowState state=WindowState::kNormal;
  Window Clone() const { return *this; }
  base::DictValue ToValue() const { base::DictValue value;value.Set("id",id.value_or(-1));return value; }
};
}
namespace tabs {
enum class WindowType { kNone,kNormal };
enum class TabStatus { kNone,kLoading,kComplete,kUnloaded };
const char* ToString(TabStatus status) { return status==TabStatus::kLoading?"loading":"complete"; }
const char* ToString(WindowType) { return "normal"; }
enum class MutedInfoReason { kNone };
struct MutedInfo {
  bool muted=false;
  MutedInfoReason reason=MutedInfoReason::kNone;
  base::DictValue ToValue() const { base::DictValue value;value.Set("muted",muted);return value; }
};
struct Tab {
  std::optional<int> id=7,split_view_id;
  int window_id=1,index=0,group_id=-1;
  bool active=true,selected=true,pinned=false,highlighted=true,frozen=false,discarded=false,
      auto_discardable=false,incognito=false;
  int width=0,height=0;
  double last_accessed=0;
  std::optional<bool> audible=false;
  std::optional<MutedInfo> muted_info;
  std::optional<std::string> url="https://allowed.test/",title="Private title",
      fav_icon_url="https://allowed.test/favicon.ico",pending_url="https://other.test/";
  TabStatus status=TabStatus::kComplete;
  inline static size_t clones=0;
  Tab Clone() const { ++clones;return *this; }
  base::DictValue ToValue() const {
    base::DictValue value;
    value.fields["lastAccessed"]="123";
    if(url)value.fields["url"]=*url;
    if(title)value.fields["title"]=*title;
    if(fav_icon_url)value.fields["favIconUrl"]=*fav_icon_url;
    if(pending_url)value.fields["pendingUrl"]=*pending_url;
    return value;
  }
};
namespace Query {
struct Params {
  struct QueryInfo {
    std::optional<bool> active,pinned,highlighted,frozen,discarded,auto_discardable,
        current_window,last_focused_window,audible,muted;
    std::optional<int> group_id,split_view_id,index,window_id;
    WindowType window_type=WindowType::kNone;
    TabStatus status=TabStatus::kNone;
    std::optional<std::string> title;
    struct URL { std::optional<std::string> as_string;std::optional<std::vector<std::string>> as_strings; };
    std::optional<URL> url;
  };
  QueryInfo query_info;
  static std::optional<Params> Create(const ParseArgs&) { return Params{}; }
};
}
}
}
namespace extensions { namespace api = ::api; }
struct CountingLess {
  using is_transparent=void;
  inline static size_t comparisons=0;
  bool operator()(auto a,auto b) const { ++comparisons;return a<b; }
};
PRODUCTION_SNAPSHOT;
PRODUCTION_QUERY
PRODUCTION_EVENTS

int main() {
  extensions::Extension extension;
  ExtensionTabSnapshot snapshot;
  api::tabs::Tab source;
  api::tabs::Query::Params::QueryInfo query;
  extensions::URLPatternSet urls;
  for (int i=0;i<16;++i) {
    auto tab=source.Clone();tab.id=i+1;tab.index=i;tab.active=i==0;
    snapshot.by_id[*tab.id]={snapshot.tabs.size(),false};
    snapshot.tabs.push_back(std::move(tab));
  }
  assert(ValidSnapshot(snapshot,false));
  auto matches=[&](const auto& tab) {
    return MatchesQuery(query,urls,snapshot,tab,AccessFor(extension,tab));
  };
  size_t count=0;
  for (const auto& tab:snapshot.tabs)
    count+=matches(tab);
  assert(count==16);
  query.index=15;
  assert(matches(snapshot.tabs.back()));
  query.index.reset();
  auto invalid=snapshot;
  invalid.tabs.back().id=invalid.tabs.front().id;assert(!ValidSnapshot(invalid,false));
  invalid=snapshot;invalid.tabs.back().id=-1;assert(!ValidSnapshot(invalid,false));
  invalid=snapshot;invalid.tabs.back().id.reset();assert(!ValidSnapshot(invalid,false));
  invalid=snapshot;invalid.tabs.back().index=std::numeric_limits<int>::max();
  assert(!ValidSnapshot(invalid,false));
  invalid=snapshot;invalid.tabs.back().active=true;assert(!ValidSnapshot(invalid,false));
  invalid=snapshot;invalid.sender_tab_id=999;assert(!ValidSnapshot(invalid,false));
  invalid=snapshot;invalid.tabs.back().incognito=true;assert(!ValidSnapshot(invalid,false));
  assert(!ValidSnapshot(snapshot,true));
  invalid=snapshot;invalid.by_id.at(1).index=16;assert(!ValidSnapshot(invalid,false));
  invalid=snapshot;invalid.by_id.erase(1);assert(!ValidSnapshot(invalid,false));
  snapshot.by_id.erase(*snapshot.tabs.back().id);
  snapshot.tabs.back().id=std::numeric_limits<int>::max();
  snapshot.by_id[*snapshot.tabs.back().id]={15,false};
  assert(ValidSnapshot(snapshot,false));
  query.title="Private title";
  count=0;
  for (const auto& tab:snapshot.tabs)
    count+=matches(tab);
  assert(count==0);
  extension.permissions.tab_grants.insert(*snapshot.tabs.back().id);
  for (const auto& tab:snapshot.tabs)
    count+=matches(tab);
  assert(count==1);
  extension.permissions.tab_grants.clear();query.title.reset();
  for(int id : {-3,-2,-1,0,1,2}) {
    query.window_id=id;
    assert(matches(source)==(id==-2 || id==1));
  }
  query.window_id.reset();
  auto value=[&](const auto& caller,bool known=false) {
    return TabValue(source,AccessFor(caller,source),known).fields;
  };
  auto hidden=value(extension);
  assert(!hidden.contains("url") && !hidden.contains("title") &&
         !hidden.contains("favIconUrl") && !hidden.contains("pendingUrl"));
  query.title="Private title";
  assert(!matches(source));
  query.title.reset();urls.patterns.insert(*source.url);
  assert(!matches(source));
  extension.permissions.hosts.insert(*source.url);
  auto allowed=value(extension);
  assert(allowed.contains("url") && allowed.contains("title") &&
         allowed.contains("favIconUrl") && !allowed.contains("pendingUrl"));
  assert(matches(source));
  assert(!allowed.contains("lastAccessed"));
  assert(value(extension,true).contains("lastAccessed"));
  TabEvent event{};
  event.id=7;event.window_id=1;
  event.name="tabs.onUpdated";event.tab=source.Clone();
  event.changes.fields={{"url",*source.url},{"title",*source.title},
      {"favIconUrl",*source.fav_icon_url},{"pendingUrl",*source.pending_url}};
  auto arguments=EventArguments(event,extension);
  assert(arguments && arguments->values.size()==3);
  const auto& changes=std::get<base::DictValue>(arguments->values[1]).fields;
  assert(changes.size()==3 && !changes.contains("pendingUrl"));
  extension.permissions.hosts.clear();
  assert(!EventArguments(event,extension));
  event.changes.fields["status"]="loading";
  arguments=EventArguments(event,extension);
  assert(arguments && std::get<base::DictValue>(arguments->values[1]).fields.size()==1);
  const auto& redacted=std::get<base::DictValue>(arguments->values[2]).fields;
  assert(!redacted.contains("url") && !redacted.contains("title") && !redacted.contains("pendingUrl"));
  extension.permissions.tab_grants.insert(7);
  allowed=value(extension);
  assert(allowed.contains("url") && allowed.contains("pendingUrl") && allowed.contains("title"));
  assert(EventArguments(event,extension));
  extension.permissions.tab_grants.clear();
  assert(!value(extension).contains("url"));
  extension.permissions.hosts.insert(*source.pending_url);
  assert(value(extension).contains("pendingUrl") && !value(extension).contains("url") && !matches(source));
  extensions::Extension independent_profile;
  assert(!value(independent_profile).contains("url"));
}
