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
"""Execute actual extra-provider permission registration methods in isolation.

SDK-independent host test: generated Chrome metadata, FeatureProvider,
ForwardingFeature and PermissionsInfo are explicit synthetic boundaries. The
native AddPermissionFeatures/RegisterPermissions and AddFilteredFeatures bodies
are extracted unchanged. This does NOT test real permission metadata policy,
renderer bindings, chrome.scripting availability, engine startup or devices.
Mutants change only temporary fixture text, never production sources.
"""
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'chromium/embedder/pen_extensions_extra_api.cc'


def extract(source, signature):
    start = source.index(signature)
    end = source.index('{', start) + 1
    depth = 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start:end]


CPP = r'''
#include <algorithm>
#include <iostream>
#include <map>
#include <memory>
#include <set>
#include <stdexcept>
#include <string>
#include <string_view>
#include <utility>
#include <vector>
void Require(bool condition,const char* message) {
  if(!condition)throw std::runtime_error(message);
}
#define CHECK_EQ(a,b) Require((a)==(b),#a " == " #b)
namespace extensions {
// Synthetic metadata/registry boundaries; not reconstructed Chromium policy.
namespace mojom {
enum class APIPermissionID {kTab,kScripting,kHistory,kBookmarks,kDebugger,kDownloads,kProxy};
}
struct Feature {
  std::string key;
  int metadata_marker;
  Feature(std::string name,int marker):key(std::move(name)),metadata_marker(marker) {}
  virtual ~Feature() = default;
};
struct FeatureProvider {
  inline static int live=0;
  FeatureProvider(){++live;}
  ~FeatureProvider(){--live;}
  std::map<std::string,std::unique_ptr<const Feature>> features;
  const auto& GetAllFeatures() const {return features;}
  void AddFeature(std::string_view name,std::unique_ptr<Feature> feature) {
    Require(features.emplace(std::string(name),std::move(feature)).second,"duplicate feature");
  }
};
void AddChromePermissionFeatures(FeatureProvider* provider) {
  int marker=100;
  for(const char* name:{"tabs","scripting","history","bookmarks","debugger","downloads",
      "proxy","tabs.private","scripting.private","scriptingExtra","windows","privateChrome"}) {
    provider->AddFeature(name,std::make_unique<Feature>(name,++marker));
  }
}
struct Alias {const char* name;const char* real_name;};
struct APIPermissionInfo {
  struct InitInfo {mojom::APIPermissionID id;const char* name;int metadata_marker;};
};
namespace chrome_api_permissions {
const std::vector<APIPermissionInfo::InitInfo>& GetPermissionInfos() {
  using ID=mojom::APIPermissionID;
  static const std::vector<APIPermissionInfo::InitInfo> infos={
    {ID::kTab,"tabs",701},{ID::kScripting,"scripting",702},
    {ID::kHistory,"history",703},{ID::kBookmarks,"bookmarks",704},
    {ID::kDebugger,"debugger",705},{ID::kDownloads,"downloads",706},{ID::kProxy,"proxy",707}};
  return infos;
}
const std::vector<Alias>& GetPermissionAliases() {
  static const std::vector<Alias> aliases={{"windows","tabs"},{"windowsExtra","tabs"},
    {"privateChrome","tabs"},{"tabs","tabs"},{"scriptAlias","scripting"}};
  return aliases;
}
}
struct PermissionsInfo {
  std::map<std::string,APIPermissionInfo::InitInfo> infos;
  std::map<std::string,std::string> aliases;
  void RegisterPermissions(const std::vector<APIPermissionInfo::InitInfo>& input,
                           const std::vector<Alias>& names) {
    for(const auto& permission:input)
      Require(infos.emplace(permission.name,permission).second,"duplicate permission");
    for(const auto& alias:names)
      Require(aliases.emplace(alias.name,alias.real_name).second,"duplicate alias");
  }
  const APIPermissionInfo::InitInfo* Get(std::string name) const {
    if(auto found=aliases.find(name);found!=aliases.end())name=found->second;
    auto found=infos.find(name);return found==infos.end()?nullptr:&found->second;
  }
};
struct ProviderBoundary {
  virtual ~ProviderBoundary() = default;
  virtual void AddPermissionFeatures(FeatureProvider*) = 0;
  virtual void RegisterPermissions(PermissionsInfo*) = 0;
};
}
namespace pen {
// Availability/delegation is outside this test. Preserve identity and shared
// lifetime only, so the actual filter helper can run with no Chromium SDK.
class ForwardingFeature final : public ::extensions::Feature {
 public:
  explicit ForwardingFeature(std::shared_ptr<const Feature> feature)
      :Feature(*feature),retained_(std::move(feature)) {}
 private:
  const std::shared_ptr<const Feature> retained_;
};
PRODUCTION_FILTER
class RegistrationUnderTest final : public ::extensions::ProviderBoundary {
 public:
  PRODUCTION_FEATURES
  PRODUCTION_PERMISSIONS
};
void Exercise() {
  using ID=::extensions::mojom::APIPermissionID;
  RegistrationUnderTest provider;
  ::extensions::FeatureProvider features;
  ::extensions::PermissionsInfo permissions;
  provider.AddPermissionFeatures(&features);
  provider.RegisterPermissions(&permissions);
  Require(features.features.contains("tabs"),"missing tabs permission feature");
  Require(features.features.contains("scripting"),"missing scripting permission feature");
  Require(features.features.size()==2,"extra Chrome permission feature leaked");
  Require(features.features.at("tabs")->metadata_marker==101 &&
          features.features.at("scripting")->metadata_marker==102,
          "selected feature metadata identity lost");
  auto* tabs=permissions.Get("tabs");auto* scripting=permissions.Get("scripting");
  Require(tabs && tabs->id==ID::kTab,"missing tabs permission info");
  Require(scripting && scripting->id==ID::kScripting,"missing scripting permission info");
  Require(permissions.infos.size()==2,"extra Chrome permission info leaked");
  Require(tabs->metadata_marker==701 && scripting->metadata_marker==702,
          "selected permission metadata identity lost");
  Require(permissions.Get("windows")==tabs,"windows alias missing or misdirected");
  Require(permissions.aliases.size()==1 && permissions.aliases.at("windows")=="tabs",
          "extra Chrome alias leaked");
  for(const char* name:{"history","bookmarks","debugger","downloads","proxy", "privateChrome",
      "windowsExtra","tabs.private","scripting.private","scriptingExtra","scriptAlias"}) {
    Require(!features.features.contains(name),"unselected permission feature leaked");
    Require(permissions.Get(name)==nullptr,"unselected permission info or alias leaked");
  }
  // Distinct providers/registries, not a process-global fake loaded extension.
  ::extensions::FeatureProvider independent;
  ::extensions::PermissionsInfo independent_permissions;
  provider.AddPermissionFeatures(&independent);
  provider.RegisterPermissions(&independent_permissions);
  Require(independent.features.size()==2 && independent_permissions.Get("scripting"),
          "second registry not populated");
  Require(independent.features.at("scripting").get()!=features.features.at("scripting").get(),
          "registries share mutable feature ownership");
  permissions.infos.clear();permissions.aliases.clear();features.features.clear();
  Require(independent_permissions.Get("windows") && independent_permissions.Get("scripting") &&
          independent.features.at("scripting")->metadata_marker==102,
          "clearing one registry affected another");
}
}
int main() {
  try {
    pen::Exercise();
    Require(extensions::FeatureProvider::live==0,"generated feature owner leaked");
    std::cout<<"synthetic metadata boundary: tabs+scripting only; windows alias retained; no engine acceptance\n";
    return 0;
  } catch(const std::exception& error) {
    std::cerr<<error.what()<<'\n';return 1;
  }
}
'''


class ExtensionPermissionRegistration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = SOURCE.read_text()
        cls.filter = extract(source, 'void AddFilteredFeatures(')
        cls.features = extract(source, 'void AddPermissionFeatures(')
        cls.permissions = extract(source, 'void RegisterPermissions(')
        cls.temporary = tempfile.TemporaryDirectory(prefix='pen-extension-permission-registration-')
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.environment = dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',
                               UBSAN_OPTIONS='halt_on_error=1')
        cls.valid = cls.build('valid', cls.features, cls.permissions)

    @classmethod
    def build(cls, name, features, permissions):
        path = Path(cls.temporary.name) / (name + '.cc')
        path.write_text(CPP.replace('PRODUCTION_FILTER', cls.filter)
                        .replace('PRODUCTION_FEATURES', features)
                        .replace('PRODUCTION_PERMISSIONS', permissions))
        binary = path.with_suffix('')
        subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                        '-fsanitize=address,undefined', '-fno-pie', '-no-pie', str(path),
                        '-o', str(binary)], check=True, timeout=60)
        return binary

    @staticmethod
    def replace_once(text, pattern, replacement):
        result, count = re.subn(pattern, replacement, text)
        if count != 1:
            raise AssertionError('Mutant must change exactly one production expression: ' + pattern)
        return result

    def run_binary(self, binary):
        return subprocess.run([str(binary)], capture_output=True, text=True, timeout=10,
                              env=self.environment)

    def reject_mutant(self, name, features, permissions, diagnostic):
        result = self.run_binary(self.build(name, features, permissions))
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn(diagnostic, result.stderr)
        self.assertNotIn('AddressSanitizer', result.stderr)
        self.assertNotIn('runtime error:', result.stderr)

    def test_actual_methods_register_tabs_scripting_only_and_windows_alias(self):
        result = self.run_binary(self.valid)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('synthetic metadata boundary', result.stdout)
        self.assertIn('tabs+scripting only; windows alias retained', result.stdout)

    def test_missing_scripting_feature_mutant_fails(self):
        features = self.replace_once(self.features,
            r'name\s*==\s*"tabs"\s*\|\|\s*name\s*==\s*"scripting"', 'name == "tabs"')
        self.reject_mutant('missing-scripting-feature', features, self.permissions,
                           'missing scripting permission feature')

    def test_missing_scripting_permission_info_mutant_fails(self):
        permissions = self.replace_once(self.permissions,
            r'permission\.id\s*==\s*::extensions::mojom::APIPermissionID::kScripting', 'false')
        self.reject_mutant('missing-scripting-info', self.features, permissions,
                           'permissions.size() == 2u')

    def test_missing_scripting_still_fails_with_legacy_count_one(self):
        permissions = self.replace_once(self.permissions,
            r'permission\.id\s*==\s*::extensions::mojom::APIPermissionID::kScripting', 'false')
        permissions = self.replace_once(permissions,
            r'CHECK_EQ\(permissions\.size\(\),\s*2u\)', 'CHECK_EQ(permissions.size(), 1u)')
        self.reject_mutant('legacy-count-one', self.features, permissions,
                           'missing scripting permission info')

    def test_overbroad_chrome_feature_filter_mutant_fails(self):
        features = self.replace_once(self.features,
            r'name\s*==\s*"tabs"\s*\|\|\s*name\s*==\s*"scripting"', '(void(name), true)')
        self.reject_mutant('unfiltered-features', features, self.permissions,
                           'extra Chrome permission feature leaked')

    def test_lost_windows_alias_mutant_fails(self):
        permissions = self.replace_once(self.permissions,
            r'std::string_view\(alias\.name\)\s*==\s*"windows"',
            'std::string_view(alias.name) == "tabs"')
        self.reject_mutant('lost-windows-alias', self.features, permissions,
                           'windows alias missing or misdirected')


if __name__ == '__main__':
    unittest.main()
