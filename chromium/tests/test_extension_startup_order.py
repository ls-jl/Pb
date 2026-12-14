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
"""Execute the production System constructor/Init with explicit eager consumers.

Uses pinned Chromium MakeRefCounted, scoped_refptr, FilePath, CommandLine and
CHECK. Value stores, StateStores, managers, registrar and BrowserContext are
test boundaries: no whole-engine startup, actual storage backend, or hardware
acceptance is claimed. Uses existing host archives; never starts GN/Ninja.
"""

import hashlib
import os
from pathlib import Path
import resource
import shlex
import signal
import subprocess
import tempfile
import unittest

from check_application_chromium_syntax import flags
from test_guest_extension_retirement import extract_method

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'chromium/embedder/pen_extensions_system.cc'
CHROMIUM = Path(os.environ.get('CHROMIUM_SOURCE',
    '/srv/Pb-build/research/chromium/chromium-150'))
OUTPUT = CHROMIUM / 'out/dictpen-arm64'
HOST = OUTPUT / 'clang_x64'

HARNESS = r'''
#include "base/at_exit.h"
#include "base/check.h"
#include "base/command_line.h"
#include "base/files/file_path.h"
#include "base/memory/raw_ptr.h"
#include "base/memory/ref_counted.h"
#include "base/memory/scoped_refptr.h"
#include <cstdio>
#include <cstdlib>
#include <memory>
#include <string>
#include <utility>
#include <vector>

void Require(bool value, const char* message) {
  if (value) return;
  std::fprintf(stderr, "%s\n", message);
  std::exit(21);
}

namespace boundary {
std::vector<std::string> events;
int factories = 0, states = 0, quotas = 0, workers = 0, users = 0, registrars = 0;
bool system_published = false;
void Event(std::string value) { events.push_back(std::move(value)); }
}

// ValueStoreFactory boundary, not a fake Base refcount implementation.
// MakeRefCounted/scoped_refptr and lifetime management are actual Chromium.
namespace value_store {
class ValueStoreFactory : public base::RefCountedThreadSafe<ValueStoreFactory> {
 public:
  ValueStoreFactory(bool memory, base::FilePath root)
      : memory(memory), root(std::move(root)) {
    ++boundary::factories;
    boundary::Event(memory ? "memory_factory" : "disk_factory");
  }
  const bool memory;
  const base::FilePath root;
 protected:
  friend class base::RefCountedThreadSafe<ValueStoreFactory>;
  virtual ~ValueStoreFactory() = default;
};
class ValueStoreFactoryImpl final : public ValueStoreFactory {
 public:
  explicit ValueStoreFactoryImpl(const base::FilePath& root)
      : ValueStoreFactory(false, root) {}
 protected:
  ~ValueStoreFactoryImpl() override = default;
};
}

namespace content {
class BrowserContext {
 public:
  explicit BrowserContext(bool guest) : guest_(guest) {}
  bool IsOffTheRecord() { return guest_; }
  base::FilePath GetPath() const { return base::FilePath("/boundary/context"); }
  bool registry_ready = true, prefs_ready = true;
 private:
  bool guest_;
};
}

namespace extensions {
class StateStore {
 public:
  enum class BackendType { STATE, RULES, SCRIPTS };
  StateStore(content::BrowserContext* context,
             scoped_refptr<value_store::ValueStoreFactory> factory,
             BackendType type, bool deferred)
      : factory(std::move(factory)), type(type), deferred(deferred) {
    Require(context->registry_ready && context->prefs_ready,
            "StateStore ran before explicit registry/prefs dependency boundary");
    Require(this->factory != nullptr, "StateStore received null value-store factory");
    ++boundary::states;
    boundary::Event(type == BackendType::STATE ? "state" :
                    type == BackendType::RULES ? "rules" : "scripts");
  }
  void RegisterKey(const std::string& key) { keys.push_back(key); }
  scoped_refptr<value_store::ValueStoreFactory> factory;
  BackendType type;
  bool deferred;
  std::vector<std::string> keys;
};
class QuotaService {
 public:
  QuotaService() { ++boundary::quotas; boundary::Event("quota"); }
};
class ServiceWorkerManager {
 public:
  explicit ServiceWorkerManager(content::BrowserContext* context) {
    Require(boundary::system_published && context->registry_ready,
            "worker manager constructed before System publication");
    ++boundary::workers;
    boundary::Event("workers");
  }
};
class UserScriptManager;
class ExtensionSystem {
 public:
  virtual ~ExtensionSystem() = default;
  virtual void InitForRegularProfile(bool) = 0;
  virtual UserScriptManager* user_script_manager() = 0;
  virtual ServiceWorkerManager* service_worker_manager() = 0;
  virtual StateStore* state_store() = 0;
  virtual StateStore* rules_store() = 0;
  virtual StateStore* dynamic_user_scripts_store() = 0;
  virtual scoped_refptr<value_store::ValueStoreFactory> store_factory() = 0;
  virtual QuotaService* quota_service() = 0;
};
ExtensionSystem* published_system = nullptr;
class UserScriptManager {
 public:
  explicit UserScriptManager(content::BrowserContext*) {
    // Models the real constructor's ExtensionSystem::Get()->scripts_store()
    // callback: this lookup must happen only after the System is published.
    Require(boundary::system_published && published_system,
            "recursive System lookup from constructor-time UserScriptManager");
    auto* scripts = published_system->dynamic_user_scripts_store();
    Require(scripts != nullptr, "UserScriptManager did not receive scripts store");
    scripts->RegisterKey("registered_scripts");
    ++boundary::users;
    boundary::Event("user_scripts");
  }
};
class ExtensionRegistrar {
 public:
  static ExtensionRegistrar* Get(content::BrowserContext*) {
    static ExtensionRegistrar registrar;
    return &registrar;
  }
  void Init(ExtensionSystem* system, bool enabled, base::CommandLine* command,
            const base::FilePath& extensions, const base::FilePath& unpacked) {
    Require(system->store_factory() != nullptr && system->user_script_manager()
            && system->service_worker_manager() && system->quota_service(),
            "registrar initialized before stores/quota/worker/user-script managers");
    Require(command != nullptr && extensions == base::FilePath("/boundary/context/Extensions")
            && unpacked == base::FilePath("/boundary/context/Unpacked Extensions"),
            "registrar received incorrect production arguments");
    last_enabled = enabled;
    ++boundary::registrars;
    boundary::Event("registrar");
  }
  bool last_enabled = false;
};
}

namespace pen {
namespace ext = ::extensions;
scoped_refptr<value_store::ValueStoreFactory> CreateEphemeralExtensionStoreFactory() {
  return base::MakeRefCounted<value_store::ValueStoreFactory>(true, base::FilePath());
}
class PenExtensionSystem final : public ext::ExtensionSystem {
 public:
PRODUCTION_CONSTRUCTOR
PRODUCTION_INIT
PRODUCTION_GETTERS
  bool initialized() const { return initialized_; }
  bool enabled() const { return enabled_; }
 private:
  raw_ptr<content::BrowserContext> context_;
  bool initialized_ = false, enabled_ = false;
  scoped_refptr<value_store::ValueStoreFactory> stores_;
  std::unique_ptr<ext::StateStore> state_, rules_, scripts_;
  std::unique_ptr<ext::QuotaService> quota_;
  std::unique_ptr<ext::ServiceWorkerManager> workers_;
  std::unique_ptr<ext::UserScriptManager> user_scripts_;
};
}

void EagerStorageAndStateConsumers(pen::PenExtensionSystem& system, bool guest) {
  auto factory = system.store_factory();
  Require(factory != nullptr, "eager StorageFrontend boundary received null factory before Init");
  Require(factory->memory == guest, "Guest/persistent value-store factory selection incorrect");
  Require(guest ? factory->root.empty() : factory->root == base::FilePath("/boundary/context"),
          "Guest used disk boundary or persistent factory lost context path");
  auto* state = system.state_store();
  auto* rules = system.rules_store();
  auto* scripts = system.dynamic_user_scripts_store();
  Require(state && rules && scripts && system.quota_service(), "eager stores/quota missing");
  Require(state->type == extensions::StateStore::BackendType::STATE && state->deferred &&
          rules->type == extensions::StateStore::BackendType::RULES && !rules->deferred &&
          scripts->type == extensions::StateStore::BackendType::SCRIPTS && !scripts->deferred,
          "production StateStore backend/deferred flags changed");
  Require(state->factory == factory && rules->factory == factory && scripts->factory == factory,
          "StateStores do not share the exact published value-store factory");
  state->RegisterKey("registered_alarms");
  rules->RegisterKey("declarative_rules");
  boundary::Event("eager_consumers");
}

int main(int argc, char** argv) {
  Require(argc == 2, "one test mode required");
  base::AtExitManager at_exit;
  base::CommandLine::Init(argc, argv);
  const std::string mode = argv[1];
  const bool guest = mode == "guest" || mode == "disabled-guest";
  const bool enabled = mode != "disabled" && mode != "disabled-guest";
  content::BrowserContext context(guest);
  pen::PenExtensionSystem system(&context);
  Require(!system.initialized() && !system.user_script_manager() && !system.service_worker_manager(),
          "constructor performed the runtime Init phase");
  extensions::published_system = &system;
  boundary::system_published = true;
  EagerStorageAndStateConsumers(system, guest);
  Require(boundary::factories == 1 && boundary::states == 3 && boundary::quotas == 1,
          "constructor did not publish exactly one factory/three stores/quota");
  auto original_factory = system.store_factory();
  auto* original_state = system.state_store();
  auto* original_rules = system.rules_store();
  auto* original_scripts = system.dynamic_user_scripts_store();
  auto* original_quota = system.quota_service();
  system.InitForRegularProfile(enabled);
  Require(system.initialized() && system.enabled() == enabled,
          "Init phase lost enabled state");
  Require(boundary::factories == 1 && boundary::states == 3 && boundary::quotas == 1 &&
          boundary::workers == 1 && boundary::users == 1 && boundary::registrars == 1,
          "Init reconstructed eager services or failed to initialize managers exactly once");
  Require(system.store_factory() == original_factory && system.state_store() == original_state &&
          system.rules_store() == original_rules && system.dynamic_user_scripts_store() == original_scripts &&
          system.quota_service() == original_quota, "Init invalidated eager consumer pointers");
  Require(original_state->keys == std::vector<std::string>{"registered_alarms"} &&
          original_rules->keys == std::vector<std::string>{"declarative_rules"} &&
          original_scripts->keys == std::vector<std::string>{"registered_scripts"},
          "pre-Init registered keys were lost or user-script constructor did not see scripts store");
  Require(extensions::ExtensionRegistrar::Get(&context)->last_enabled == enabled,
          "registrar did not receive the runtime enabled flag");
  Require(boundary::events == std::vector<std::string>{guest ? "memory_factory" : "disk_factory",
          "state", "rules", "scripts", "quota", "eager_consumers", "workers", "user_scripts", "registrar"},
          "production two-phase initialization order changed");
  if (mode == "double-init") system.InitForRegularProfile(true);
  std::printf("%s: actual constructor/Init with real Base refcounting passed\n", mode.c_str());
  return 0;
}
'''


class ExtensionStartupOrderTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        cls.source = SOURCE.read_text()
        cls.ctor = extract_method(cls.source, 'explicit PenExtensionSystem(')
        cls.init = extract_method(cls.source, 'void InitForRegularProfile(')
        signatures = (
            'ext::ServiceWorkerManager* service_worker_manager(',
            'ext::UserScriptManager* user_script_manager(',
            'ext::StateStore* state_store(', 'ext::StateStore* rules_store(',
            'ext::StateStore* dynamic_user_scripts_store(',
            'scoped_refptr<value_store::ValueStoreFactory> store_factory(',
            'ext::QuotaService* quota_service(',
        )
        cls.getters = '\n'.join(extract_method(cls.source, signature) for signature in signatures)
        cls.scratch = tempfile.TemporaryDirectory(prefix='pen-extension-startup-')
        cls.root = Path(cls.scratch.name)
        cls.compiler = CHROMIUM / 'third_party/llvm-build/Release+Asserts/bin/clang++'
        if not (HOST / 'obj/base/libbase.a').is_file():
            raise RuntimeError('Pinned host Base archive unavailable; no build is started')
        values = flags(HOST / 'obj/base/base.ninja')
        cls.arguments = [arg for key in ('defines', 'include_dirs', 'cflags', 'cflags_cc', 'module_deps')
                         for arg in shlex.split(values.get(key, ''))
                         if not arg.startswith('-fcrash-diagnostics-dir=')]
        cls.arguments += ['-fcrash-diagnostics-dir=' + cls.scratch.name,
                          '-fmodule-name=' + values['cc_module_name'] + '_Private',
                          '-Wno-global-constructors', '-Wno-exit-time-destructors']
        # Reuse existing host archives exactly as the standalone value-store
        # runner does. Never rebuild stale/missing thin archive members.
        cls.archives = []
        for path in sorted(p for suffix in ('*.a', '*.rlib') for p in HOST.rglob(suffix)):
            with path.open('rb') as stream:
                thin = stream.read(8) == b'!<thin>\n'
            if thin:
                members = subprocess.check_output([str(cls.compiler.parent / 'llvm-ar'), 't', str(path)],
                                                   text=True).splitlines()
                if any(not (path.parent / member).is_file() for member in members):
                    continue
            cls.archives.append(str(path))
        directories = [HOST / 'obj/third_party/boringssl/boringssl_asm',
                       HOST / 'obj/third_party/perfetto',
                       HOST / 'obj/third_party/abseil-cpp']
        directories += [HOST / 'obj/third_party/zlib' / name for name in (
            'zlib_adler32_simd', 'zlib_crc32_simd', 'zlib_slide_hash_simd',
            'zlib_data_chunk_simd')]
        members = sorted(str(path) for directory in directories for path in directory.rglob('*.o'))
        dependencies = cls.root / 'source_sets.a'
        subprocess.run([str(cls.compiler.parent / 'llvm-ar'), 'qcs', str(dependencies), *members],
                       check=True, timeout=120)
        cls.archives.append(str(dependencies))
        cls.binary = cls.root / 'startup'
        cls.compile(cls.ctor, cls.init, cls.binary)
        print('Actual startup ctor/Init/getters SHA256:', hashlib.sha256(
            (cls.ctor + cls.init + cls.getters).encode()).hexdigest())

    @classmethod
    def tearDownClass(cls):
        cls.scratch.cleanup()

    @classmethod
    def compile(cls, ctor, init, binary):
        unit = binary.with_suffix('.cc')
        unit.write_text(HARNESS.replace('PRODUCTION_CONSTRUCTOR', ctor)
                        .replace('PRODUCTION_INIT', init).replace('PRODUCTION_GETTERS', cls.getters))
        obj = binary.with_suffix('.o')
        subprocess.run([str(cls.compiler), *cls.arguments, '-c', str(unit), '-o', str(obj)],
                       cwd=OUTPUT, check=True, timeout=90)
        subprocess.run([str(cls.compiler), '-fuse-ld=lld', '-nostdlib++', '-pthread',
                        '-Wl,--gc-sections,--error-limit=8', str(obj),
                        '-Wl,--start-group', *cls.archives, '-Wl,--end-group',
                        '-ldl', '-lrt', '-lm', '-latomic', '-o', str(binary)],
                       cwd=OUTPUT, check=True, timeout=90)

    def invoke(self, mode, binary=None):
        return subprocess.run([str(binary or self.binary), mode],
                              capture_output=True, text=True, timeout=10)

    def test_persistent_eager_consumers_before_runtime_init(self):
        result = self.invoke('persistent')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_guest_uses_memory_factory_before_runtime_init(self):
        result = self.invoke('guest')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_disabled_runtime_still_publishes_eager_services(self):
        for mode in ('disabled', 'disabled-guest'):
            result = self.invoke(mode)
            with self.subTest(mode=mode):
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_actual_check_rejects_second_init(self):
        result = self.invoke('double-init')
        self.assertIn(result.returncode, (-signal.SIGABRT, -signal.SIGILL, -signal.SIGTRAP),
                      result.stdout + result.stderr)
        self.assertIn('!initialized_', result.stderr)

    def test_old_late_factory_mutant_fails_before_init(self):
        prefix, eager = self.ctor.split('{', 1)
        mutant_ctor = prefix + '{}'
        self.assertIn('enabled_ = enabled;', self.init)
        mutant_init = self.init.replace('enabled_ = enabled;',
            'enabled_ = enabled;\n' + eager.rsplit('}', 1)[0], 1)
        binary = self.root / 'late-factory'
        self.compile(mutant_ctor, mutant_init, binary)
        result = self.invoke('persistent', binary)
        self.assertEqual(result.returncode, 21, result.stdout + result.stderr)
        self.assertIn('eager StorageFrontend boundary received null factory before Init', result.stderr)


if __name__ == '__main__':
    unittest.main()
