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
"""Exercise extracted native registration calls and upstream registration bodies.

Registry, PrefService freeze, keyed-service registration and consumers are
explicit test boundaries. The upstream extension/custom-handlers method bodies, preference names,
PrefMap definitions, and native registration call block are actual source.
This is not whole-engine startup or device qualification. No GN/Ninja is run.
"""

import hashlib
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

from test_guest_extension_retirement import extract_method

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'chromium/embedder/pen_extensions_system.cc'
CHROMIUM = Path(os.environ.get('CHROMIUM_SOURCE',
    '/srv/Pb-build/research/chromium/chromium-150'))
OUTPUT = CHROMIUM / 'out/dictpen-arm64'
BROWSER = CHROMIUM / 'extensions/browser'
HELPERS = {
    'ExtensionPrefs': ('extension_prefs.cc', 'RegisterProfilePrefs'),
    'PermissionsManager': ('permissions_manager.cc', 'RegisterProfilePrefs'),
    'RuntimeAPI': ('api/runtime/runtime_api.cc', 'RegisterPrefs'),
    'AudioAPI': ('api/audio/audio_api.cc', 'RegisterUserPrefs'),
}


def string_declaration(source, name):
    pattern = (r'(?:inline\s+)?(?:constexpr\s+)?(?:const\s+)?char\s+' + re.escape(name)
               + r'\[\]\s*=\s*(?:"(?:\\.|[^"\\])*"\s*)+;')
    matches = re.findall(pattern, source)
    if len(matches) != 1:
        raise ValueError('Expected one real string declaration: ' + name)
    return matches[0]


HARNESS = r'''
#include "build/build_config.h"
#include "components/supervised_user/core/common/buildflags.h"
#include "extensions/browser/pref_types.h"
#include <iostream>
#include <map>
#include <memory>
#include <stdexcept>
#include <string>
#include <variant>

// All preference infrastructure in this fixture is an explicit boundary.
namespace base {
struct Time {};
template <typename T> std::shared_ptr<T> MakeRefCounted() {
  return std::make_shared<T>();
}
}
class PrefRegistrySimple {
 public:
  struct Entry {
    std::string type;
    std::variant<std::monostate, bool, int, double, std::string> value;
    int flags;
  };
  template <typename T>
  void Add(const char* name, const char* type, T value, int flags = 0) {
    if (frozen) throw std::runtime_error("late registration: " + std::string(name));
    if (!entries.emplace(name, Entry{type, value, flags}).second)
      throw std::runtime_error("duplicate registration: " + std::string(name));
  }
  void RegisterDictionaryPref(const char* name, int flags = 0) {
    Add(name, "dictionary", std::monostate{}, flags);
  }
  void RegisterListPref(const char* name, int flags = 0) {
    Add(name, "list", std::monostate{}, flags);
  }
  void RegisterBooleanPref(const char* name, bool value) { Add(name, "bool", value); }
  void RegisterIntegerPref(const char* name, int value) { Add(name, "int", value); }
  void RegisterDoublePref(const char* name, double value) { Add(name, "double", value); }
  void RegisterStringPref(const char* name, std::string value) { Add(name, "string", value); }
  void RegisterTimePref(const char* name, base::Time) { Add(name, "time", std::monostate{}); }
  const Entry& Read(const char* name, const char* type) const {
    if (!frozen) throw std::runtime_error("consumer ran before PrefService boundary");
    auto found = entries.find(name);
    if (found == entries.end()) throw std::runtime_error("unregistered pref: " + std::string(name));
    if (found->second.type != type) throw std::runtime_error("incorrect pref type: " + std::string(name));
    return found->second;
  }
  std::map<std::string, Entry> entries;
  bool frozen = false;
};
namespace user_prefs {
class PrefRegistrySyncable : public PrefRegistrySimple {
 public:
  static constexpr int SYNCABLE_PREF = 1;
};
}
class BrowserContextDependencyManager {
 public:
  static BrowserContextDependencyManager* GetInstance() {
    static BrowserContextDependencyManager manager;
    return &manager;
  }
  void RegisterProfilePrefsForServices(PrefRegistrySimple* registry) {
    if (registry->frozen) throw std::runtime_error("factory registration after freeze");
    // Models factories only. It intentionally does NOT register manual helpers.
    ++factory_registrations;
  }
  int factory_registrations = 0;
};
CONSTANT_DECLARATIONS
namespace extensions {
class ExtensionPrefs {
 public:
  static void RegisterProfilePrefs(user_prefs::PrefRegistrySyncable*);
};
class PermissionsManager {
 public:
  static void RegisterProfilePrefs(user_prefs::PrefRegistrySyncable*);
};
class RuntimeAPI {
 public:
  static void RegisterPrefs(PrefRegistrySimple*);
};
class AudioAPI {
 public:
  static void RegisterUserPrefs(PrefRegistrySimple*);
};
UPSTREAM_METHODS
}
CUSTOM_HANDLER_DECLARATIONS

void Require(bool value, const char* error) {
  if (!value) throw std::runtime_error(error);
}
void RegistrationAndConsumerBoundary(const std::string& omitted, bool late, bool duplicate) {
  NATIVE_REGISTRATION_BLOCK
  Require(manager->factory_registrations > 0, "native factory registration was omitted");
  registry->frozen = true;  // Explicit PrefServiceFactory::Create boundary.
  if (late) ::extensions::PermissionsManager::RegisterProfilePrefs(registry.get());
  using namespace extensions;
  // Models constructor/storage and later API consumers; not real constructors.
  registry->Read(pref_names::kExtensions, "dictionary");
  registry->Read(kUserPermissions.name, "dictionary");
  Require(!std::get<bool>(registry->Read(kPrefLastRestartWasDueToDelayedRestartApi, "bool").value),
          "runtime restart default is not false");
  Require(std::get<double>(registry->Read(kPrefLastRestartAfterDelayTime, "double").value) == 0.0,
          "runtime restart default is not zero");
  registry->Read(kAudioApiStableDeviceIds, "list");
  registry->Read(custom_handlers::prefs::kRegisteredProtocolHandlers, "list");
  registry->Read(custom_handlers::prefs::kIgnoredProtocolHandlers, "list");
  registry->Read(custom_handlers::prefs::kPolicyRegisteredProtocolHandlers, "list");
  registry->Read(custom_handlers::prefs::kPolicyIgnoredProtocolHandlers, "list");
  Require(std::get<bool>(registry->Read(custom_handlers::prefs::kCustomHandlersEnabled, "bool").value),
          "upstream custom-handlers registration default changed");
  Require(std::get<std::string>(registry->Read(pref_names::kLastChromeVersion, "string").value).empty(),
          "version migration default changed");
  registry->Read(pref_names::kExtendedBackgroundLifetimeForPortConnectionsToUrls, "list");
  Require(registry->Read(pref_names::kPinnedExtensions, "list").flags ==
          user_prefs::PrefRegistrySyncable::SYNCABLE_PREF, "syncable pref flag lost");
  if (duplicate) {
    registry->frozen = false;
    PermissionsManager::RegisterProfilePrefs(registry.get());
  }
}
int main(int argc, char** argv) {
  try {
    Require(argc == 2, "one mode required");
    const std::string mode = argv[1];
    const bool late = mode == "late";
    RegistrationAndConsumerBoundary(late ? "PermissionsManager" : mode, late, mode == "duplicate");
    // A separate Guest context must register its own independent registry too.
    RegistrationAndConsumerBoundary("valid", false, false);
    std::cout << "extracted registration bodies/calls passed (explicit registry boundary)\n";
    return 0;
  } catch (const std::exception& error) {
    std::cerr << error.what() << '\n';
    return 23;
  }
}
'''


class ExtensionPrefRegistrationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SOURCE.read_text()
        cls.initialize = extract_method(cls.source, 'void Initialize(')
        cls.ready = extract_method(cls.source, 'void PrefsReady(')
        start = cls.initialize.index('auto registry = ')
        end = cls.initialize.index('PrefServiceFactory factory;')
        cls.native = cls.initialize[start:end]
        cls.methods = []
        cls.units = {}
        for owner, (path, method) in HELPERS.items():
            cls.units[owner] = (BROWSER / path).read_text()
            cls.methods.append(extract_method(cls.units[owner], f'void {owner}::{method}('))
        methods = '\n'.join(cls.methods)
        custom = CHROMIUM / 'components/custom_handlers'
        cls.custom_method = extract_method((custom / 'protocol_handler_registry.cc').read_text(),
                                          'void ProtocolHandlerRegistry::RegisterProfilePrefs(')
        custom_names = sorted(set(re.findall(r'prefs::(k\w+)', cls.custom_method)))
        custom_constants = '\n'.join(string_declaration((custom / 'pref_names.cc').read_text(), name)
                                     for name in custom_names)
        custom_declarations = ('namespace custom_handlers {\nnamespace prefs {\n' + custom_constants
            + '\n}\nclass ProtocolHandlerRegistry { public:\n'
              'static void RegisterProfilePrefs(user_prefs::PrefRegistrySyncable*);\n};\n'
            + cls.custom_method + '\n}')
        # Copy actual string declarations, never synthesize pref name values.
        constants = []
        for namespace, path in (
            ('extensions::pref_names', BROWSER / 'pref_names.h'),
            ('prefs', CHROMIUM / 'components/supervised_user/core/common/pref_names.h'),
        ):
            qualifier = namespace.split('::')[-1]
            names = sorted(set(re.findall(r'\b' + qualifier + r'::(k\w+)', methods)))
            declarations = '\n'.join(string_declaration(path.read_text(), name) for name in names)
            constants.append(f'namespace {namespace} {{\n{declarations}\n}}')
        local_names = ('kExtensionsBlocklistUpdate', 'kInstallSignature', 'kExternalUninstalls')
        declarations = [string_declaration(cls.units['ExtensionPrefs'], name) for name in local_names]
        declarations += [string_declaration(cls.units['RuntimeAPI'], name) for name in (
            'kPrefLastRestartAfterDelayTime', 'kPrefLastRestartWasDueToDelayedRestartApi')]
        declarations.append(string_declaration((BROWSER / 'api/audio/pref_names.cc').read_text(),
                                              'kAudioApiStableDeviceIds'))
        constants.append('namespace extensions {\n' + '\n'.join(declarations) + '\n}')
        # Each omission mutant removes a real native call, preserving other calls.
        native = cls.native
        for owner, (_, method) in HELPERS.items():
            call = f'::extensions::{owner}::{method}(registry.get());'
            if native.count(call) != 1:
                raise ValueError('Expected exactly one native registration: ' + call)
            native = native.replace(call, f'if (omitted != "{owner}" && omitted != "factory-only") {call}')
        custom_call = 'custom_handlers::ProtocolHandlerRegistry::RegisterProfilePrefs(registry.get());'
        if native.count(custom_call) != 1:
            raise ValueError('Expected one native custom-handlers registration')
        native = native.replace(custom_call,
            f'if (omitted != "ProtocolHandlerRegistry" && omitted != "factory-only") {custom_call}')
        cls.scratch = tempfile.TemporaryDirectory(prefix='pen-extension-pref-registration-')
        cls.addClassCleanup(cls.scratch.cleanup)
        root = Path(cls.scratch.name)
        unit = root / 'registration.cc'
        unit.write_text(HARNESS.replace('CONSTANT_DECLARATIONS', '\n'.join(constants))
                        .replace('UPSTREAM_METHODS', methods)
                        .replace('CUSTOM_HANDLER_DECLARATIONS', custom_declarations)
                        .replace('NATIVE_REGISTRATION_BLOCK', native))
        cls.binary = root / 'registration'
        compiler = CHROMIUM / 'third_party/llvm-build/Release+Asserts/bin/clang++'
        subprocess.run([str(compiler), '-std=c++20', '-Wall', '-Wextra', '-Werror',
                        '-I' + str(CHROMIUM), '-I' + str(OUTPUT / 'gen'), str(unit),
                        str(BROWSER / 'pref_types.cc'), '-o', str(cls.binary)],
                       check=True, timeout=60)
        print('Actual native calls/upstream bodies SHA256:', hashlib.sha256(
            (cls.native + methods + cls.custom_method).encode()).hexdigest())

    def invoke(self, mode):
        return subprocess.run([str(self.binary), mode], capture_output=True, text=True, timeout=10)

    def test_actual_methods_register_types_defaults_and_each_context(self):
        result = self.invoke('valid')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_omitting_each_manual_call_rejects_consumer(self):
        expected = {
            'ExtensionPrefs': 'extensions.settings',
            'PermissionsManager': 'extensions.user_permissions',
            'RuntimeAPI': 'last_restart_was_due_to_delayed_restart_api',
            'AudioAPI': 'extensions.audio.stable_device_ids',
            'ProtocolHandlerRegistry': 'custom_handlers.registered_protocol_handlers',
        }
        for owner, key in expected.items():
            with self.subTest(owner=owner):
                result = self.invoke(owner)
                self.assertEqual(result.returncode, 23, result.stdout + result.stderr)
                self.assertIn('unregistered pref: ' + key, result.stderr)

    def test_factory_registration_is_not_manual_registration(self):
        result = self.invoke('factory-only')
        self.assertEqual(result.returncode, 23, result.stdout + result.stderr)
        self.assertIn('unregistered pref: extensions.settings', result.stderr)

    def test_late_registration_is_rejected(self):
        result = self.invoke('late')
        self.assertEqual(result.returncode, 23, result.stdout + result.stderr)
        self.assertIn('late registration: extensions.user_permissions', result.stderr)

    def test_duplicate_registration_is_rejected(self):
        result = self.invoke('duplicate')
        self.assertEqual(result.returncode, 23, result.stdout + result.stderr)
        self.assertIn('duplicate registration: extensions.user_permissions', result.stderr)

    def test_native_registration_precedes_prefservice_and_keyed_consumers(self):
        create = self.initialize.index('prefs_ = factory.Create(registry);')
        ensure = self.initialize.index('EnsureBrowserContextKeyedServiceFactoriesBuilt();')
        for owner, (_, method) in HELPERS.items():
            position = self.initialize.index(f'::extensions::{owner}::{method}(registry.get());')
            self.assertLess(ensure, position)
            self.assertLess(position, create)
        self.assertLess(self.initialize.index('RegisterProfilePrefsForServices(registry.get());'), create)
        self.assertLess(self.initialize.index(
            'custom_handlers::ProtocolHandlerRegistry::RegisterProfilePrefs(registry.get());'), create)
        self.assertLess(create, self.initialize.index('UserPrefs::Set(context_, prefs_.get());'))
        self.assertLess(create, self.initialize.index('else PrefsReady('))
        self.assertLess(self.ready.index('CreateBrowserContextServices(context_);'),
                        self.ready.index('InitForRegularProfile('))

    def test_upstream_manual_helper_inventory_and_chrome_reference(self):
        declarations = set()
        for path in BROWSER.rglob('*.h'):
            if any(word in path.name for word in ('test', 'mock', 'fake')):
                continue
            for method in re.findall(r'static void (Register(?:Profile|User)?Prefs)\(', path.read_text()):
                declarations.add((path.relative_to(BROWSER).as_posix(), method))
        expected = {(path.replace('.cc', '.h'), method) for path, method in HELPERS.values()}
        self.assertEqual(declarations, expected, 'New manual helpers need explicit startup audit')
        chrome = (CHROMIUM / 'chrome/browser/prefs/browser_prefs.cc').read_text()
        for owner, (_, method) in HELPERS.items():
            self.assertIn(f'extensions::{owner}::{method}(registry);', chrome)

    def test_consumer_source_paths_match_boundary_keys(self):
        permissions = self.units['PermissionsManager']
        ctor = extract_method(permissions, 'PermissionsManager::PermissionsManager(')
        read = extract_method(permissions, 'std::set<url::Origin> GetSitesFromPrefs(')
        self.assertIn('GetSitesFromPrefs(extension_prefs_, kRestrictedSites)', ctor)
        self.assertIn('extension_prefs->GetPrefAsDictionary(kUserPermissions)', read)
        runtime = self.units['RuntimeAPI']
        self.assertIn('GetBoolean(kPrefLastRestartWasDueToDelayedRestartApi)', runtime)
        self.assertIn('GetDouble(kPrefLastRestartAfterDelayTime)', runtime)
        audio = (BROWSER / 'api/audio/audio_device_id_calculator.cc').read_text()
        self.assertIn('pref_service->GetList(kAudioApiStableDeviceIds)', audio)
        template = (BROWSER / 'browser_context_keyed_api_factory.h').read_text()
        self.assertNotIn('RegisterProfilePrefs(', template)


if __name__ == '__main__':
    unittest.main()
