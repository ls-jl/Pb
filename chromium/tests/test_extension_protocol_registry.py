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
"""Execute extracted protocol ownership helpers against explicit boundaries.

Actual native context/delegate/helpers/System Shutdown and upstream registry
Create/Disable/Shutdown/sanity-check bodies are compiled. PrefService, registry
parsing/storage/notifications, UI checks, keyed services and weak callbacks are
modeled boundaries, not an engine scheduler or live protocol-navigation test.
No production edits, GN/Ninja, OS protocol registration, or device use.
"""

import hashlib
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_guest_extension_retirement import extract_method

ROOT = Path(__file__).resolve().parents[2]
CLIENT = ROOT / 'chromium/embedder/pen_extensions_browser_client.cc'
SYSTEM = ROOT / 'chromium/embedder/pen_extensions_system.cc'
CHROMIUM = Path(os.environ.get('CHROMIUM_SOURCE',
    '/srv/Pb-build/research/chromium/chromium-150'))

HARNESS = r'''
#include <algorithm>
#include <cstdlib>
#include <functional>
#include <iostream>
#include <map>
#include <memory>
#include <optional>
#include <set>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>
#define CHECK(value) Require(bool(value), #value)
#define DCHECK(value) CHECK(value)
#define DCHECK_CURRENTLY_ON(value) ((void)0)
#define CHECK_IS_TEST() Require(false, "CHECK_IS_TEST: missing production registry")
void Require(bool value, const char* message) {
  if (!value) {
    std::cerr << message << '\n';
    // Like a fatal CHECK, negative setup must not unwind half-built services.
    std::_Exit(29);
  }
}
namespace boundary {
std::vector<std::string> events;
int violations = 0;
struct Lifetime { bool alive = true; };
struct WeakCallbacks {
  bool invalidated = false;
  void InvalidateWeakPtrs() { invalidated = true; }
};
}
class PrefService {
 public:
  explicit PrefService(std::string name) : name(std::move(name)) {}
  ~PrefService() { lifetime->alive = false; boundary::events.push_back(name + ":prefs_destroy"); }
  void CommitPendingWrite() { boundary::events.push_back(name + ":commit"); }
  std::string name;
  bool loaded = true, enabled = true;
  int writes = 0;
  std::shared_ptr<boundary::Lifetime> lifetime = std::make_shared<boundary::Lifetime>();
};
namespace content {
class BrowserContext {
 public:
  explicit BrowserContext(bool guest) : guest(guest) {}
  bool IsOffTheRecord() const { return guest; }
  bool guest, keyed_services = false;
};
class WebContents {
 public:
  explicit WebContents(BrowserContext* context) : context(context) {}
  BrowserContext* GetBrowserContext() const { return context; }
  BrowserContext* context;
};
}
struct DefaultClientCallback {
  std::function<void(bool)> callback;
  void Run(bool accepted) { callback(accepted); }
};
namespace custom_handlers {
struct Handler {
  std::optional<std::string> id;
  const std::optional<std::string>& extension_id() const { return id; }
};
class ProtocolHandlerRegistry {
 public:
  class Delegate {
   public:
    virtual ~Delegate() = default;
    virtual void RegisterExternalHandler(const std::string&) = 0;
    virtual bool IsExternalHandlerRegistered(const std::string&) = 0;
    virtual void RegisterWithOSAsDefaultClient(const std::string&, DefaultClientCallback) = 0;
    virtual void CheckDefaultClientWithOS(const std::string&, DefaultClientCallback) = 0;
    virtual bool ShouldRemoveHandlersNotInOS() = 0;
    virtual void DeregisterExternalHandler(const std::string&) {}
  };
  ProtocolHandlerRegistry(PrefService*, std::unique_ptr<Delegate>);
  static std::unique_ptr<ProtocolHandlerRegistry> Create(PrefService*, std::unique_ptr<Delegate>);
  void Disable();
  void Shutdown();
  ~ProtocolHandlerRegistry() {
    if (delegate_ || !weak_ptr_factory_.invalidated || !lifetime->alive) ++boundary::violations;
    boundary::events.push_back(name + ":registry_destroy");
  }
  // Explicit storage/parsing boundary, not the real registry implementation.
  void InstallPredefinedHandlers() {
    CHECK(prefs_ && prefs_->loaded && prefs_->lifetime->alive);
    name = prefs_->name;
    lifetime = prefs_->lifetime;
    boundary::events.push_back(name + ":install_defaults");
  }
  void InitProtocolSettings() {
    CHECK(prefs_->loaded);
    enabled_ = prefs_->enabled;
    is_loaded_ = true;
    boundary::events.push_back(name + ":load_prefs");
  }
  void Save() {
    CHECK(is_loaded_ && lifetime->alive);
    prefs_->enabled = enabled_;
    ++prefs_->writes;
    boundary::events.push_back(name + ":save");
  }
  void NotifyChanged() { boundary::events.push_back(name + ":notify"); }
  const std::vector<Handler>& GetExtensionProtocolHandlers() const { return handlers; }
  void RemoveHandler(const Handler& handler) {
    removed.push_back(*handler.id);
    // Sanity-check iterates a stable boundary snapshot, so don't erase it here.
  }
  bool enabled() const { return enabled_; }
  PrefService* prefs_;
  std::unique_ptr<Delegate> delegate_;
  bool enabled_, is_loading_, is_loaded_;
  boundary::WeakCallbacks weak_ptr_factory_;
  std::map<std::string, int> default_handlers_;
  std::vector<Handler> handlers;
  std::vector<std::string> removed;
  std::shared_ptr<boundary::Lifetime> lifetime;
  std::string name;
};
UPSTREAM_REGISTRY_METHODS
}

namespace pen {
NATIVE_DELEGATE;
class PenExtensionManagementClient {
 public:
  explicit PenExtensionManagementClient(content::BrowserContext*) {}
};
class ProtocolGetterBoundary {
 public:
  virtual ~ProtocolGetterBoundary() = default;
  virtual custom_handlers::ProtocolHandlerRegistry* GetProtocolHandlerRegistry(content::BrowserContext*) = 0;
};
class PenExtensionsBrowserClient : public ProtocolGetterBoundary {
 public:
  NATIVE_CONTEXT;
  NATIVE_CLIENT_METHODS
  struct Tab { content::WebContents* contents; };
  std::map<content::BrowserContext*, Context> contexts_;
  std::map<int, Tab> tabs_;
  bool shutting_down_ = false;
};
std::unique_ptr<PenExtensionsBrowserClient>& ClientOwner() {
  static std::unique_ptr<PenExtensionsBrowserClient> owner;
  return owner;
}
NATIVE_PUBLIC_HELPERS
}

namespace extensions {
using ExtensionIdSet = std::set<std::string>;
class ExtensionRegistry {
 public:
  static ExtensionRegistry* Get(content::BrowserContext* context) { return &registries[context]; }
  const ExtensionRegistry& enabled_extensions() const { return *this; }
  ExtensionIdSet GetIDs() const { return ids; }
  ExtensionIdSet ids;
  static inline std::map<content::BrowserContext*, ExtensionRegistry> registries;
};
class ExtensionsBrowserClient {
 public:
  static pen::PenExtensionsBrowserClient* Get() { return pen::ClientOwner().get(); }
};
class ProtocolHandlersManager {
 public:
  explicit ProtocolHandlersManager(content::BrowserContext* context) : browser_context_(context) {}
  void ProtocolHandlersSanityCheck();
  content::BrowserContext* browser_context_;
};
UPSTREAM_SANITY_CHECK
}

class BrowserContextDependencyManager {
 public:
  static BrowserContextDependencyManager* GetInstance() {
    static BrowserContextDependencyManager manager;
    return &manager;
  }
  void DestroyBrowserContextServices(content::BrowserContext* context) {
    // Observers still need the registry during real keyed-service shutdown.
    auto* registry = pen::ClientOwner()->GetProtocolHandlerRegistry(context);
    CHECK(context->keyed_services && registry && registry->delegate_ && registry->lifetime->alive);
    boundary::events.push_back(registry->name + ":keyed_destroy");
    context->keyed_services = false;
  }
};
namespace pen {
class Impl {
 public:
  explicit Impl(content::BrowserContext* context) : context_(context) {}
  NATIVE_SYSTEM_DESTRUCTOR
  NATIVE_SYSTEM_SHUTDOWN
  content::BrowserContext* context_;
  std::unique_ptr<PrefService> prefs_;
  bool registered_ = true, created_ = true, stopped_ = false;
  boundary::WeakCallbacks weak_factory_;
};
}

void CheckOrder(const std::string& name) {
  auto position = [&](const std::string& event) {
    auto found = std::find(boundary::events.begin(), boundary::events.end(), name + ":" + event);
    CHECK(found != boundary::events.end());
    return found - boundary::events.begin();
  };
  CHECK(position("install_defaults") < position("load_prefs"));
  CHECK(position("load_prefs") < position("save"));
  CHECK(position("keyed_destroy") < position("registry_destroy"));
  CHECK(position("registry_destroy") < position("prefs_destroy"));
}
int main(int argc, char** argv) {
  try {
    CHECK(argc == 2);
    std::string mode = argv[1];
    pen::ClientOwner() = std::make_unique<pen::PenExtensionsBrowserClient>();
    content::BrowserContext persistent(false), guest(true), unknown(false);
    auto* client = pen::ClientOwner().get();
    CHECK(!client->GetProtocolHandlerRegistry(&unknown));
    if (mode == "os-delegate") {
      pen::PenProtocolHandlerDelegate delegate;
      int callbacks = 0;
      delegate.RegisterExternalHandler("web+fixture");
      CHECK(!delegate.IsExternalHandlerRegistered("web+fixture"));
      delegate.RegisterWithOSAsDefaultClient("web+fixture", {[&](bool result) { CHECK(!result); ++callbacks; }});
      delegate.CheckDefaultClientWithOS("web+fixture", {[&](bool result) { CHECK(!result); ++callbacks; }});
      CHECK(callbacks == 2 && !delegate.ShouldRemoveHandlersNotInOS());
      return 0;
    }
    {
      pen::Impl first(&persistent), second(&guest);
      first.prefs_ = std::make_unique<PrefService>("persistent");
      second.prefs_ = std::make_unique<PrefService>("guest");
      pen::RegisterExtensionBrowserContext(&persistent);
      pen::RegisterExtensionBrowserContext(&guest);
      if (mode == "unloaded-prefs") first.prefs_->loaded = false;
      if (mode != "missing-init")
        pen::InitializeExtensionProtocolRegistry(&persistent, first.prefs_.get());
      pen::InitializeExtensionProtocolRegistry(&guest, second.prefs_.get());
      if (mode == "double-init") pen::InitializeExtensionProtocolRegistry(&persistent, first.prefs_.get());
      if (mode == "unknown-init") pen::InitializeExtensionProtocolRegistry(&unknown, first.prefs_.get());
      if (mode == "null-prefs") {
        pen::RegisterExtensionBrowserContext(&unknown);
        pen::InitializeExtensionProtocolRegistry(&unknown, nullptr);
      }
      extensions::ProtocolHandlersManager(&persistent).ProtocolHandlersSanityCheck();
      auto* a = client->GetProtocolHandlerRegistry(&persistent);
      auto* b = client->GetProtocolHandlerRegistry(&guest);
      CHECK(a && b && a != b && a->prefs_ == first.prefs_.get() && b->prefs_ == second.prefs_.get());
      CHECK(!a->enabled() && !b->enabled() && !first.prefs_->enabled && !second.prefs_->enabled);
      CHECK(client->contexts_.at(&guest).guest && !client->contexts_.at(&persistent).guest);
      persistent.keyed_services = guest.keyed_services = true;
      a->handlers = {{{"enabled"}}, {{"stale"}}};
      extensions::ExtensionRegistry::Get(&persistent)->ids.insert("enabled");
      extensions::ProtocolHandlersManager(&persistent).ProtocolHandlersSanityCheck();
      CHECK(a->removed == std::vector<std::string>{"stale"} && b->removed.empty());
      content::WebContents ptab(&persistent), gtab(&guest);
      client->tabs_.emplace(1, pen::PenExtensionsBrowserClient::Tab{&ptab});
      client->tabs_.emplace(2, pen::PenExtensionsBrowserClient::Tab{&gtab});
      first.Shutdown();
      first.Shutdown();
      CHECK(!client->GetProtocolHandlerRegistry(&persistent));
      CHECK(client->GetProtocolHandlerRegistry(&guest) == b && guest.keyed_services);
      CHECK(client->tabs_.size() == 1 && client->tabs_.contains(2));
      second.Shutdown();
      CHECK(client->contexts_.empty() && client->tabs_.empty());
    }
    CheckOrder("persistent");
    CheckOrder("guest");
    CHECK(boundary::violations == 0);
    pen::ClientOwner().reset();
    std::cout << "extracted protocol lifecycle/isolation passed (explicit service/storage boundaries)\n";
    return 0;
  } catch (const std::exception& error) {
    // Avoid running context teardown on incomplete negative-fixture setup.
    std::cerr << error.what() << '\n';
    return 29;
  }
}
'''


class ExtensionProtocolRegistryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = CLIENT.read_text()
        cls.system = SYSTEM.read_text()
        upstream = (CHROMIUM / 'components/custom_handlers/protocol_handler_registry.cc').read_text()
        manager = (CHROMIUM / 'extensions/browser/api/protocol_handlers/protocol_handlers_manager.cc').read_text()
        registry_methods = '\n'.join(extract_method(upstream, signature) for signature in (
            'std::unique_ptr<ProtocolHandlerRegistry> ProtocolHandlerRegistry::Create(',
            'ProtocolHandlerRegistry::ProtocolHandlerRegistry(',
            'void ProtocolHandlerRegistry::Disable(', 'void ProtocolHandlerRegistry::Shutdown('))
        native_methods = '\n'.join(extract_method(cls.client, signature) for signature in (
            'custom_handlers::ProtocolHandlerRegistry* GetProtocolHandlerRegistry(',
            'void RegisterContext(', 'void InitializeProtocolRegistry(', 'void UnregisterContext('))
        public_helpers = '\n'.join(extract_method(cls.client, 'void ' + name + '(') for name in (
            'RegisterExtensionBrowserContext', 'InitializeExtensionProtocolRegistry',
            'UnregisterExtensionBrowserContext'))
        cls.shutdown = extract_method(cls.system[cls.system.index('class ExtensionContextServices::Impl'):],
                                      'void Shutdown(')
        blocks = {
            'NATIVE_CONTEXT': extract_method(cls.client, 'struct Context {'),
            'NATIVE_DELEGATE': extract_method(cls.client, 'class PenProtocolHandlerDelegate final'),
            'NATIVE_CLIENT_METHODS': native_methods,
            'NATIVE_PUBLIC_HELPERS': public_helpers,
            'NATIVE_SYSTEM_SHUTDOWN': cls.shutdown,
            'NATIVE_SYSTEM_DESTRUCTOR': extract_method(
                cls.system[cls.system.index('class ExtensionContextServices::Impl'):], '~Impl()'),
            'UPSTREAM_REGISTRY_METHODS': registry_methods,
            'UPSTREAM_SANITY_CHECK': extract_method(manager,
                'void ProtocolHandlersManager::ProtocolHandlersSanityCheck('),
        }
        unit = HARNESS
        for key, value in blocks.items():
            unit = unit.replace(key, value)
        cls.scratch = tempfile.TemporaryDirectory(prefix='pen-extension-protocol-registry-')
        cls.addClassCleanup(cls.scratch.cleanup)
        root = Path(cls.scratch.name)
        source = root / 'protocol.cc'
        source.write_text(unit)
        cls.binary = root / 'protocol'
        compiler = CHROMIUM / 'third_party/llvm-build/Release+Asserts/bin/clang++'
        subprocess.run([str(compiler), '-std=c++20', '-Wall', '-Wextra', '-Werror',
                        '-Wno-unused-private-field', str(source), '-o', str(cls.binary)],
                       check=True, timeout=60)
        omitted_shutdown = 'if (found->second.protocols) found->second.protocols->Shutdown();'
        if unit.count(omitted_shutdown) != 1:
            raise ValueError('Expected one actual native registry Shutdown call')
        source.write_text(unit.replace(omitted_shutdown, ''))
        cls.mutant = root / 'missing-shutdown'
        subprocess.run([str(compiler), '-std=c++20', '-Wall', '-Wextra', '-Werror',
                        '-Wno-unused-private-field', str(source), '-o', str(cls.mutant)],
                       check=True, timeout=60)
        print('Actual protocol lifecycle/upstream bodies SHA256:', hashlib.sha256(
            '\n'.join(blocks.values()).encode()).hexdigest())

    def invoke(self, mode):
        return subprocess.run([str(self.binary), mode], capture_output=True, text=True, timeout=10)

    def test_real_helpers_keep_contexts_separate_and_destroy_before_prefs(self):
        result = self.invoke('valid')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_os_delegate_never_claims_registration_or_default(self):
        result = self.invoke('os-delegate')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_missing_initialization_hits_actual_upstream_sanity_check(self):
        result = self.invoke('missing-init')
        self.assertEqual(result.returncode, 29, result.stdout + result.stderr)
        self.assertIn('CHECK_IS_TEST: missing production registry', result.stderr)

    def test_invalid_initialization_rejected(self):
        for mode in ('double-init', 'unknown-init', 'null-prefs', 'unloaded-prefs'):
            with self.subTest(mode=mode):
                result = self.invoke(mode)
                self.assertEqual(result.returncode, 29, result.stdout + result.stderr)
                expected = ('prefs_ && prefs_->loaded && prefs_->lifetime->alive'
                            if mode == 'unloaded-prefs' else
                            'found != contexts_.end() && prefs && !found->second.protocols')
                self.assertIn(expected, result.stderr)

    def test_missing_registry_shutdown_mutant_fails_lifetime_contract(self):
        result = subprocess.run([str(self.mutant), 'valid'], capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 29, result.stdout + result.stderr)
        self.assertIn('boundary::violations == 0', result.stderr)

    def test_source_initializes_loaded_prefs_before_eager_services(self):
        ready = extract_method(self.system, 'void PrefsReady(')
        self.assertLess(ready.index('if (!success || stopped_)'),
                        ready.index('InitializeExtensionProtocolRegistry(context_, prefs_.get());'))
        self.assertLess(ready.index('InitializeExtensionProtocolRegistry(context_, prefs_.get());'),
                        ready.index('CreateBrowserContextServices(context_);'))
        self.assertLess(self.shutdown.index('DestroyBrowserContextServices(context_);'),
                        self.shutdown.index('UnregisterExtensionBrowserContext(context_);'))

    def test_loader_rejects_protocol_manifests_before_install_activation(self):
        package = extract_method(self.system, 'LoadedPackage ReadPackage(')
        rejection = ('if (extension->manifest()->value()->contains("protocol_handlers"))\n'
                     '    return {nullptr, "External protocol handlers are not supported"};')
        self.assertIn(rejection, package)
        self.assertLess(package.index(rejection), package.index('IndexAndPersistRulesOnInstall('))


if __name__ == '__main__':
    unittest.main()
