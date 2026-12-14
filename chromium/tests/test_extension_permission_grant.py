#!/usr/bin/env python3
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 Pb 测试编排、项目参数及结果核对。
# Only Pb test orchestration, project parameters and result checks.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Run extracted production permissions handlers, not a parallel grant model.

Real pinned Base JSON/callbacks/refcounting, generated API value validation,
PermissionSet/API/URLPattern algebra, USB value parsing and Chrome warning-rule
selection are compiled. Browser/extension registry, manifest lookup, updater
side effects, UI task queue, prompt and IPC are explicit test boundaries.
Warning text localization and host display formatting are boundaries; this does
not qualify localized UI, real prefs/network propagation, ARM runtime or devices.
Only scratch host-test objects are built; never runs GN/Ninja or edits production.
"""

import hashlib
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest

from check_application_chromium_syntax import flags
from test_guest_extension_retirement import extract_method

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'chromium/embedder/pen_extensions_api.cc'
CHROMIUM = Path(os.environ.get('CHROMIUM_SOURCE',
    '/srv/Pb-build/research/chromium/chromium-150'))
OUTPUT = CHROMIUM / 'out/dictpen-arm64'
HOST = OUTPUT / 'clang_x64'

HARNESS = r'''
#include "pen_extensions.h"
#include "base/at_exit.h"
#include "base/command_line.h"
#include "base/functional/bind.h"
#include "base/json/json_reader.h"
#include "base/json/json_writer.h"
#include "base/memory/ref_counted.h"
#include "base/memory/raw_ptr.h"
#include "base/no_destructor.h"
#include "base/scoped_observation.h"
#include "base/strings/string_number_conversions.h"
#include "base/strings/utf_string_conversions.h"
#include "base/task/bind_post_task.h"
#include "base/task/single_thread_task_runner.h"
#include "base/values.h"
#include "chrome/common/extensions/api/permissions.h"
#include "chrome/common/extensions/permissions/chrome_permission_message_rules.h"
#include "extensions/common/alias.h"
#include "extensions/common/manifest.h"
#include "extensions/common/permissions/permission_set.h"
#include "extensions/common/permissions/permissions_info.h"
#include "extensions/common/permissions/set_disjunction_permission.h"
#include "extensions/common/permissions/usb_device_permission_data.h"
#include "extensions/common/url_pattern.h"
#include "mojo/public/cpp/bindings/callback_helpers.h"
#include "ui/base/l10n/l10n_util.h"
#include "url/url_constants.h"
#include <algorithm>
#include <deque>
#include <iostream>
#include <map>
#include <optional>
#include <set>
#include <string>
#include <vector>

void Require(bool condition, const char* error) {
  if (!condition) { std::cerr << error << '\n'; std::exit(31); }
}

// Localization-resource boundary only: real rule IDs/selection remain intact.
namespace l10n_util {
std::u16string GetStringUTF16(int id) { return u"resource:" + base::NumberToString16(id); }
std::u16string GetStringFUTF16(int id, const std::vector<std::u16string>&,
                             std::vector<size_t>*) { return GetStringUTF16(id); }
std::u16string GetStringFUTF16(int id, const std::u16string&) { return GetStringUTF16(id); }
std::u16string GetStringFUTF16(int id, const std::u16string&, const std::u16string&) {
  return GetStringUTF16(id);
}
std::u16string GetStringFUTF16(int id, const std::u16string&, const std::u16string&,
                             const std::u16string&) { return GetStringUTF16(id); }
}

namespace boundary {
class Queue final : public base::SingleThreadTaskRunner {
 public:
  bool PostDelayedTask(const base::Location&, base::OnceClosure task, base::TimeDelta) override {
    tasks.push_back(std::move(task)); return true;
  }
  bool PostNonNestableDelayedTask(const base::Location& from, base::OnceClosure task,
                                 base::TimeDelta delay) override {
    return PostDelayedTask(from, std::move(task), delay);
  }
  bool RunsTasksInCurrentSequence() const override { return true; }
  void Step() { Require(!tasks.empty(), "missing queued callback"); auto task = std::move(tasks.front());
    tasks.pop_front(); std::move(task).Run(); }
  void Drain() { int count = 0; while (!tasks.empty()) { Require(++count < 100, "callback loop"); Step(); } }
  std::deque<base::OnceClosure> tasks;
 private:
  ~Queue() override = default;
};
scoped_refptr<Queue> queue;
base::OnceClosure warning_hook;
int warning_queries = 0, optional_grants = 0, runtime_grants = 0;
bool apply_updates = true;
std::unique_ptr<extensions::PermissionSet> last_optional, last_runtime;
}

namespace content {
class RenderFrameHost;
struct WeakDocumentPtr {
  std::shared_ptr<bool> live;
  RenderFrameHost* AsRenderFrameHostIfValid() const {
    return *live ? reinterpret_cast<RenderFrameHost*>(uintptr_t{1}) : nullptr;
  }
};
class RenderFrameHost {
 public:
  WeakDocumentPtr GetWeakDocumentPtr() { return {live}; }
  std::shared_ptr<bool> live = std::make_shared<bool>(true);
};
struct BrowserContext {
  bool ShutdownStarted() const { return stopped; }
  bool stopped = false, file_access = false;
};
struct TaskTraits {};
scoped_refptr<base::SingleThreadTaskRunner> GetUIThreadTaskRunner(TaskTraits) { return boundary::queue; }
inline constexpr char kChromeUIScheme[] = "chrome";
}

namespace extensions {
using mojom::APIPermissionID;
// Manifest/Extension lookups are boundaries; permission objects are upstream.
class PermissionsData {
 public:
  const PermissionSet& active_permissions() const { return *active; }
  const PermissionSet& withheld_permissions() const { return *withheld; }
  std::unique_ptr<PermissionSet> active = std::make_unique<PermissionSet>();
  std::unique_ptr<PermissionSet> withheld = std::make_unique<PermissionSet>();
};
class Extension {
 public:
  static constexpr int kValidHostPermissionSchemes = URLPattern::SCHEME_ALL;
  const std::string& id() const { return id_; }
  std::string name() const { return "Boundary Extension"; }
  Manifest::Type GetType() const { return Manifest::Type::kExtension; }
  PermissionsData* permissions_data() const { return const_cast<PermissionsData*>(&data); }
  std::string id_ = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
  PermissionsData data;
  std::unique_ptr<PermissionSet> required = std::make_unique<PermissionSet>();
  std::unique_ptr<PermissionSet> optional = std::make_unique<PermissionSet>();
};
class PermissionsParser {
 public:
  static const PermissionSet& GetRequiredPermissions(const Extension* e) { return *e->required; }
  static const PermissionSet& GetOptionalPermissions(const Extension* e) { return *e->optional; }
};
class UserScript {
 public:
  static int ValidUserScriptSchemes() { return URLPattern::SCHEME_ALL & ~URLPattern::SCHEME_CHROMEUI; }
};
class ExtensionPrefs {
 public:
  static ExtensionPrefs* Get(content::BrowserContext* c) { static ExtensionPrefs prefs; prefs.context = c; return &prefs; }
  bool AllowFileAccess(const std::string&) const { return context->file_access; }
  raw_ptr<content::BrowserContext> context = nullptr;
};
enum class UnloadedExtensionReason { DISABLE };
class ExtensionRegistry;
class ExtensionRegistryObserver {
 public:
  virtual ~ExtensionRegistryObserver() = default;
  virtual void OnExtensionUnloaded(content::BrowserContext*, const Extension*, UnloadedExtensionReason) {}
  virtual void OnShutdown(ExtensionRegistry*) {}
};
class ExtensionRegistry {
 public:
  static ExtensionRegistry* Get(content::BrowserContext* c) { return &registries[c]; }
  void AddObserver(ExtensionRegistryObserver* o) { observers.insert(o); }
  void RemoveObserver(ExtensionRegistryObserver* o) { observers.erase(o); }
  const ExtensionRegistry& enabled_extensions() const { return *this; }
  const Extension* GetByID(const std::string&) const { return enabled; }
  void Unload(content::BrowserContext* c) {
    auto snapshot = observers;
    auto* old = enabled.get(); enabled = nullptr;
    for (auto* o : snapshot) o->OnExtensionUnloaded(c, old, UnloadedExtensionReason::DISABLE);
  }
  raw_ptr<const Extension> enabled = nullptr;
  std::set<ExtensionRegistryObserver*> observers;
  static inline std::map<content::BrowserContext*, ExtensionRegistry> registries;
};
class ExtensionManagementClient {
 public:
  bool IsPermissionSetAllowed(const Extension*, const PermissionSet&) { ++checks; return allowed; }
  bool allowed = true;
  int checks = 0;
};
class ExtensionsBrowserClient {
 public:
  static ExtensionsBrowserClient* Get() { static ExtensionsBrowserClient client; return &client; }
  ExtensionManagementClient* GetExtensionManagementClient(content::BrowserContext*) { return &policy; }
  ExtensionManagementClient policy;
};
class PermissionsUpdater {
 public:
  enum class RemoveType { kSoft };
  explicit PermissionsUpdater(content::BrowserContext*) {}
  void GrantOptionalPermissions(const Extension& e, const PermissionSet& set, base::OnceClosure done) {
    ++boundary::optional_grants; boundary::last_optional = set.Clone();
    if (boundary::apply_updates)
      e.permissions_data()->active = PermissionSet::CreateUnion(e.permissions_data()->active_permissions(), set);
    std::move(done).Run();
  }
  void GrantRuntimePermissions(const Extension& e, const PermissionSet& set, base::OnceClosure done) {
    ++boundary::runtime_grants; boundary::last_runtime = set.Clone();
    if (boundary::apply_updates)
      e.permissions_data()->active = PermissionSet::CreateUnion(e.permissions_data()->active_permissions(), set);
    std::move(done).Run();
  }
  void RevokeOptionalPermissions(const Extension&, const PermissionSet&, RemoveType, base::OnceClosure done) {
    std::move(done).Run();
  }
};

class USBValuePermission final : public SetDisjunctionPermission<UsbDevicePermissionData, USBValuePermission> {
 public:
  explicit USBValuePermission(const APIPermissionInfo* info) : SetDisjunctionPermission(info) {}
  bool FromValue(const base::Value*, std::string*, std::vector<std::string>*) override;
  PermissionIDSet GetPermissions() const override {
    PermissionIDSet ids; ids.insert(mojom::APIPermissionID::kUsbDeviceUnknownVendor); return ids;
  }
};
ACTUAL_USB_FROM_VALUE

// Host display normalization is a boundary, not host authorization/algebra.
namespace permission_message_util {
std::set<std::string> GetDistinctHosts(const URLPatternSet& hosts, bool, bool) {
  std::set<std::string> names; for (const auto& p : hosts) if (p.scheme() != "file") names.insert(p.host());
  return names;
}
}
class ExtensionsClient {
 public:
  static ExtensionsClient* Get() { static ExtensionsClient c; return &c; }
  void FilterHostPermissions(const URLPatternSet& source, URLPatternSet* result, PermissionIDSet*) {
    for (const auto& pattern : source) result->AddPattern(pattern);
  }
};
// These methods are the extracted Chrome provider bodies, with only their
// owner qualifier renamed. The real GetAllRules() table is compiled unchanged.
class PermissionMessageProvider {
 public:
  static const PermissionMessageProvider* Get() {
    ++boundary::warning_queries;
    if (boundary::warning_hook) std::move(boundary::warning_hook).Run();
    static PermissionMessageProvider provider; return &provider;
  }
  PermissionIDSet GetAllPermissionIDs(const PermissionSet&, Manifest::Type) const;
  PermissionMessages GetPermissionMessages(const PermissionIDSet&) const;
  PermissionMessages GetPermissionMessagesHelper(const PermissionIDSet&,
      const std::vector<ChromePermissionMessageRule>&) const;
  void AddAPIPermissions(const PermissionSet&, PermissionIDSet*) const;
  void AddManifestPermissions(const PermissionSet&, PermissionIDSet*) const;
  void AddHostPermissions(const PermissionSet&, PermissionIDSet*, Manifest::Type) const;
};
ACTUAL_PROVIDER_METHODS
}

namespace permissions_api = ::extensions::api::permissions;
namespace ext = ::extensions;
namespace pen {
struct PenExtensionPermissionPrompt {
  std::string extension_id, extension_name;
  permissions_api::Permissions requested;
  std::vector<std::u16string> warnings;
};
}
struct PromptConfig {
  base::RepeatingCallback<void(content::BrowserContext*, pen::PenExtensionPermissionPrompt,
                               base::OnceCallback<void(bool)>)> callback;
};
struct UIData { std::shared_ptr<PromptConfig> prompt; };
namespace boundary {
content::BrowserContext* expected_context = nullptr;
int prompts = 0;
base::OnceCallback<void(bool)> approval;
}
std::map<content::BrowserContext*, UIData> ui_data;
UIData* GetUI(content::BrowserContext* c) { auto it = ui_data.find(c); return it == ui_data.end() ? nullptr : &it->second; }

// ExtensionFunction / IPC boundary. Actual Run/CanContinue/Reply are below.
class ExtensionFunction : public base::RefCountedThreadSafe<ExtensionFunction> {
 public:
  struct ResponseValue { std::optional<bool> value; std::string error; };
  using ResponseAction = int;
  virtual bool ShouldKeepWorkerAliveIndefinitely() { return false; }
  void Start() { Run(); }
  void FireShutdown() { context->stopped = true; OnBrowserContextShutdown(); }
  content::BrowserContext* browser_context() const { return context; }
  const ext::Extension* extension() const { return caller; }
  std::string extension_id() const { return caller ? caller->id() : ""; }
  content::RenderFrameHost* render_frame_host() const { return frame; }
  bool is_from_service_worker() const { return worker; }
  bool did_respond() const { return replies != 0; }
  bool HasPermission() const { return api_allowed; }
  const std::string& name() const { return method; }
  const base::ListValue& args() const { return arguments; }
  bool user_gesture() const { return gesture; }
  ResponseValue Error(std::string error) { return {std::nullopt, std::move(error)}; }
  ResponseValue WithArguments(bool result) { return {result, ""}; }
  ResponseValue ArgumentList(base::ListValue) { return {true, ""}; }
  void Respond(ResponseValue result) { Require(replies++ == 0, "double IPC reply"); response = std::move(result); }
  ResponseAction RespondNow(ResponseValue result) { Respond(std::move(result)); return 0; }
  ResponseAction RespondLater() { return 1; }
  raw_ptr<content::BrowserContext> context = nullptr;
  raw_ptr<const ext::Extension> caller = nullptr;
  raw_ptr<content::RenderFrameHost> frame = nullptr;
  bool gesture = true, worker = true, api_allowed = true;
  std::string method = "permissions.request";
  base::ListValue arguments;
  int replies = 0;
  ResponseValue response;
 protected:
  friend class base::RefCountedThreadSafe<ExtensionFunction>;
  virtual ~ExtensionFunction() = default;
  virtual ResponseAction Run() = 0;
  virtual void OnBrowserContextShutdown() {}
};
#undef DCHECK_CURRENTLY_ON
#define DCHECK_CURRENTLY_ON(value) ((void)0)
ACTUAL_PACK_PARSE_CONTAINS
ACTUAL_FUNCTION_CLASSES

std::unique_ptr<ext::APIPermission> MakeUSB(const ext::APIPermissionInfo* info) {
  return std::make_unique<ext::USBValuePermission>(info);
}
void RegisterPermissionDescriptors() {
  using ID = ext::mojom::APIPermissionID;
  const ext::APIPermissionInfo::InitInfo descriptors[] = {
      {ID::kStorage, "storage"}, {ID::kTab, "tabs"},
      {ID::kUsbDevice, "usbDevices", ext::APIPermissionInfo::kFlagNone, &MakeUSB},
      {ID::kActiveTab, "internalFixture", ext::APIPermissionInfo::kFlagInternal},
  };
  ext::PermissionsInfo::GetInstance()->RegisterPermissions(descriptors, {});
}
std::unique_ptr<ext::PermissionSet> Set(std::vector<std::string> names = {},
    std::vector<std::string> hosts = {}, std::vector<std::string> scripts = {}) {
  ext::APIPermissionSet apis;
  for (const auto& name : names) {
    auto split = name.find('|');
    auto* info = ext::PermissionsInfo::GetInstance()->GetByName(name.substr(0, split));
    Require(info, "fixture descriptor missing");
    auto permission = info->CreateAPIPermission();
    if (split != std::string::npos) {
      auto value = base::JSONReader::Read(name.substr(split + 1), base::JSON_PARSE_RFC);
      Require(value && permission->FromValue(&*value, nullptr, nullptr), "invalid fixture permission value");
    }
    apis.insert(std::move(permission));
  }
  auto patterns = [](const std::vector<std::string>& values) {
    ext::URLPatternSet result;
    for (const auto& value : values) { URLPattern p(URLPattern::SCHEME_ALL);
      Require(p.Parse(value) == URLPattern::ParseResult::kSuccess, "bad fixture origin"); result.AddPattern(p); }
    return result;
  };
  return std::make_unique<ext::PermissionSet>(std::move(apis), ext::ManifestPermissionSet(),
      patterns(hosts), patterns(scripts));
}
void Input(PenPermissionsFunction* fn, const std::string& json) {
  auto value = base::JSONReader::Read(json, base::JSON_PARSE_RFC);
  Require(value && value->is_list(), "fixture input is not a list");
  fn->arguments = std::move(*value).TakeList();
}
void Expect(const ExtensionFunction& fn, std::optional<bool> value, const char* error = "") {
  Require(fn.replies == 1 && fn.response.value == value, "incorrect actual handler reply");
  Require(fn.response.error.find(error) != std::string::npos, "incorrect actual handler error");
}
ACTUAL_INSTALL_PERMISSIONS
int main(int argc, char** argv) {
  base::AtExitManager at_exit;
  base::CommandLine::Init(argc, argv);
  Require(argc == 2, "one case required");
  RegisterPermissionDescriptors();
  if(std::string(argv[1])=="install-permissions") {
    auto required=Set({"storage"},{"https://explicit.test/*"},{"https://scripts.test/*"});
    const auto shown=DescribePermissions(*required);
    Require(shown.api_permissions==std::vector<std::string>({"storage"}),"required API permission omitted");
    Require(shown.host_permissions.size()==2,"content-script permission omitted");
    Require(std::ranges::find(shown.host_permissions,"https://explicit.test/*")!=shown.host_permissions.end(),"explicit host omitted");
    Require(std::ranges::find(shown.host_permissions,"https://scripts.test/*")!=shown.host_permissions.end(),"scriptable host omitted");
    return 0;
  }
  boundary::queue = base::MakeRefCounted<boundary::Queue>();
  base::SingleThreadTaskRunner::CurrentDefaultHandle default_runner(boundary::queue);
  content::BrowserContext context;
  ext::Extension extension, replacement;
  ext::ExtensionRegistry::Get(&context)->enabled = &extension;
  extension.optional = Set({"storage", "tabs", "usbDevices|[{\"vendorId\":7,\"productId\":8}]"},
                           {"https://allowed.test/*", "file:///*"});
  extension.required = Set({}, {"https://required.test/*"});
  extension.data.withheld = Set({}, {"https://required.test/*"});
  auto fn = base::MakeRefCounted<PenPermissionsFunction>();
  fn->context = &context; fn->caller = &extension;
  std::string mode = argv[1];
  Input(fn.get(), "[{\"permissions\":[\"storage\"]}]");
  bool host_stage = mode.starts_with("between-") || mode.starts_with("after-runtime-") || mode == "withheld";
  bool warning = mode.starts_with("prompt-") || host_stage || mode == "warning-no-ui" || mode == "usb-valid";
  if (host_stage) Input(fn.get(), "[{\"permissions\":[\"storage\"],\"origins\":[\"https://required.test/*\"]}]");
  else if (warning) Input(fn.get(), "[{\"permissions\":[\"tabs\"]}]");
  auto& approval = boundary::approval;
  auto& prompts = boundary::prompts;
  boundary::expected_context = &context;
  if (mode != "warning-no-ui") {
    auto prompt = std::make_shared<PromptConfig>();
    prompt->callback = base::BindRepeating([](content::BrowserContext* c,
        pen::PenExtensionPermissionPrompt value, base::OnceCallback<void(bool)> done) {
      Require(c == boundary::expected_context && !value.warnings.empty(), "incorrect actual prompt contents");
      ++boundary::prompts; boundary::approval = std::move(done);
    });
    if (warning) ui_data[&context].prompt = std::move(prompt);
  }
  content::RenderFrameHost frame;
  if (mode == "prompt-navigation" || mode == "prompt-document-destroy" || mode == "between-navigation") {
    fn->frame = &frame; fn->worker = false;
  }
  if (mode == "no-gesture") fn->gesture = false;
  if (mode == "malformed") Input(fn.get(), "[{\"permissions\":[42]}]");
  if (mode == "unknown") Input(fn.get(), "[{\"permissions\":[\"unknownFixture\"]}]");
  if (mode == "internal") Input(fn.get(), "[{\"permissions\":[\"internalFixture\"]}]");
  if (mode == "non-usb-value") Input(fn.get(), "[{\"permissions\":[\"storage|{}\"]}]");
  if (mode == "usb-wrong-value") Input(fn.get(), R"([{"permissions":["usbDevices|[{\"vendorId\":7}]"]}])");
  if (mode == "usb-outside") Input(fn.get(), R"([{"permissions":["usbDevices|[{\"vendorId\":7,\"productId\":9}]"]}])");
  if (mode == "usb-valid") Input(fn.get(), R"([{"permissions":["usbDevices|[{\"vendorId\":7,\"productId\":8}]"]}])");
  if (mode == "between-approved") {
    Input(fn.get(), "[{\"permissions\":[\"storage\",\"tabs\"],\"origins\":[\"https://required.test/*\"]}]");
    extension.data.active = Set({"tabs"});
  }
  if (mode == "file-denied") Input(fn.get(), "[{\"origins\":[\"file:///*\"]}]");
  if (mode == "unlisted-host") Input(fn.get(), "[{\"origins\":[\"https://outside.test/*\"]}]");
  if (mode == "policy-denied") ext::ExtensionsBrowserClient::Get()->policy.allowed = false;
  if (mode == "already-active") extension.data.active = Set({"storage"});
  if (mode == "updater-noop") boundary::apply_updates = false;
  if (mode == "warningless-policy-recheck") boundary::warning_hook = base::BindOnce([] {
    ext::ExtensionsBrowserClient::Get()->policy.allowed = false;
  });
  if (mode == "warningless-approved-recheck") {
    Input(fn.get(), "[{\"permissions\":[\"storage\"],\"origins\":[\"https://required.test/*\"]}]");
    extension.data.active = Set({}, {"https://required.test/*"});
    boundary::warning_hook = base::BindOnce([](ext::Extension* changed) {
      changed->data.active = Set();
    }, base::Unretained(&extension));
  }
  fn->Start();
  boundary::queue->Drain();
  if (mode == "no-gesture") { Expect(*fn, std::nullopt, "user gesture"); Require(!boundary::optional_grants, "gesture bypass"); }
  else if (mode == "malformed") Expect(*fn, std::nullopt, "Invalid API arguments");
  else if (mode == "unknown" || mode == "internal") Expect(*fn, std::nullopt, "Unrecognized permission");
  else if (mode == "non-usb-value") Expect(*fn, std::nullopt, "Only usbDevices");
  else if (mode == "usb-wrong-value") Expect(*fn, std::nullopt, "Invalid permission arguments");
  else if (mode == "usb-outside" || mode == "file-denied" || mode == "unlisted-host")
    Expect(*fn, std::nullopt, "Only manifest permissions");
  else if (mode == "policy-denied" || mode == "warningless-policy-recheck") Expect(*fn, std::nullopt, "blocked by policy");
  else if (mode == "warningless-approved-recheck") Expect(*fn, std::nullopt, "request confirmation again");
  else if (mode == "updater-noop") Expect(*fn, std::nullopt, "did not become active");
  else if (mode == "warning-no-ui") Expect(*fn, std::nullopt, "No native permission confirmation");
  else if (warning) {
    Require(prompts == 1 && !fn->did_respond() && !boundary::optional_grants, "warning bypassed UI");
    if (mode == "prompt-owner-replaced") ui_data[&context].prompt = std::make_shared<PromptConfig>();
    if (mode == "prompt-owner-destroyed") ui_data.erase(&context);
    if (mode == "prompt-scope-changed") extension.optional = Set();
    if (mode == "prompt-policy-changed") ext::ExtensionsBrowserClient::Get()->policy.allowed = false;
    if (mode == "prompt-navigation" || mode == "prompt-document-destroy") *frame.live = false;
    if (mode == "prompt-context-shutdown") fn->FireShutdown();
    if (mode == "prompt-unload") ext::ExtensionRegistry::Get(&context)->Unload(&context);
    if (mode == "prompt-reload") ext::ExtensionRegistry::Get(&context)->enabled = &replacement;
    std::move(approval).Run(mode != "prompt-deny");
    if (host_stage) {
      boundary::queue->Step();  // Actual OnConfirmed: first updater has completed, next callback waits.
      Require(boundary::optional_grants == 1 && boundary::runtime_grants == 0, "missing staged updater boundary");
      if (mode == "between-policy") ext::ExtensionsBrowserClient::Get()->policy.allowed = false;
      if (mode == "between-scope") extension.required = Set();
      if (mode == "between-navigation") *frame.live = false;
      if (mode == "between-owner") ui_data.erase(&context);
      if (mode == "between-approved") {
        // tabs was active before approval and was NOT in the approved delta.
        // Revocation must not silently enlarge the grant at the next stage.
        extension.data.active = Set();
      }
      if (mode.starts_with("after-runtime-")) {
        boundary::queue->Step();  // Actual GrantWithheld: runtime updater completed, final reply waits.
        Require(boundary::runtime_grants == 1, "runtime updater boundary was not reached");
        if (mode == "after-runtime-policy") ext::ExtensionsBrowserClient::Get()->policy.allowed = false;
      }
    }
    boundary::queue->Drain();
    if (mode == "prompt-deny" || mode == "prompt-owner-replaced" || mode == "prompt-owner-destroyed") Expect(*fn, false);
    else if (mode == "prompt-scope-changed") Expect(*fn, std::nullopt, "Only manifest permissions");
    else if (mode == "prompt-policy-changed" || mode == "between-policy" || mode == "after-runtime-policy")
      Expect(*fn, std::nullopt, "blocked by policy");
    else if (mode == "between-scope") Expect(*fn, std::nullopt, "Only manifest permissions");
    else if (mode == "between-owner") Expect(*fn, std::nullopt, "owner changed");
    else if (mode == "between-approved") Expect(*fn, std::nullopt, "changed during request");
    else if (mode == "prompt-navigation" || mode == "prompt-document-destroy" || mode == "between-navigation" || mode == "prompt-reload")
      Expect(*fn, std::nullopt, "cancelled");
    else if (mode == "prompt-context-shutdown") Expect(*fn, std::nullopt, "shut down");
    else if (mode == "prompt-unload") Expect(*fn, std::nullopt, "unloaded");
    else Expect(*fn, true);
    if (fn->response.value != true && !host_stage) Require(!boundary::optional_grants && !boundary::runtime_grants, "stale prompt granted permission");
    if (mode.starts_with("between-")) Require(!boundary::runtime_grants, "cancelled request granted withheld host");
    if (mode == "usb-valid") {
      Require(boundary::last_optional && boundary::last_optional->apis().Contains(extension.optional->apis()) == false,
              "USB grant unexpectedly included all optional APIs");
      auto exact = Set({"usbDevices|[{\"vendorId\":7,\"productId\":8}]"});
      Require(boundary::last_optional && *boundary::last_optional == *exact,
              "actual USB value changed during updater forwarding");
    }
  } else {
    Expect(*fn, true);
    Require(prompts == 0, "warningless request needed UI");
    if (mode == "already-active") Require(!boundary::optional_grants && !boundary::warning_queries, "already-active grant mutated state");
    else {
      Require(boundary::optional_grants == 1 && boundary::runtime_grants == 0, "warningless request skipped updater");
      Require(extension.data.active->HasAPIPermission(ext::mojom::APIPermissionID::kStorage), "storage not active");
      Require(boundary::warning_queries == 1, "production warning query skipped");
      Require(ext::ExtensionsBrowserClient::Get()->policy.checks >= 3, "per-stage policy rechecks skipped");
    }
  }
  if (fn->response.value != true && boundary::optional_grants == 0)
    Require(extension.data.active->IsEmpty(), "failure changed permission value");
  Require(ext::ExtensionRegistry::Get(&context)->observers.empty(), "observer leaked after reply");
  fn.reset(); ui_data.clear(); ext::ExtensionRegistry::registries.clear();
  boundary::queue->Drain();
  std::cout << mode << ": extracted production handler passed\n";
  return 0;
}
'''


class ExtensionPermissionGrantTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = SOURCE.read_text()
        provider = (CHROMIUM / 'chrome/common/extensions/permissions/chrome_permission_message_provider.cc').read_text()
        methods = '\n'.join(extract_method(provider, signature) for signature in (
            'PermissionMessages ChromePermissionMessageProvider::GetPermissionMessages(',
            'PermissionIDSet ChromePermissionMessageProvider::GetAllPermissionIDs(',
            'void ChromePermissionMessageProvider::AddAPIPermissions(',
            'void ChromePermissionMessageProvider::AddManifestPermissions(',
            'void ChromePermissionMessageProvider::AddHostPermissions(',
            'PermissionMessages ChromePermissionMessageProvider::GetPermissionMessagesHelper('))
        methods = methods.replace('ChromePermissionMessageProvider::', 'PermissionMessageProvider::')
        usb = (CHROMIUM / 'extensions/common/permissions/usb_device_permission.cc').read_text()
        usb_method = extract_method(usb, 'bool UsbDevicePermission::FromValue(').replace(
            'UsbDevicePermission::', 'USBValuePermission::').replace(
            'UsbDevicePermission>', 'USBValuePermission>')
        parsed = extract_method(source, 'struct ParsedPermissions {') + ';\n'
        bodies = parsed + '\n'.join(extract_method(source, signature) for signature in (
            'permissions_api::Permissions PackPermissions(', 'bool ParsePermissions(', 'bool ContainsPermissions('))
        classes = extract_method(source, 'class PenFunction :') + ';\n' + extract_method(
            source, 'class PenPermissionsFunction final') + ';'
        unit = HARNESS.replace('ACTUAL_PACK_PARSE_CONTAINS', bodies).replace('ACTUAL_FUNCTION_CLASSES', classes)
        unit = unit.replace('ACTUAL_PROVIDER_METHODS', methods).replace('ACTUAL_USB_FROM_VALUE', usb_method)
        system = (ROOT / 'chromium/embedder/pen_extensions_system.cc').read_text()
        unit = unit.replace('ACTUAL_INSTALL_PERMISSIONS', extract_method(system,
            'pen::extensions::Permissions DescribePermissions(const ext::PermissionSet&'))
        cls.scratch = tempfile.TemporaryDirectory(prefix='pen-extension-permission-grant-')
        cls.addClassCleanup(cls.scratch.cleanup)
        scratch = Path(cls.scratch.name)
        cpp = scratch / 'permission.cc'
        cpp.write_text(unit)
        cls.binary = scratch / 'permission'
        compiler = CHROMIUM / 'third_party/llvm-build/Release+Asserts/bin/clang++'
        if not (HOST / 'obj/base/libbase.a').is_file():
            raise RuntimeError('Prepared host Base archive missing; no engine build is started')
        values = flags(HOST / 'obj/base/base.ninja')
        arguments = [arg for key in ('defines', 'include_dirs', 'cflags', 'cflags_cc', 'module_deps')
                     for arg in shlex.split(values.get(key, '')) if not arg.startswith('-fcrash-diagnostics-dir=')]
        arguments += ['-I' + str(ROOT / 'chromium/embedder'), '-I' + str(OUTPUT / 'gen'), '-fcrash-diagnostics-dir=' + str(scratch),
                      '-fmodule-name=' + values['cc_module_name'] + '_Private',
                      '-Wno-global-constructors', '-Wno-exit-time-destructors',
                      '-Wno-sign-conversion', '-Wno-shorten-64-to-32']
        sources = [cpp] + [CHROMIUM / path for path in (
            'extensions/common/url_pattern.cc', 'extensions/common/url_pattern_set.cc',
            'extensions/common/error_utils.cc', 'extensions/common/permissions/api_permission.cc',
            'extensions/common/permissions/api_permission_set.cc',
            'extensions/common/permissions/permissions_info.cc',
            'extensions/common/permissions/permission_set.cc',
            'extensions/common/permissions/manifest_permission.cc',
            'extensions/common/permissions/permission_message.cc',
            'extensions/common/permissions/usb_device_permission_data.cc',
            'chrome/common/extensions/permissions/chrome_permission_message_rules.cc',
            'tools/json_schema_compiler/util.cc',
            'net/base/url_util.cc',
            'net/base/registry_controlled_domains/registry_controlled_domain.cc',
            'net/base/lookup_string_in_fixed_set.cc',
        )] + [OUTPUT / 'gen/chrome/common/extensions/api/permissions.cc']
        objects = []
        for index, source in enumerate(sources):
            obj = scratch / f'{index}.o'
            subprocess.run([str(compiler), *arguments, '-c', str(source), '-o', str(obj)],
                           cwd=OUTPUT, check=True, timeout=90)
            objects.append(str(obj))
        archives = []
        for path in sorted(p for suffix in ('*.a', '*.rlib') for p in HOST.rglob(suffix)):
            with path.open('rb') as stream:
                thin = stream.read(8) == b'!<thin>\n'
            if thin:
                members = subprocess.check_output([str(compiler.parent / 'llvm-ar'), 't', str(path)], text=True).splitlines()
                if any(not (path.parent / member).is_file() for member in members):
                    continue
            archives.append(str(path))
        directories = [HOST / 'obj/third_party' / name for name in ('boringssl/boringssl_asm', 'perfetto', 'abseil-cpp')]
        directories += [HOST / 'obj/third_party/zlib' / name for name in (
            'zlib_adler32_simd', 'zlib_crc32_simd', 'zlib_slide_hash_simd', 'zlib_data_chunk_simd')]
        members = sorted(str(path) for directory in directories for path in directory.rglob('*.o'))
        dependencies = scratch / 'source_sets.a'
        subprocess.run([str(compiler.parent / 'llvm-ar'), 'qcs', str(dependencies), *members], check=True, timeout=90)
        archives.append(str(dependencies))
        subprocess.run([str(compiler), '-fuse-ld=lld', '-nostdlib++', '-pthread',
                        '-Wl,--gc-sections,--error-limit=12', *objects, '-Wl,--start-group', *archives,
                        '-Wl,--end-group', '-ldl', '-lrt', '-lm', '-latomic', '-o', str(cls.binary)],
                       cwd=OUTPUT, check=True, timeout=90)
        print('Actual production permission handlers SHA256:', hashlib.sha256((bodies + classes).encode()).hexdigest())

    def run_cases(self, modes):
        for mode in modes:
            with self.subTest(mode=mode):
                result = subprocess.run([str(self.binary), mode], capture_output=True, text=True, timeout=10)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_warningless_uses_updater_without_ui(self):
        self.run_cases(('warningless', 'already-active', 'warningless-policy-recheck',
                        'warningless-approved-recheck', 'updater-noop'))

    def test_local_install_discloses_explicit_and_scriptable_hosts(self):
        self.run_cases(('install-permissions',))

    def test_warning_needs_ui_and_explicit_acceptance(self):
        self.run_cases(('warning-no-ui', 'prompt-deny', 'prompt-accept', 'withheld'))

    def test_user_gesture_and_actual_generated_value_validation(self):
        self.run_cases(('no-gesture', 'malformed', 'unknown', 'internal', 'non-usb-value',
                        'usb-wrong-value', 'usb-outside', 'usb-valid', 'file-denied', 'unlisted-host', 'policy-denied'))

    def test_stale_prompt_scope_policy_owner_and_caller(self):
        self.run_cases(('prompt-scope-changed', 'prompt-policy-changed', 'prompt-owner-replaced',
                        'prompt-owner-destroyed', 'prompt-navigation', 'prompt-document-destroy',
                        'prompt-context-shutdown', 'prompt-unload', 'prompt-reload'))

    def test_between_updaters_rechecks_before_withheld_grant(self):
        self.run_cases(('between-policy', 'between-scope', 'between-owner', 'between-navigation', 'between-approved'))

    def test_policy_change_during_runtime_update_rejects_final_reply(self):
        self.run_cases(('after-runtime-policy',))


if __name__ == '__main__':
    unittest.main()
