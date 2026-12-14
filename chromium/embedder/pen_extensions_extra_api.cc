// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// IsUnsupportedManagementMethod, IsExtraAPI
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.

#include "pen_browser/pen_extensions_extra_api.h"

#include <array>
#include <memory>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "base/check.h"
#include "base/check_op.h"
#include "base/functional/callback.h"
#include "chrome/common/extensions/api/api_features.h"
#include "chrome/common/extensions/api/generated_schemas.h"
#include "chrome/common/extensions/api/permission_features.h"
#include "chrome/common/extensions/permissions/chrome_api_permissions.h"
#include "extensions/common/alias.h"
#include "extensions/common/core_extensions_api_provider.h"
#include "extensions/common/features/feature.h"
#include "extensions/common/features/feature_provider.h"
#include "extensions/common/permissions/permissions_info.h"

namespace pen {
namespace {

bool IsTestAPI(std::string_view name) {
  return name == "test" || name.starts_with("test.");
}

constexpr std::array<std::string_view, 6> kUnsupportedManagementMethods = {
    "management.launchApp", "management.createAppShortcut",
    "management.setLaunchType", "management.generateAppForLink",
    "management.installReplacementWebApp", "management.setEnabled"};

bool IsUnsupportedManagementMethod(std::string_view name) {
  for (auto method : kUnsupportedManagementMethods) {
    if (method == name) return true;
  }
  return false;
}

bool IsExtraAPI(std::string_view name) {
  constexpr std::array<std::string_view, 4> namespaces = {
      "tabs", "windows", "action", "permissions"};
  for (std::string_view api : namespaces) {
    if (name == api ||
        (name.starts_with(api) && name.size() > api.size() &&
         name[api.size()] == '.')) {
      return true;
    }
  }
  return false;
}

// FeatureProvider exposes neither extraction nor cloning. Aliasing shared
// ownership keeps the original generated definitions alive without mutating
// its const map or reconstructing (and potentially weakening) availability
// rules.
class ForwardingFeature final : public ::extensions::Feature {
 public:
  explicit ForwardingFeature(std::shared_ptr<const Feature> feature,
                             bool implemented = true)
      : feature_(std::move(feature)),
        implemented_(implemented &&
                     feature_->name() != "permissions.addHostAccessRequest" &&
                     feature_->name() != "permissions.removeHostAccessRequest" &&
                     !IsUnsupportedManagementMethod(feature_->name())) {
    set_name(feature_->name());
    set_alias(feature_->alias());
    set_source(feature_->source());
    no_parent_ = feature_->no_parent();
  }
  ~ForwardingFeature() override = default;

  bool IsInternal() const override { return feature_->IsInternal(); }
  bool RequiresDelegatedAvailabilityCheck() const override {
    return feature_->RequiresDelegatedAvailabilityCheck();
  }
  void SetDelegatedAvailabilityCheckHandler(
      DelegatedAvailabilityCheckHandler handler) override {
    CHECK(RequiresDelegatedAvailabilityCheck());
    CHECK(handler);
    CHECK(delegated_check_.is_null());
    delegated_check_ = std::move(handler);
  }

  Availability IsAvailableToManifest(
      const ::extensions::HashedExtensionId& hashed_id,
      ::extensions::Manifest::Type type,
      ::extensions::mojom::ManifestLocation location,
      int manifest_version,
      Platform platform,
      int context_id) const override {
    return feature_->IsAvailableToManifest(hashed_id, type, location,
                                           manifest_version, platform,
                                           context_id);
  }
  Availability IsAvailableToEnvironment(int context_id) const override {
    return feature_->IsAvailableToEnvironment(context_id);
  }
  bool IsIdInBlocklist(
      const ::extensions::HashedExtensionId& hashed_id) const override {
    return feature_->IsIdInBlocklist(hashed_id);
  }
  bool IsIdInAllowlist(
      const ::extensions::HashedExtensionId& hashed_id) const override {
    return feature_->IsIdInAllowlist(hashed_id);
  }

 private:
  Availability IsAvailableToContextImpl(
      const ::extensions::Extension* extension,
      ::extensions::mojom::ContextType context,
      const GURL& url,
      Platform platform,
      int context_id,
      bool check_developer_mode,
      const ::extensions::ContextData& context_data) const override {
    if (!implemented_) {
      return Availability(AvailabilityResult::kNotPresent,
                          "This API is not supported by Pen Browser");
    }
    Availability result =
        check_developer_mode
            ? feature_->IsAvailableToContext(extension, context, url, platform,
                                             context_id, context_data)
            : feature_->IsAvailableToContextIgnoringDevMode(
                  extension, context, url, platform, context_id, context_data);
    // The generated feature received the same delegated-check map when it was
    // added to its temporary provider. Apply a check installed on this wrapper
    // as an additional restriction, never a replacement for upstream checks.
    if (result.is_available() && !delegated_check_.is_null() &&
        !delegated_check_.Run(name(), extension, context, url, platform,
                             context_id, check_developer_mode, context_data)) {
      return Availability(AvailabilityResult::kFailedDelegatedAvailabilityCheck,
                          "Pen extension feature availability check failed");
    }
    return result;
  }
  bool HasDelegatedAvailabilityCheckHandler() const override {
    return !delegated_check_.is_null();
  }

  const std::shared_ptr<const Feature> feature_;
  const bool implemented_;
  DelegatedAvailabilityCheckHandler delegated_check_;
};

void AddFilteredFeatures(
    std::shared_ptr<::extensions::FeatureProvider> generated,
    bool (*include)(std::string_view),
    ::extensions::FeatureProvider* destination) {
  for (const auto& [name, feature] : generated->GetAllFeatures()) {
    if (include(name)) {
      // All aliases of this shared_ptr retain the generated FeatureProvider;
      // non-selected definitions are never added to the active feature table.
      auto retained = std::shared_ptr<const ::extensions::Feature>(
          generated, feature.get());
      destination->AddFeature(
          name, std::make_unique<ForwardingFeature>(std::move(retained)));
    }
  }
}

class PenCoreAPIProvider final
    : public ::extensions::CoreExtensionsAPIProvider {
 public:
  void AddAPIFeatures(::extensions::FeatureProvider* provider) override {
    auto generated = std::make_shared<::extensions::FeatureProvider>();
    CoreExtensionsAPIProvider::AddAPIFeatures(generated.get());
    AddFilteredFeatures(generated,
                        [](std::string_view name) { return !IsTestAPI(name); },
                        provider);
    // Several app methods inherit the root management feature and have no
    // generated child entry. Omitting them would NOT disable them: explicitly
    // publish unavailable children so neither bindings nor browser dispatch
    // falls back to root availability. setEnabled is also denied: its core
    // handler reports success unconditionally after a void delegate mutation,
    // even if Registrar or a newly changed policy refuses that mutation.
    const auto* management = generated->GetFeature("management");
    CHECK(management);
    for (auto name : kUnsupportedManagementMethods) {
      auto retained = std::shared_ptr<const ::extensions::Feature>(
          generated, management);
      auto unavailable = std::make_unique<ForwardingFeature>(
          std::move(retained), false);
      unavailable->set_name(name);
      provider->AddFeature(name, std::move(unavailable));
    }
  }
  bool IsAPISchemaGenerated(const std::string& name) override {
    return !IsTestAPI(name) &&
           CoreExtensionsAPIProvider::IsAPISchemaGenerated(name);
  }
  std::string_view GetAPISchema(const std::string& name) override {
    return IsTestAPI(name) ? std::string_view()
                           : CoreExtensionsAPIProvider::GetAPISchema(name);
  }
};

class PenExtraAPIProvider final : public ::extensions::ExtensionsAPIProvider {
 public:
  void AddAPIFeatures(::extensions::FeatureProvider* provider) override {
    auto generated = std::make_shared<::extensions::FeatureProvider>();
    ::extensions::AddChromeAPIFeatures(generated.get());
    AddFilteredFeatures(std::move(generated), IsExtraAPI, provider);
  }
  void AddPermissionFeatures(::extensions::FeatureProvider* provider) override {
    auto generated = std::make_shared<::extensions::FeatureProvider>();
    ::extensions::AddChromePermissionFeatures(generated.get());
    AddFilteredFeatures(std::move(generated),
                        [](std::string_view name) {
                          return name == "tabs" || name == "scripting";
                        },
                        provider);
  }
  void AddManifestFeatures(::extensions::FeatureProvider* provider) override {
    // The selected APIs depend only on manifest features already in core.
  }
  void AddBehaviorFeatures(::extensions::FeatureProvider* provider) override {}
  void AddAPIJSONSources(
      ::extensions::JSONFeatureProviderSource* json_source) override {
    // Raw feature JSON is test introspection, not the runtime feature table.
    // Loading Chrome's complete JSON here would publish private definitions.
  }
  bool IsAPISchemaGenerated(const std::string& name) override {
    return IsExtraAPI(name) &&
           ::extensions::api::ChromeGeneratedSchemas::IsGenerated(name);
  }
  std::string_view GetAPISchema(const std::string& name) override {
    return IsExtraAPI(name)
               ? ::extensions::api::ChromeGeneratedSchemas::Get(name)
               : std::string_view();
  }
  void RegisterPermissions(::extensions::PermissionsInfo* info) override {
    std::vector<::extensions::APIPermissionInfo::InitInfo> permissions;
    for (const auto& permission :
         ::extensions::chrome_api_permissions::GetPermissionInfos()) {
      if (permission.id == ::extensions::mojom::APIPermissionID::kTab ||
          permission.id == ::extensions::mojom::APIPermissionID::kScripting) {
        permissions.push_back(permission);
      }
    }
    CHECK_EQ(permissions.size(), 2u);
    std::vector<::extensions::Alias> aliases;
    for (const auto& alias :
         ::extensions::chrome_api_permissions::GetPermissionAliases()) {
      if (std::string_view(alias.name) == "windows" &&
          std::string_view(alias.real_name) == "tabs") {
        aliases.push_back(alias);
      }
    }
    CHECK_EQ(aliases.size(), 1u);
    info->RegisterPermissions(permissions, aliases);
  }
  void RegisterManifestHandlers(
      ::extensions::ManifestHandlerRegistry* registry) override {
    // Core owns ExtensionActionHandler; do not register Chrome's handler set.
  }
};

}  // namespace

std::unique_ptr<::extensions::ExtensionsAPIProvider>
CreatePenExtensionsCoreAPIProvider() {
  return std::make_unique<PenCoreAPIProvider>();
}

std::unique_ptr<::extensions::ExtensionsAPIProvider>
CreatePenExtensionsExtraAPIProvider() {
  return std::make_unique<PenExtraAPIProvider>();
}

}  // namespace pen
