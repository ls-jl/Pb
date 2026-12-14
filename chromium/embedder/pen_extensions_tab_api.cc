// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// TabFunction::ScopeValid
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include "pen_browser/pen_extensions_tab_api.h"

#include <algorithm>
#include <limits>
#include <memory>
#include <set>
#include <string_view>
#include <utility>

#include "base/check.h"
#include "base/functional/bind.h"
#include "base/location.h"
#include "base/memory/weak_ptr.h"
#include "base/strings/pattern.h"
#include "base/strings/utf_string_conversions.h"
#include "base/supports_user_data.h"
#include "base/task/bind_post_task.h"
#include "content/public/browser/browser_context.h"
#include "content/public/browser/browser_task_traits.h"
#include "content/public/browser/browser_thread.h"
#include "content/public/browser/render_frame_host.h"
#include "extensions/browser/extension_function.h"
#include "extensions/browser/extension_function_registry.h"
#include "extensions/browser/event_router.h"
#include "extensions/browser/extension_registry.h"
#include "extensions/common/permissions/permissions_data.h"
#include "extensions/common/url_pattern_set.h"
#include "mojo/public/cpp/bindings/callback_helpers.h"
#include "url/gurl.h"

namespace pen {
namespace {
namespace api = ::extensions::api;
constexpr char kDelegateKey = 0;

class DelegateData final : public base::SupportsUserData::Data {
 public:
  explicit DelegateData(ExtensionTabDelegate callback);
  ~DelegateData() override;
  ExtensionTabDelegate callback;
  base::WeakPtrFactory<DelegateData> weak_factory{this};
};
DelegateData::DelegateData(ExtensionTabDelegate callback)
    : callback(std::move(callback)) {}
DelegateData::~DelegateData() = default;

DelegateData* DelegateFor(content::BrowserContext* context) {
  return static_cast<DelegateData*>(context->GetUserData(&kDelegateKey));
}
const api::tabs::Tab* FindTab(const ExtensionTabSnapshot& snapshot, int id) {
  const auto it = snapshot.by_id.find(id);
  if (it == snapshot.by_id.end() || it->second.index >= snapshot.tabs.size()) return nullptr;
  const auto& tab = snapshot.tabs[it->second.index];
  return tab.id == id ? &tab : nullptr;
}
bool ValidSnapshot(const ExtensionTabSnapshot& snapshot, bool guest) {
  if (!snapshot.window.id || *snapshot.window.id < 0 || snapshot.window.tabs ||
      snapshot.window.incognito != guest || snapshot.window.type != api::windows::WindowType::kNormal ||
      snapshot.window.state == api::windows::WindowState::kNone ||
      snapshot.tabs.empty() || snapshot.by_id.size() != snapshot.tabs.size() ||
      snapshot.tabs.size() - 1 > static_cast<size_t>(std::numeric_limits<int>::max())) return false;
  size_t active = 0;
  // Equal sizes and a matching ID at every indexed position imply a bijection.
  for (const auto& [id, info] : snapshot.by_id) {
    if (info.index >= snapshot.tabs.size()) return false;
    const auto& tab = snapshot.tabs[info.index];
    if (tab.id != id || id < 0 || tab.window_id != *snapshot.window.id ||
        tab.index != static_cast<int>(info.index) || tab.incognito != guest ||
        tab.status == api::tabs::TabStatus::kNone) return false;
    active += tab.active;
  }
  return active == 1 && (!snapshot.sender_tab_id || snapshot.by_id.contains(*snapshot.sender_tab_id));
}
bool MayRead(const ::extensions::Extension& extension, const api::tabs::Tab& tab,
    const std::optional<std::string>& url) {
  const auto* permissions = extension.permissions_data();
  return (tab.id && permissions->HasAPIPermissionForTab(
      *tab.id, ::extensions::mojom::APIPermissionID::kTab)) ||
      (url && permissions->HasHostPermission(GURL(*url)));
}
struct TabAccess {
  bool committed;
  bool pending;
};
TabAccess AccessFor(const ::extensions::Extension& extension, const api::tabs::Tab& tab) {
  return {MayRead(extension, tab, tab.url), MayRead(extension, tab, tab.pending_url)};
}
void Scrub(base::DictValue& value, TabAccess access) {
  if (!access.committed) {
    value.Remove("url"); value.Remove("title"); value.Remove("favIconUrl");
  }
  if (!access.pending) value.Remove("pendingUrl");
}
base::DictValue TabValue(const api::tabs::Tab& tab, TabAccess access, bool known_last_accessed) {
  auto value = tab.ToValue();
  Scrub(value, access);
  if (!known_last_accessed) value.Remove("lastAccessed");
  return value;
}
bool Match(const std::optional<bool>& expected, bool actual) {
  return !expected || *expected == actual;
}
bool MatchesQuery(const api::tabs::Query::Params::QueryInfo& query,
    const ::extensions::URLPatternSet& urls, const ExtensionTabSnapshot& snapshot,
    const api::tabs::Tab& tab, TabAccess access) {
  // A filter on an unreadable field must not reveal whether it matched.
  if (!access.committed && (query.title || !urls.is_empty())) return false;
  if (!Match(query.active, tab.active) || !Match(query.pinned, tab.pinned) ||
      !Match(query.highlighted, tab.highlighted) || !Match(query.frozen, tab.frozen) ||
      !Match(query.discarded, tab.discarded) || !Match(query.auto_discardable, tab.auto_discardable) ||
      !Match(query.current_window, true) ||
      !Match(query.last_focused_window, snapshot.window.focused) ||
      (query.audible && query.audible != tab.audible) ||
      (query.muted && (!tab.muted_info || *query.muted != tab.muted_info->muted)) ||
      (query.group_id && *query.group_id != tab.group_id) ||
      (query.split_view_id && *query.split_view_id != tab.split_view_id.value_or(-1)) ||
      (query.index && *query.index >= 0 && *query.index != tab.index) ||
      (query.window_id && *query.window_id != api::windows::WINDOW_ID_CURRENT &&
          *query.window_id != tab.window_id) ||
      (query.window_type != api::tabs::WindowType::kNone &&
          std::string_view(api::tabs::ToString(query.window_type)) != api::windows::ToString(snapshot.window.type)) ||
      (query.status != api::tabs::TabStatus::kNone && query.status != tab.status)) return false;
  if (query.title && (!tab.title || !base::MatchPattern(
      base::UTF8ToUTF16(*tab.title), base::UTF8ToUTF16(*query.title)))) return false;
  return urls.is_empty() || (tab.url && urls.MatchesURL(GURL(*tab.url)));
}

class TabFunction final : public ::ExtensionFunction {
 public:
  TabFunction();
 private:
  ~TabFunction() override;
  ResponseAction Run() override;
  bool CanContinue();
  bool ScopeValid() const;
  void Dispatch();
  void Completed(ExtensionTabResult result);
  void OnBrowserContextShutdown() override;
  ExtensionTabCommand command_;
  base::WeakPtr<DelegateData> delegate_;
  std::optional<api::tabs::Query::Params::QueryInfo> query_;
  std::optional<api::windows::QueryOptions> window_options_;
  std::optional<int> requested_tab_;
  std::optional<int> requested_window_;
  ::extensions::URLPatternSet urls_;
  bool pending_ = false;
  base::WeakPtrFactory<TabFunction> weak_factory_{this};
};
TabFunction::TabFunction() = default;
TabFunction::~TabFunction() = default;

ExtensionFunction::ResponseAction TabFunction::Run() {
  DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
  const std::string_view method(name());
  if (method == "tabs.query") {
    auto params = api::tabs::Query::Params::Create(args());
    EXTENSION_FUNCTION_VALIDATE(params);
    query_ = std::move(params->query_info);
    if (query_->url) {
      std::vector<std::string> patterns;
      if (query_->url->as_string) patterns.push_back(*query_->url->as_string);
      else if (query_->url->as_strings) patterns = *query_->url->as_strings;
      std::string error;
      if (!urls_.Populate(patterns, ::URLPattern::SCHEME_ALL, true, &error))
        return RespondNow(Error(std::move(error)));
    }
  } else if (method == "tabs.get") {
    auto params = api::tabs::Get::Params::Create(args());
    EXTENSION_FUNCTION_VALIDATE(params);
    requested_tab_ = params->tab_id;
  } else if (method == "tabs.getCurrent") {
    EXTENSION_FUNCTION_VALIDATE(args().empty());
  } else if (method == "tabs.create") {
    auto params = api::tabs::Create::Params::Create(args());
    EXTENSION_FUNCTION_VALIDATE(params);
    auto& value = params->create_properties;
    if (value.index || value.opener_tab_id || value.pinned ||
        (value.active && value.selected && value.active != value.selected))
      return RespondNow(Error("Pen tabs.create supports URL, active/selected and the current window only"));
    command_.operation = ExtensionTabOperation::kCreate;
    command_.window_id = value.window_id;
    command_.url = value.url.value_or("about:blank");
    command_.active = value.active.value_or(value.selected.value_or(true));
  } else if (method == "tabs.update") {
    auto params = api::tabs::Update::Params::Create(args());
    EXTENSION_FUNCTION_VALIDATE(params);
    auto& value = params->update_properties;
    if (value.highlighted || value.pinned || value.muted || value.opener_tab_id ||
        value.auto_discardable || (value.active && value.selected && value.active != value.selected))
      return RespondNow(Error("Pen tabs.update supports URL and active/selected only"));
    command_.operation = ExtensionTabOperation::kUpdate;
    command_.tab_id = params->tab_id;
    command_.url = std::move(value.url);
    command_.active = value.active ? value.active : value.selected;
  } else if (method == "tabs.remove") {
    auto params = api::tabs::Remove::Params::Create(args());
    EXTENSION_FUNCTION_VALIDATE(params);
    command_.operation = ExtensionTabOperation::kRemove;
    if (params->tab_ids.as_integer) command_.tab_ids.push_back(*params->tab_ids.as_integer);
    else if (params->tab_ids.as_integers) command_.tab_ids = std::move(*params->tab_ids.as_integers);
    std::set<int> unique(command_.tab_ids.begin(), command_.tab_ids.end());
    if (unique.empty() || unique.size() != command_.tab_ids.size())
      return RespondNow(Error("Pen tabs.remove requires distinct native tab IDs"));
  } else if (method == "tabs.reload") {
    auto params = api::tabs::Reload::Params::Create(args());
    EXTENSION_FUNCTION_VALIDATE(params);
    command_.operation = ExtensionTabOperation::kReload;
    command_.tab_id = params->tab_id;
    command_.bypass_cache = params->reload_properties && params->reload_properties->bypass_cache.value_or(false);
  } else if (method == "windows.get") {
    auto params = api::windows::Get::Params::Create(args());
    EXTENSION_FUNCTION_VALIDATE(params);
    requested_window_ = params->window_id;
    window_options_ = std::move(params->query_options);
  } else if (method == "windows.getCurrent") {
    auto params = api::windows::GetCurrent::Params::Create(args());
    EXTENSION_FUNCTION_VALIDATE(params);
    window_options_ = std::move(params->query_options);
  } else if (method == "windows.getLastFocused") {
    auto params = api::windows::GetLastFocused::Params::Create(args());
    EXTENSION_FUNCTION_VALIDATE(params);
    window_options_ = std::move(params->query_options);
  } else if (method == "windows.getAll") {
    auto params = api::windows::GetAll::Params::Create(args());
    EXTENSION_FUNCTION_VALIDATE(params);
    window_options_ = std::move(params->query_options);
  } else if (method == "windows.create") {
    EXTENSION_FUNCTION_VALIDATE(api::windows::Create::Params::Create(args()));
    return RespondNow(Error("Pen has one native window per context; windows.create is unsupported"));
  } else if (method == "windows.update") {
    EXTENSION_FUNCTION_VALIDATE(api::windows::Update::Params::Create(args()));
    return RespondNow(Error("Pen native window mutation is unsupported"));
  } else if (method == "windows.remove") {
    EXTENSION_FUNCTION_VALIDATE(api::windows::Remove::Params::Create(args()));
    return RespondNow(Error("Pen native window removal is unsupported"));
  } else return RespondNow(Error("Unknown Pen tab/window function"));

  if ((requested_tab_ && *requested_tab_ < 0) || (command_.tab_id && *command_.tab_id < 0) ||
      std::any_of(command_.tab_ids.begin(), command_.tab_ids.end(), [](int id) { return id < 0; }))
    return RespondNow(Error("Invalid native tab ID"));
  if (command_.url) {
    GURL url(*command_.url);
    if (!url.is_valid() || !(url.SchemeIsHTTPOrHTTPS() || url == GURL("about:blank")))
      return RespondNow(Error("Pen logical tabs currently support HTTP(S) and about:blank navigation only"));
    command_.url = url.spec();
  }
  if (!browser_context() || !extension()) return RespondNow(Error("Extension context unavailable"));
  auto* data = DelegateFor(browser_context());
  if (!data || data->callback.IsCancelled()) return RespondNow(Error("Native tab delegate unavailable"));
  delegate_ = data->weak_factory.GetWeakPtr();
  command_.caller.extension_id = extension_id();
  command_.caller.user_gesture = user_gesture();
  if (render_frame_host()) command_.caller.document = render_frame_host()->GetWeakDocumentPtr();
  else if (!is_from_service_worker()) return RespondNow(Error("Native extension caller unavailable"));
  command_.caller.still_valid = base::BindRepeating(
      [](base::WeakPtr<TabFunction> function) { return function && function->ScopeValid(); },
      weak_factory_.GetWeakPtr());
  pending_ = true;
  content::GetUIThreadTaskRunner({})->PostTask(FROM_HERE,
      base::BindOnce(&TabFunction::Dispatch, base::RetainedRef(this)));
  return RespondLater();
}
bool TabFunction::CanContinue() {
  if (did_respond()) return false;
  if (!ScopeValid()) {
    Respond(Error("Native tab request cancelled or caller/context changed"));
    return false;
  }
  return true;
}
bool TabFunction::ScopeValid() const {
  if (did_respond()) return false;
  auto* context = browser_context();
  auto* registry = context ? ::extensions::ExtensionRegistry::Get(context) : nullptr;
  if (!context || context->ShutdownStarted() || !delegate_ ||
      DelegateFor(context) != delegate_.get() || delegate_->callback.IsCancelled() ||
      !extension() || !registry || registry->enabled_extensions().GetByID(extension_id()) != extension() ||
      !HasPermission() || (command_.caller.document &&
          !command_.caller.document->AsRenderFrameHostIfValid())) {
    return false;
  }
  return true;
}
void TabFunction::Dispatch() {
  if (!CanContinue()) return;
  auto done = base::BindPostTask(content::GetUIThreadTaskRunner({}),
      base::BindOnce(&TabFunction::Completed, base::RetainedRef(this)));
  auto callback = delegate_->callback;
  callback.Run(command_, mojo::WrapCallbackWithDefaultInvokeIfNotRun(std::move(done),
      ExtensionTabResult(base::unexpected(std::string("Native tab request was abandoned")))));
}
void TabFunction::Completed(ExtensionTabResult result) {
  if (!CanContinue()) return;
  if (!result.has_value()) { Respond(Error(std::move(result).error())); return; }
  auto& snapshot = *result;
  if (!ValidSnapshot(snapshot, browser_context()->IsOffTheRecord())) {
    Respond(Error("Invalid native logical-tab snapshot")); return;
  }
  const std::string_view method(name());
  base::ListValue arguments;
  if (method == "tabs.remove" || method == "tabs.reload") { Respond(NoArguments()); return; }
  auto value = [&](const api::tabs::Tab& tab, TabAccess access) {
    return TabValue(tab, access, snapshot.by_id.at(*tab.id).known_last_accessed);
  };
  if (method == "tabs.query") {
    base::ListValue tabs;
    for (const auto& tab : snapshot.tabs) {
      const auto access = AccessFor(*extension(), tab);
      if (MatchesQuery(*query_, urls_, snapshot, tab, access)) tabs.Append(value(tab, access));
    }
    arguments.Append(std::move(tabs));
  } else if (method.starts_with("tabs.")) {
    auto id = requested_tab_;
    if (method == "tabs.getCurrent") {
      id = snapshot.sender_tab_id;
      if (!id) { Respond(NoArguments()); return; }
    } else if (method == "tabs.create" || method == "tabs.update") id = snapshot.result_tab_id;
    const auto* tab = id ? FindTab(snapshot, *id) : nullptr;
    if (!tab) { Respond(Error("No matching logical tab in this context")); return; }
    arguments.Append(value(*tab, AccessFor(*extension(), *tab)));
  } else {
    bool match = !requested_window_ || *requested_window_ == api::windows::WINDOW_ID_CURRENT ||
        snapshot.window.id == requested_window_;
    if (window_options_ && window_options_->window_types)
      match = match && std::find(window_options_->window_types->begin(), window_options_->window_types->end(),
          snapshot.window.type) != window_options_->window_types->end();
    if (method == "windows.getLastFocused" && !snapshot.window.focused) match = false;
    if (!match && method != "windows.getAll") {
      Respond(Error("No matching actual native window")); return;
    }
    auto window = snapshot.window.ToValue();
    if (window_options_ && window_options_->populate.value_or(false)) {
      base::ListValue tabs;
      for (const auto& tab : snapshot.tabs) tabs.Append(value(tab, AccessFor(*extension(), tab)));
      window.Set("tabs", std::move(tabs));
    }
    if (method == "windows.getAll") {
      base::ListValue windows;
      if (match) windows.Append(std::move(window));
      arguments.Append(std::move(windows));
    } else arguments.Append(std::move(window));
  }
  Respond(ArgumentList(std::move(arguments)));
}
void TabFunction::OnBrowserContextShutdown() {
  if (pending_ && !did_respond()) Respond(Error("Native tab context shut down"));
}

struct TabEvent {
  ::extensions::events::HistogramValue histogram;
  std::string name;
  int id;
  int window_id;
  std::optional<api::tabs::Tab> tab;
  base::DictValue changes;
  bool known_last_accessed = false;
};
std::optional<base::ListValue> EventArguments(const TabEvent& event,
    const ::extensions::Extension& extension) {
  base::ListValue arguments;
  if (event.name == "tabs.onRemoved") {
    base::DictValue info;
    info.Set("windowId", event.window_id); info.Set("isWindowClosing", false);
    arguments.Append(event.id); arguments.Append(std::move(info));
  } else if (event.name == "tabs.onActivated") {
    base::DictValue info;
    info.Set("windowId", event.window_id); info.Set("tabId", event.id);
    arguments.Append(std::move(info));
  } else {
    if (!event.tab) return std::nullopt;
    const auto access = AccessFor(extension, *event.tab);
    if (event.name == "tabs.onUpdated") {
      auto changes = event.changes.Clone();
      Scrub(changes, access);
      if (changes.empty()) return std::nullopt;
      arguments.Append(event.id); arguments.Append(std::move(changes));
    }
    arguments.Append(TabValue(*event.tab, access, event.known_last_accessed));
  }
  return arguments;
}
base::DictValue ChangedFields(const api::tabs::Tab& before, const api::tabs::Tab& after) {
  base::DictValue changes;
  if (before.url != after.url && after.url) changes.Set("url", *after.url);
  if (before.pending_url != after.pending_url && after.pending_url) changes.Set("pendingUrl", *after.pending_url);
  if (before.title != after.title && after.title) changes.Set("title", *after.title);
  if (before.fav_icon_url != after.fav_icon_url && after.fav_icon_url) changes.Set("favIconUrl", *after.fav_icon_url);
  if (before.status != after.status) changes.Set("status", api::tabs::ToString(after.status));
  if (before.discarded != after.discarded) changes.Set("discarded", after.discarded);
  if (before.frozen != after.frozen) changes.Set("frozen", after.frozen);
  if (before.pinned != after.pinned) changes.Set("pinned", after.pinned);
  if (before.audible != after.audible && after.audible) changes.Set("audible", *after.audible);
  if (after.muted_info && (!before.muted_info || before.muted_info->muted != after.muted_info->muted))
    changes.Set("mutedInfo", after.muted_info->ToValue());
  return changes;
}
}  // namespace

void SetExtensionTabApiDelegate(content::BrowserContext* context, ExtensionTabDelegate callback) {
  DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
  CHECK(context);
  if (callback.is_null()) { context->RemoveUserData(&kDelegateKey); return; }
  CHECK(!context->ShutdownStarted());
  context->SetUserData(&kDelegateKey, std::make_unique<DelegateData>(std::move(callback)));
}
void RegisterPenExtensionsTabApiFunctions(ExtensionFunctionRegistry* registry) {
  CHECK(registry);
  using Entry = ExtensionFunctionRegistry::FactoryEntry;
  constexpr Entry entries[] = {
    {&NewExtensionFunction<TabFunction>, "tabs.query", ::extensions::functions::TABS_QUERY},
    {&NewExtensionFunction<TabFunction>, "tabs.get", ::extensions::functions::TABS_GET},
    {&NewExtensionFunction<TabFunction>, "tabs.getCurrent", ::extensions::functions::TABS_GETCURRENT},
    {&NewExtensionFunction<TabFunction>, "tabs.create", ::extensions::functions::TABS_CREATE},
    {&NewExtensionFunction<TabFunction>, "tabs.update", ::extensions::functions::TABS_UPDATE},
    {&NewExtensionFunction<TabFunction>, "tabs.remove", ::extensions::functions::TABS_REMOVE},
    {&NewExtensionFunction<TabFunction>, "tabs.reload", ::extensions::functions::TABS_RELOAD},
    {&NewExtensionFunction<TabFunction>, "windows.get", ::extensions::functions::WINDOWS_GET},
    {&NewExtensionFunction<TabFunction>, "windows.getCurrent", ::extensions::functions::WINDOWS_GETCURRENT},
    {&NewExtensionFunction<TabFunction>, "windows.getLastFocused", ::extensions::functions::WINDOWS_GETLASTFOCUSED},
    {&NewExtensionFunction<TabFunction>, "windows.getAll", ::extensions::functions::WINDOWS_GETALL},
    {&NewExtensionFunction<TabFunction>, "windows.create", ::extensions::functions::WINDOWS_CREATE},
    {&NewExtensionFunction<TabFunction>, "windows.update", ::extensions::functions::WINDOWS_UPDATE},
    {&NewExtensionFunction<TabFunction>, "windows.remove", ::extensions::functions::WINDOWS_REMOVE},
  };
  for (const auto& entry : entries) registry->Register(entry);
}

void DispatchExtensionTabEvents(content::BrowserContext* context,
    const ExtensionTabSnapshot* before, const ExtensionTabSnapshot& after) {
  DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
  if (!context || context->ShutdownStarted()) return;
  auto* data = DelegateFor(context);
  if (!data || data->callback.IsCancelled()) return;
  auto scope = data->weak_factory.GetWeakPtr();
  auto* registry = ::extensions::ExtensionRegistry::Get(context);
  auto* router = ::extensions::EventRouter::Get(context);
  if (!registry || !router) return;
  auto listening = [&](const std::string& name) {
    for (const auto& extension : registry->enabled_extensions())
      if (router->ExtensionHasEventListener(extension->id(), name)) return true;
    return false;
  };
  const bool removed = listening("tabs.onRemoved");
  const bool created = listening("tabs.onCreated");
  const bool updated = listening("tabs.onUpdated");
  const bool activated = listening("tabs.onActivated");
  if (!removed && !created && !updated && !activated) return;
  if (!ValidSnapshot(after, context->IsOffTheRecord())) return;
  std::vector<std::shared_ptr<TabEvent>> events;
  auto add = [&](auto histogram, const char* name, int id, const api::tabs::Tab* tab = nullptr) {
    auto event = std::make_shared<TabEvent>();
    event->histogram = histogram; event->name = name;
    event->id = id; event->window_id = *after.window.id;
    if (tab) {
      event->tab = tab->Clone();
      event->known_last_accessed = after.by_id.at(id).known_last_accessed;
    }
    events.push_back(event);
    return event;
  };
  std::optional<int> old_active;
  if (before && (removed || activated)) {
    for (const auto& tab : before->tabs) {
      if (removed && tab.id && !after.by_id.contains(*tab.id))
        add(::extensions::events::TABS_ON_REMOVED, "tabs.onRemoved", *tab.id);
      if (tab.active) old_active = tab.id;
    }
  }
  if (created || updated || activated) {
    for (const auto& tab : after.tabs) {
      const auto* previous = before && (created || updated) ? FindTab(*before, *tab.id) : nullptr;
      if (!previous && created) {
        add(::extensions::events::TABS_ON_CREATED, "tabs.onCreated", *tab.id, &tab);
      } else if (previous && updated) {
        auto changes = ChangedFields(*previous, tab);
        if (!changes.empty()) {
          auto event = add(::extensions::events::TABS_ON_UPDATED, "tabs.onUpdated", *tab.id, &tab);
          event->changes = std::move(changes);
        }
      }
      if (activated && tab.active && tab.id != old_active)
        add(::extensions::events::TABS_ON_ACTIVATED, "tabs.onActivated", *tab.id);
    }
  }
  if (events.empty()) return;
  // No snapshot references past this point: a callback can replace the
  // baseline, disable an extension or tear down the whole Window.
  std::vector<std::string> extensions;
  for (const auto& extension : registry->enabled_extensions()) extensions.push_back(extension->id());
  for (const auto& event : events) for (const auto& id : extensions) {
    // Each dispatch may reenter native lifecycle observers and destroy Window.
    if (!scope || scope->callback.IsCancelled() || context->ShutdownStarted()) return;
    auto* extension = registry->enabled_extensions().GetByID(id);
    if (!extension || !router->ExtensionHasEventListener(id, event->name)) continue;
    auto arguments = EventArguments(*event, *extension);
    if (!arguments) continue;
    auto dispatch = std::make_unique<::extensions::Event>(
        event->histogram, event->name, std::move(*arguments), context);
    dispatch->will_dispatch_callback = base::BindRepeating(
        [](base::WeakPtr<DelegateData> scope, content::BrowserContext* expected,
            std::string expected_id, std::shared_ptr<TabEvent> event,
            content::BrowserContext* listener_context, ::extensions::mojom::ContextType,
            const ::extensions::Extension* listener, const base::DictValue*,
            std::optional<base::ListValue>& arguments, ::extensions::mojom::EventFilteringInfoPtr&,
            bool*) {
          if (!scope || scope->callback.IsCancelled() || listener_context != expected ||
              !listener || listener->id() != expected_id ||
              expected->ShutdownStarted()) return false;
          auto* registry = ::extensions::ExtensionRegistry::Get(expected);
          if (!registry || registry->enabled_extensions().GetByID(expected_id) != listener) return false;
          // Recompute at final dispatch too, including lazy-worker wakeup.
          arguments = EventArguments(*event, *listener);
          return arguments.has_value();
        }, scope, context, id, event);
    router->DispatchEventToExtension(id, std::move(dispatch));
  }
}
}  // namespace pen
