// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// RetireGuestDirectory
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include "pen_browser/pen_extensions_system.h"

#include <limits>
#include <map>
#include <utility>
#include <sys/stat.h>
#include "base/command_line.h"
#include "base/barrier_closure.h"
#include "base/files/file_enumerator.h"
#include "base/files/file_util.h"
#include "base/functional/bind.h"
#include "base/functional/callback_helpers.h"
#include "base/logging.h"
#include "base/memory/weak_ptr.h"
#include "base/no_destructor.h"
#include "base/rand_util.h"
#include "base/strings/string_number_conversions.h"
#include "base/one_shot_event.h"
#include "base/run_loop.h"
#include "base/strings/string_split.h"
#include "base/strings/utf_string_conversions.h"
#include "base/task/thread_pool.h"
#include "components/keyed_service/content/browser_context_dependency_manager.h"
#include "components/custom_handlers/protocol_handler_registry.h"
#include "components/pref_registry/pref_registry_syncable.h"
#include "components/prefs/in_memory_pref_store.h"
#include "components/prefs/pref_service.h"
#include "components/prefs/pref_service_factory.h"
#include "components/sync/model/string_ordinal.h"
#include "components/user_prefs/user_prefs.h"
#include "components/value_store/value_store_factory_impl.h"
#include "content/public/browser/browser_context.h"
#include "content/public/browser/browser_thread.h"
#include "content/public/browser/storage_partition.h"
#include "extensions/browser/browser_context_keyed_service_factories.h"
#include "extensions/browser/api/audio/audio_api.h"
#include "extensions/browser/api/runtime/runtime_api.h"
#include "extensions/browser/api/storage/storage_frontend.h"
#include "extensions/browser/api/declarative_net_request/install_index_helper.h"
#include "extensions/browser/install_flag.h"
#include "extensions/browser/disable_reason.h"
#include "extensions/browser/extension_prefs.h"
#include "extensions/browser/extension_file_task_runner.h"
#include "extensions/browser/extension_prefs_factory.h"
#include "extensions/browser/extension_registrar.h"
#include "extensions/browser/extension_registrar_factory.h"
#include "extensions/browser/extension_registry.h"
#include "extensions/browser/extension_registry_factory.h"
#include "extensions/browser/extension_action.h"
#include "extensions/browser/extension_action_manager.h"
#include "extensions/browser/event_router.h"
#include "extensions/browser/extension_system.h"
#include "extensions/browser/extension_system_provider.h"
#include "extensions/browser/extensions_browser_client.h"
#include "extensions/browser/management_policy.h"
#include "extensions/browser/null_app_sorting.h"
#include "extensions/browser/permissions/permissions_updater.h"
#include "extensions/browser/permissions/active_tab_permission_granter.h"
#include "extensions/browser/permissions_manager.h"
#include "extensions/browser/process_manager_factory.h"
#include "extensions/browser/renderer_startup_helper.h"
#include "extensions/browser/quota_service.h"
#include "extensions/browser/service_worker_manager.h"
#include "extensions/browser/state_store.h"
#include "extensions/browser/unloaded_extension_reason.h"
#include "extensions/browser/uninstall_reason.h"
#include "extensions/browser/user_script_manager.h"
#include "extensions/common/extension.h"
#include "extensions/common/extension_l10n_util.h"
#include "extensions/common/file_util.h"
#include "extensions/browser/extension_util.h"
#include "extensions/common/api/extension_action/action_info.h"
#include "extensions/common/manifest_handlers/options_page_info.h"
#include "extensions/common/manifest_handlers/permissions_parser.h"
#include "extensions/common/permissions/api_permission_set.h"
#include "extensions/common/permissions/permission_set.h"
#include "extensions/common/permissions/permissions_data.h"
#include "content/public/browser/web_contents.h"
#include "pen_browser/pen_extension_value_store.h"
#include "pen_browser/pen_extensions_browser_client.h"
#include "pen_browser/pen_extensions_content.h"
#include "pen_browser/pen_guest_directory.h"
#include "pen_browser/pen_extension_package.h"
#include "pen_browser/pen_extension_catalog.h"

namespace pen {
namespace {
namespace ext = ::extensions;
using NativeResult = pen::extensions::Result;
using NativeStatus = pen::extensions::Status;

struct LoadedPackage {
  scoped_refptr<ext::Extension> extension;
  std::string error;
  base::DictValue rules = {};
};
bool ManagedPath(const base::FilePath& profile,const std::string& id,const base::FilePath& path) {
  return path.BaseName().value()=="content" &&
      path.DirName().DirName()==profile.AppendASCII("ManagedExtensions").AppendASCII(id) &&
      base::Uuid::ParseLowercase(path.DirName().BaseName().value()).is_valid();
}
LoadedPackage ReadPackage(base::FilePath path, const std::string& expected_id,
    bool managed=false,bool index=true) {
  // Unpacked packages are explicitly host-authorized developer inputs. Refuse
  // symlinks and unbounded trees before invoking the upstream manifest parser.
  base::FilePath canonical;
  if (!path.IsAbsolute() || !base::NormalizeFilePath(path, &canonical) ||
      canonical != path || base::IsLink(path)) return {nullptr, "Invalid extension directory"};
  size_t count = 0;
  int64_t total = 0;
  base::FileEnumerator files(path, true, base::FileEnumerator::FILES |
      base::FileEnumerator::DIRECTORIES | base::FileEnumerator::SHOW_SYM_LINKS);
  for (auto entry = files.Next(); !entry.empty(); entry = files.Next()) {
    auto info = files.GetInfo();
    if (++count > 4096 || base::IsLink(entry)) return {nullptr, "Extension tree limit or symlink"};
    if (!info.IsDirectory()) {
      struct stat status;
      if (lstat(entry.value().c_str(), &status) || !S_ISREG(status.st_mode))
        return {nullptr, "Extension resources must be regular files"};
      const auto size = info.GetSize();
      if (size < 0 || size > 64 * 1024 * 1024 || total > 64 * 1024 * 1024 - size)
        return {nullptr, "Extension size limit"};
      total += size;
    }
  }
  const auto manifest_size = base::GetFileSize(path.AppendASCII("manifest.json"));
  if (!manifest_size || *manifest_size > 1024 * 1024)
    return {nullptr, "Missing or oversized manifest"};
  std::u16string error;
  auto extension = ext::file_util::LoadExtension(path,managed?expected_id:std::string(),
      managed?ext::mojom::ManifestLocation::kInternal:ext::mojom::ManifestLocation::kUnpacked,
      ext::Extension::NO_FLAGS, &error);
  if (!extension) return {nullptr, base::UTF16ToUTF8(error)};
  if (extension->manifest_version() != 3 || !extension->is_extension())
    return {nullptr, "Only Manifest V3 extensions are supported"};
  if (extension->manifest()->value()->contains("protocol_handlers"))
    return {nullptr, "External protocol handlers are not supported"};
  if (!expected_id.empty() && extension->id() != expected_id)
    return {nullptr, "Extension identity changed"};
  if (!ext::file_util::CheckForIllegalFilenames(path, &error))
    return {nullptr, base::UTF16ToUTF8(error)};
  if (!extension_l10n_util::ValidateExtensionLocales(path, *extension->manifest()->value(), &error))
    return {nullptr, base::UTF16ToUTF8(error)};
  if(!index)return {std::move(extension),{}, {}};
  auto indexed = ext::declarative_net_request::InstallIndexHelper::IndexAndPersistRulesOnInstall(*extension);
  if (!indexed.has_value()) return {nullptr, std::move(indexed.error())};
  return {std::move(extension), {}, std::move(indexed.value())};
}

struct LocalInstall {
  std::optional<LocalExtensionPackage> package;
  LoadedPackage loaded;
  scoped_refptr<const ext::Extension> previous;
  LoadedPackage rollback;
  std::optional<pen::extensions::StorePackageIdentity> store;
};

std::unique_ptr<LocalInstall> PrepareInstall(base::FilePath source,base::FilePath profile,
    scoped_refptr<const ext::Extension> previous,std::optional<pen::extensions::StorePackageIdentity> store) {
  auto result=std::make_unique<LocalInstall>();
  result->previous=std::move(previous);
  result->store=std::move(store);
  auto prepared=PrepareLocalExtensionPackage(source,profile);
  if(!prepared.has_value()){result->loaded.error=prepared.error();return result;}
  result->package.emplace(std::move(prepared.value()));
  if(result->store && (result->package->archive_size!=result->store->size ||
      result->package->archive_sha256!=result->store->sha256)) {
    result->loaded.error="Store package size or SHA256 does not match";return result;
  }
  const auto root=result->package->directory->GetPath().AppendASCII("content");
  auto parsed=ReadPackage(root,{},false,false);
  if(!parsed.extension){result->loaded=std::move(parsed);return result;}
  std::string id=result->package->signed_id;
  if(result->store && ((id.empty() && !parsed.extension->manifest()->value()->contains("key")) ||
      (!id.empty() && id!=result->store->id) || (id.empty() && parsed.extension->id()!=result->store->id) ||
      parsed.extension->version().GetString()!=result->store->version)) {
    result->loaded.error="Store package requires a matching stable identity and version";return result;
  }
  if(id.empty())id=result->previous?result->previous->id():parsed.extension->id();
  if((result->previous && result->previous->id()!=id) ||
      (parsed.extension->manifest()->value()->contains("key") && parsed.extension->id()!=id)) {
    result->loaded.error="Extension identity does not match";return result;
  }
  result->loaded=ReadPackage(root,id,true,false);
  if(result->loaded.extension && result->previous &&
      result->loaded.extension->version().CompareTo(result->previous->version())<=0) {
    result->loaded.extension=nullptr;result->loaded.error="Choose a newer extension version";
  }
  return result;
}

std::unique_ptr<LocalInstall> CommitInstall(std::unique_ptr<LocalInstall> job,base::FilePath profile) {
  if(!job->package || !job->loaded.extension || !VerifyLocalExtensionPackage(*job->package)) {
    job->loaded={nullptr,"Prepared extension package changed",{}};return job;
  }
  if(job->previous) {
    job->rollback=ReadPackage(job->previous->path(),job->previous->id(),
        ManagedPath(profile,job->previous->id(),job->previous->path()));
    if(!job->rollback.extension){job->loaded={nullptr,"Previous extension cannot be restored",{}};return job;}
  }
  const auto id=job->loaded.extension->id();
  const auto parent=profile.AppendASCII("ManagedExtensions").AppendASCII(id);
  const auto target=parent.AppendASCII(base::Uuid::GenerateRandomV4().AsLowercaseString());
  const auto staged=job->package->directory->GetPath();
  base::FilePath canonical;
  if(!base::CreateDirectory(parent) || base::IsLink(parent) ||
      !base::NormalizeFilePath(parent,&canonical) || canonical!=parent || !base::Move(staged,target)) {
    job->loaded={nullptr,"Cannot publish extension files",{}};return job;
  }
  job->package->directory->Take();
  if(!job->package->directory->Set(target)) {
    job->loaded={nullptr,"Cannot retain extension file ownership",{}};return job;
  }
  job->loaded=ReadPackage(target.AppendASCII("content"),id,true);
  return job;
}

class PenExtensionSystem final : public ext::ExtensionSystem,
                                 public ext::ExtensionRegistrar::Delegate {
 public:
  explicit PenExtensionSystem(content::BrowserContext* context) : context_(context) {
    // Eager keyed services (notably StorageFrontend) request these before
    // InitForRegularProfile. Match upstream's separate InitPrefs phase.
    stores_ = context_->IsOffTheRecord() ? CreateEphemeralExtensionStoreFactory() :
        base::MakeRefCounted<value_store::ValueStoreFactoryImpl>(context_->GetPath());
    state_ = std::make_unique<ext::StateStore>(context_, stores_, ext::StateStore::BackendType::STATE, true);
    rules_ = std::make_unique<ext::StateStore>(context_, stores_, ext::StateStore::BackendType::RULES, false);
    scripts_ = std::make_unique<ext::StateStore>(context_, stores_, ext::StateStore::BackendType::SCRIPTS, false);
    quota_ = std::make_unique<ext::QuotaService>();
  }
  ~PenExtensionSystem() override = default;
  void InitForRegularProfile(bool enabled) override {
    CHECK(!initialized_);
    initialized_ = true;
    enabled_ = enabled;
    workers_ = std::make_unique<ext::ServiceWorkerManager>(context_);
    user_scripts_ = std::make_unique<ext::UserScriptManager>(context_);
    ext::ExtensionRegistrar::Get(context_)->Init(this, enabled,
        base::CommandLine::ForCurrentProcess(), context_->GetPath().AppendASCII("Extensions"),
        context_->GetPath().AppendASCII("Unpacked Extensions"));
  }
  void FinishStartup() { if (!ready_.is_signaled()) ready_.Signal(); }
  bool enabled() const { return enabled_; }
  void Shutdown() override {
    if (stopped_) return;
    stopped_ = true;
    weak_factory_.InvalidateWeakPtrs();
    if (initialized_) ext::ExtensionRegistrar::Get(context_)->Shutdown();
  }
  ext::ExtensionService* extension_service() override { return nullptr; }
  ext::ManagementPolicy* management_policy() override { return &policy_; }
  ext::ServiceWorkerManager* service_worker_manager() override { return workers_.get(); }
  ext::UserScriptManager* user_script_manager() override { return user_scripts_.get(); }
  ext::StateStore* state_store() override { return state_.get(); }
  ext::StateStore* rules_store() override { return rules_.get(); }
  ext::StateStore* dynamic_user_scripts_store() override { return scripts_.get(); }
  scoped_refptr<value_store::ValueStoreFactory> store_factory() override { return stores_; }
  ext::QuotaService* quota_service() override { return quota_.get(); }
  ext::AppSorting* app_sorting() override { return &sorting_; }
  const base::OneShotEvent& ready() const override { return ready_; }
  bool is_ready() const override { return ready_.is_signaled() && !stopped_; }
  ext::ContentVerifier* content_verifier() override { return nullptr; }
  void InstallUpdate(const ext::ExtensionId&, const std::string&, const base::FilePath&,
      bool, InstallUpdateCallback callback) override {
    std::move(callback).Run(ext::CrxInstallError(ext::CrxInstallErrorType::DECLINED,
        ext::CrxInstallErrorDetail::INSTALL_NOT_ENABLED));
  }
  void PerformActionBasedOnOmahaAttributes(const ext::ExtensionId&, const base::DictValue&) override {}
  void PreAddExtension(const ext::Extension* extension, const ext::Extension*) override {
    if (context_->IsOffTheRecord() && ext::util::CanBeIncognitoEnabled(extension))
      ext::ExtensionPrefs::Get(context_)->SetIsIncognitoEnabled(extension->id(), true);
    ext::PermissionsUpdater(context_).InitializePermissions(extension);
  }
  void OnAddNewOrUpdatedExtension(const ext::Extension*) override {}
  void PostActivateExtension(scoped_refptr<const ext::Extension>) override {}
  void PostDeactivateExtension(scoped_refptr<const ext::Extension>) override {}
  void PreUninstallExtension(scoped_refptr<const ext::Extension>) override {}
  void PostUninstallExtension(scoped_refptr<const ext::Extension> extension, base::OnceClosure done) override {
    auto barrier=base::BarrierClosure(2,std::move(done));
    ext::StorageFrontend::Get(context_)->DeleteStorageSoon(extension->id(),base::BindOnce(barrier));
    context_->GetDefaultStoragePartition()->ClearDataForOrigin(
        content::StoragePartition::REMOVE_DATA_MASK_ALL,extension->url(),base::BindOnce(barrier));
  }
  void LoadExtensionForReload(const ext::ExtensionId& id, const base::FilePath& path) override {
    const auto sequence = ++reload_sequence_[id];
    ext::GetExtensionFileTaskRunner()->PostTaskAndReplyWithResult(FROM_HERE,
        base::BindOnce(&ReadPackage, path, id,ManagedPath(context_->GetPath(),id,path),true),
        base::BindOnce(&PenExtensionSystem::Reloaded, weak_factory_.GetWeakPtr(), id, sequence));
  }
  void LoadExtensionForReloadWithQuietFailure(const ext::ExtensionId& id, const base::FilePath& path) override {
    LoadExtensionForReload(id, path);
  }
  void ShowExtensionDisabledError(const ext::Extension*, bool) override {
    LOG(WARNING) << "Pen extension disabled: permission or policy change";
  }
  bool CanEnableExtension(const ext::Extension* extension) override {
    return enabled_ && !stopped_ && extension->manifest_version() == 3 &&
        (!context_->IsOffTheRecord() || ext::util::CanBeIncognitoEnabled(extension));
  }
  bool CanDisableExtension(const ext::Extension*) override { return !stopped_; }
  void GrantActivePermissions(const ext::Extension* extension) override {
    ext::PermissionsUpdater(context_).GrantActivePermissions(extension);
  }
  base::flat_set<int> GetDisableReasonsOnInstalled(const ext::Extension* extension, int) override {
    base::flat_set<int> reasons;
    for (auto reason : ext::ExtensionPrefs::Get(context_)->GetDisableReasons(extension->id()))
      if (reason != ext::disable_reason::DISABLE_RELOAD) reasons.insert(static_cast<int>(reason));
    return reasons;
  }
  void UpdateExternalExtensionAlert() override {}
  void OnExtensionInstalled(const ext::Extension* extension, const syncer::StringOrdinal& ordinal,
      int flags, base::DictValue rules) override {
    ext::ExtensionRegistrar::Get(context_)->AddNewOrUpdatedExtension(
        extension, flags, ordinal, {}, std::move(rules));
  }
 private:
  void Reloaded(const std::string& id, uint64_t sequence, LoadedPackage loaded) {
    if (stopped_ || reload_sequence_[id] != sequence) return;
    if (!ext::ExtensionPrefs::Get(context_)->HasDisableReason(id, ext::disable_reason::DISABLE_RELOAD)) return;
    if (!loaded.extension) { LOG(ERROR) << "Pen extension reload failed validation"; return; }
    ext::ExtensionRegistrar::Get(context_)->OnExtensionInstalled(loaded.extension.get(),
        syncer::StringOrdinal(), ext::kInstallFlagInstallImmediately, std::move(loaded.rules));
  }
  raw_ptr<content::BrowserContext> context_;
  bool initialized_ = false, enabled_ = false, stopped_ = false;
  base::OneShotEvent ready_;
  ext::ManagementPolicy policy_;
  ext::NullAppSorting sorting_;
  std::map<std::string, uint64_t> reload_sequence_;
  scoped_refptr<value_store::ValueStoreFactory> stores_;
  std::unique_ptr<ext::StateStore> state_, rules_, scripts_;
  std::unique_ptr<ext::QuotaService> quota_;
  std::unique_ptr<ext::ServiceWorkerManager> workers_;
  std::unique_ptr<ext::UserScriptManager> user_scripts_;
  base::WeakPtrFactory<PenExtensionSystem> weak_factory_{this};
};

class SystemFactory final : public ext::ExtensionSystemProvider {
 public:
  SystemFactory() : ExtensionSystemProvider("PenExtensionSystem", BrowserContextDependencyManager::GetInstance()) {
    DependsOn(ext::ExtensionPrefsFactory::GetInstance());
    DependsOn(ext::ExtensionRegistryFactory::GetInstance());
    DependsOn(ext::ExtensionRegistrarFactory::GetInstance());
    DependsOn(ext::ProcessManagerFactory::GetInstance());
    DependsOn(ext::RendererStartupHelperFactory::GetInstance());
  }
  ext::ExtensionSystem* GetForBrowserContext(content::BrowserContext* context) override {
    return static_cast<PenExtensionSystem*>(GetServiceForBrowserContext(context, true));
  }
 private:
  std::unique_ptr<KeyedService> BuildServiceInstanceForBrowserContext(content::BrowserContext* context) const override {
    return std::make_unique<PenExtensionSystem>(context);
  }
  content::BrowserContext* GetBrowserContextToUse(content::BrowserContext* context) const override {
    return ext::ExtensionsBrowserClient::Get()->IsValidContext(context) ? context : nullptr;
  }
};

NativeResult Failure(NativeStatus status, std::string message = {}) {
  NativeResult result; result.status = status; result.message = std::move(message); return result;
}
pen::extensions::ExtensionInfo Describe(const ext::Extension& extension, ext::ExtensionRegistry* registry) {
  pen::extensions::ExtensionInfo result;
  result.id = extension.id(); result.name = extension.name();
  result.version = extension.version().GetString(); result.description = extension.description();
  result.unpacked_path = extension.path().value();
  result.loaded = registry->GetInstalledExtension(extension.id()) != nullptr;
  result.enabled = registry->enabled_extensions().Contains(extension.id());
  result.has_action = ext::ActionInfo::GetExtensionActionInfo(&extension) != nullptr;
  result.has_options = ext::OptionsPageInfo::HasOptionsPage(&extension);
  ext::ExtensionPrefs::Get(registry->browser_context())->ReadPrefAsString(extension.id(),"pen_store_source",&result.store_source);
  return result;
}
pen::extensions::Permissions DescribePermissions(const ext::PermissionSet& permissions) {
  pen::extensions::Permissions result;
  const auto apis = permissions.GetAPIsAsStrings();
  result.api_permissions.assign(apis.begin(), apis.end());
  for (const auto& pattern : permissions.effective_hosts()) result.host_permissions.push_back(pattern.GetAsString());
  return result;
}
pen::extensions::Permissions DescribePermissions(const ext::Extension& extension) {
  return DescribePermissions(extension.permissions_data()->active_permissions());
}
std::unique_ptr<ext::PermissionSet> ParsePermissions(const pen::extensions::Permissions& requested) {
  base::ListValue names;
  for (const auto& name : requested.api_permissions) names.Append(name);
  ext::APIPermissionSet apis;
  std::u16string error;
  std::vector<std::string> unhandled;
  if (!ext::APIPermissionSet::ParseFromJSON(names, ext::APIPermissionSet::kDisallowInternalPermissions,
      &apis, &error, &unhandled) || !unhandled.empty()) return nullptr;
  ext::URLPatternSet hosts;
  for (const auto& value : requested.host_permissions) {
    URLPattern pattern(URLPattern::SCHEME_HTTP | URLPattern::SCHEME_HTTPS);
    if (pattern.Parse(value) != URLPattern::ParseResult::kSuccess) return nullptr;
    hosts.AddPattern(pattern);
  }
  return std::make_unique<ext::PermissionSet>(std::move(apis), ext::ManifestPermissionSet(),
      std::move(hosts), ext::URLPatternSet());
}

class NativeRuntime final : public pen::extensions::ExtensionsRuntime {
 public:
  explicit NativeRuntime(content::BrowserContext* context) : context_(context) {}
  ~NativeRuntime() override = default;
  pen::extensions::Capabilities capabilities() const override {
    pen::extensions::Capabilities result;
    auto* system = static_cast<PenExtensionSystem*>(ext::ExtensionSystem::Get(context_));
    result.runtime = system->is_ready() && system->enabled();
    if (!result.runtime) return result;
    result.content_scripts = result.service_worker = result.messaging = result.storage = true;
    result.scripting = result.action = result.options = true;
    result.dnr = extensions_content::IsDeclarativeNetRequestReady(context_);
    using Op = pen::extensions::Operation;
    result.operations = {Op::kList, Op::kGetInfo, Op::kLoadUnpacked, Op::kEnable,
        Op::kDisable, Op::kUnload, Op::kReload, Op::kGetPermissions,
        Op::kGrantPermissions, Op::kRevokePermissions, Op::kInvokeAction, Op::kOpenOptions,
        Op::kPrepareInstall,Op::kCommitInstall,Op::kCancelInstall,Op::kUninstall};
    return result;
  }
  void Execute(const pen::extensions::Context&, const pen::extensions::Request& request,
      pen::extensions::Callback callback) override {
    using Op = pen::extensions::Operation;
    if (!context_) { callback(Failure(NativeStatus::kCancelled)); return; }
    const bool read_only = request.operation == Op::kList || request.operation == Op::kGetInfo ||
        request.operation == Op::kGetPermissions;
    if (!read_only && !pending_.empty()) { callback(Failure(NativeStatus::kBusy)); return; }
    auto* registry = ext::ExtensionRegistry::Get(context_);
    if(request.operation==Op::kPrepareInstall) {
      scoped_refptr<const ext::Extension> previous;
      if(!request.extension_id.empty()) {
        previous=registry->GetInstalledExtension(request.extension_id);
        if(!previous){callback(Failure(NativeStatus::kNotFound));return;}
      }
      if(request.store_package) {
        const auto& expected=*request.store_package;
        std::string bound;
        if(pen::catalog::SourceRoot(expected.source).spec()!=expected.source || !pen::catalog::Version(expected.version)) {
          callback(Failure(NativeStatus::kInvalidRequest,"Invalid store source"));return;
        }
        const auto* installed=registry->GetInstalledExtension(expected.id);
        if(installed && (!previous || previous.get()!=installed ||
            !ext::ExtensionPrefs::Get(context_)->ReadPrefAsString(expected.id,"pen_store_source",&bound) || bound!=expected.source)) {
          callback(Failure(NativeStatus::kPermissionDenied,"Extension belongs to another source"));return;
        }
      }
      prepared_.clear();
      pending_.emplace(request.request_id,std::move(callback));
      const bool posted=ext::GetExtensionFileTaskRunner()->PostTaskAndReplyWithResult(FROM_HERE,
          base::BindOnce(&PrepareInstall,base::FilePath(request.unpacked_path),context_->GetPath(),std::move(previous),request.store_package),
          base::BindOnce(&NativeRuntime::Prepared,weak_factory_.GetWeakPtr(),request.request_id));
      if(!posted)FileTaskRejected(request.request_id);
      return;
    }
    if(request.operation==Op::kCommitInstall || request.operation==Op::kCancelInstall) {
      auto found=prepared_.find(request.install_token);
      if(found==prepared_.end() || !found->second->loaded.extension ||
          found->second->loaded.extension->id()!=request.extension_id) {
        callback(Failure(NativeStatus::kInvalidRequest,"Installation expired"));return;
      }
      auto job=std::move(found->second);prepared_.erase(found);
      if(request.operation==Op::kCancelInstall) {
        NativeResult result;result.status=NativeStatus::kOk;callback(std::move(result));return;
      }
      if(registry->GetInstalledExtension(request.extension_id)!=job->previous.get()) {
        callback(Failure(NativeStatus::kCancelled,"Extension registration changed"));return;
      }
      pending_.emplace(request.request_id,std::move(callback));
      const bool posted=ext::GetExtensionFileTaskRunner()->PostTaskAndReplyWithResult(FROM_HERE,
          base::BindOnce(&CommitInstall,std::move(job),context_->GetPath()),
          base::BindOnce(&NativeRuntime::Committed,weak_factory_.GetWeakPtr(),request.request_id));
      if(!posted)FileTaskRejected(request.request_id);
      return;
    }
    if (request.operation == Op::kLoadUnpacked || request.operation == Op::kReload) {
      base::FilePath path(request.unpacked_path);
      if (request.operation == Op::kReload) {
        const auto* previous = registry->GetInstalledExtension(request.extension_id);
        if (!previous) { callback(Failure(NativeStatus::kNotFound)); return; }
        path = previous->path();
        reload_targets_.emplace(request.request_id, previous);
      }
      pending_.emplace(request.request_id, std::move(callback));
      ext::GetExtensionFileTaskRunner()->PostTaskAndReplyWithResult(FROM_HERE,
          base::BindOnce(&ReadPackage, path, request.extension_id,
              ManagedPath(context_->GetPath(),request.extension_id,path),true),
          base::BindOnce(&NativeRuntime::Loaded, weak_factory_.GetWeakPtr(), request.request_id));
      return;
    }
    NativeResult result; result.status = NativeStatus::kOk;
    if (request.operation == Op::kList) {
      for (const auto& extension : registry->GenerateInstalledExtensionsSet())
        result.extensions.push_back(Describe(*extension, registry));
      callback(std::move(result)); return;
    }
    scoped_refptr<const ext::Extension> extension = registry->GetInstalledExtension(request.extension_id);
    if (!extension) { callback(Failure(NativeStatus::kNotFound)); return; }
    auto* registrar = ext::ExtensionRegistrar::Get(context_);
    switch (request.operation) {
      case Op::kUninstall: {
        auto info=Describe(*extension,registry);info.loaded=info.enabled=false;
        pending_.emplace(request.request_id,std::move(callback));
        const auto owned=ManagedPath(context_->GetPath(),extension->id(),extension->path()) ?
            extension->path().DirName().DirName():base::FilePath();
        std::u16string error;
        const bool accepted=registrar->UninstallExtension(extension->id(),ext::UNINSTALL_REASON_USER_INITIATED,&error,
            base::BindOnce(&NativeRuntime::Uninstalled,weak_factory_.GetWeakPtr(),request.request_id,std::move(info),owned));
        if(!accepted) {
          auto found=pending_.find(request.request_id);
          if(found!=pending_.end()) {
            auto done=std::move(found->second);pending_.erase(found);
            done(Failure(NativeStatus::kPermissionDenied,base::UTF16ToUTF8(error)));
          }
        }
        return;
      }
      case Op::kEnable:
        registrar->EnableExtension(extension->id());
        if (!registry->enabled_extensions().Contains(extension->id())) {
          callback(Failure(NativeStatus::kPermissionDenied)); return;
        }
        result.info = Describe(*extension, registry); break;
      case Op::kDisable:
        registrar->DisableExtension(extension->id(), {ext::disable_reason::DISABLE_USER_ACTION});
        result.info = Describe(*extension, registry); break;
      case Op::kUnload:
        registrar->RemoveExtension(extension->id(), ext::UnloadedExtensionReason::UNINSTALL);
        ext::ExtensionPrefs::Get(context_)->DeleteExtensionPrefs(extension->id());
        result.info = Describe(*extension, registry); break;
      case Op::kGetInfo: result.info = Describe(*extension, registry); break;
      case Op::kGetPermissions: result.permissions = DescribePermissions(*extension); break;
      case Op::kOpenOptions: {
        if (!registry->enabled_extensions().Contains(extension->id()) ||
            !ext::OptionsPageInfo::HasOptionsPage(extension.get()) ||
            !OpenExtensionBrowserURL(context_, ext::OptionsPageInfo::GetOptionsPage(extension.get()))) {
          callback(Failure(NativeStatus::kBackendFailure, "Options page unavailable")); return;
        }
        break;
      }
      case Op::kInvokeAction: {
        if (!registry->enabled_extensions().Contains(extension->id())) {
          callback(Failure(NativeStatus::kPermissionDenied)); return;
        }
        content::WebContents* tab = GetActiveExtensionTab(context_);
        if (request.tab_id) {
          if (*request.tab_id > std::numeric_limits<int>::max() ||
              !ext::ExtensionsBrowserClient::Get()->IsValidTabId(context_, static_cast<int>(*request.tab_id), false, &tab)) {
            callback(Failure(NativeStatus::kNotFound)); return;
          }
        }
        auto* action = ext::ExtensionActionManager::Get(context_)->GetExtensionAction(*extension);
        if (!tab || !action) { callback(Failure(NativeStatus::kNotFound)); return; }
        int tab_id = -1, window_id = -1;
        ext::ExtensionsBrowserClient::Get()->GetTabAndWindowIdForWebContents(tab, &tab_id, &window_id);
        if (tab_id < 0 || !action->GetIsVisible(tab_id)) {
          callback(Failure(NativeStatus::kPermissionDenied)); return;
        }
        if (auto* granter = ext::ActiveTabPermissionGranter::FromWebContents(tab)) granter->GrantIfRequested(extension.get());
        const auto popup = action->GetPopupUrl(tab_id);
        if (!popup.is_empty()) {
          if (!OpenExtensionBrowserURL(context_, popup)) {
            callback(Failure(NativeStatus::kBackendFailure)); return;
          }
        } else {
          base::DictValue argument;
          argument.Set("id", tab_id); argument.Set("windowId", window_id); argument.Set("active", true);
          argument.Set("incognito", context_->IsOffTheRecord());
          if (extension->permissions_data()->HasAPIPermissionForTab(tab_id, ext::mojom::APIPermissionID::kTab)) {
            argument.Set("url", tab->GetLastCommittedURL().spec());
            argument.Set("title", base::UTF16ToUTF8(tab->GetTitle()));
          }
          base::ListValue arguments; arguments.Append(std::move(argument));
          auto event = std::make_unique<ext::Event>(ext::events::ACTION_ON_CLICKED,
              "action.onClicked", std::move(arguments), context_);
          event->user_gesture = ext::EventRouter::UserGestureState::kEnabled;
          ext::EventRouter::Get(context_)->DispatchEventToExtension(extension->id(), std::move(event));
        }
        break;
      }
      case Op::kGrantPermissions: case Op::kRevokePermissions: {
        auto permissions = ParsePermissions(request.permissions);
        if (!permissions || !ext::PermissionsParser::GetOptionalPermissions(extension.get()).Contains(*permissions)) {
          callback(Failure(NativeStatus::kPermissionDenied, "Permissions must be declared optional")); return;
        }
        pending_.emplace(request.request_id, std::move(callback));
        auto done = base::BindOnce(&NativeRuntime::PermissionsChanged, weak_factory_.GetWeakPtr(),
            request.request_id, extension);
        if (request.operation == Op::kGrantPermissions)
          ext::PermissionsUpdater(context_).GrantOptionalPermissions(*extension, *permissions, std::move(done));
        else ext::PermissionsUpdater(context_).RevokeOptionalPermissions(*extension, *permissions,
            ext::PermissionsUpdater::RemoveType::kHard, std::move(done));
        return;
      }
      default: callback(Failure(NativeStatus::kUnsupportedOperation)); return;
    }
    callback(std::move(result));
  }
  void Cancel(uint64_t id) override { pending_.erase(id); reload_targets_.erase(id); }
  void Shutdown() override {
    weak_factory_.InvalidateWeakPtrs(); pending_.clear(); reload_targets_.clear(); prepared_.clear(); context_ = nullptr;
  }
 private:
  void FileTaskRejected(uint64_t request) {
    const auto found=pending_.find(request);if(found==pending_.end())return;
    auto done=std::move(found->second);pending_.erase(found);
    done(Failure(NativeStatus::kBackendFailure,"Extension file worker unavailable"));
  }
  void Uninstalled(uint64_t request,pen::extensions::ExtensionInfo info,base::FilePath owned) {
    ext::GetExtensionFileTaskRunner()->PostTaskAndReplyWithResult(FROM_HERE,
        base::BindOnce([](base::FilePath path) {
          if(path.empty() || !base::PathExists(path))return true;
          base::FilePath canonical;
          return !base::IsLink(path) && base::NormalizeFilePath(path,&canonical) && canonical==path &&
              base::DeletePathRecursively(path);
        },std::move(owned)),
        base::BindOnce(&NativeRuntime::UninstallFinished,weak_factory_.GetWeakPtr(),request,std::move(info)));
  }
  void UninstallFinished(uint64_t request,pen::extensions::ExtensionInfo info,bool removed) {
    const auto found=pending_.find(request);if(found==pending_.end() || !context_)return;
    auto done=std::move(found->second);pending_.erase(found);
    if(!removed){done(Failure(NativeStatus::kBackendFailure,"Extension removed; file cleanup failed"));return;}
    NativeResult result;result.status=NativeStatus::kOk;result.info=std::move(info);done(std::move(result));
  }
  void Prepared(uint64_t request,std::unique_ptr<LocalInstall> job) {
    auto found=pending_.find(request);if(found==pending_.end() || !context_)return;
    auto done=std::move(found->second);pending_.erase(found);
    if(!job->loaded.extension){done(Failure(NativeStatus::kInvalidRequest,std::move(job->loaded.error)));return;}
    if(context_->IsOffTheRecord() && !ext::util::CanBeIncognitoEnabled(job->loaded.extension.get())) {
      done(Failure(NativeStatus::kPermissionDenied,"Extension disallows Guest execution"));return;
    }
    auto* registry=ext::ExtensionRegistry::Get(context_);
    if(registry->GetInstalledExtension(job->loaded.extension->id())!=job->previous.get()) {
      done(Failure(NativeStatus::kCancelled,"Extension registration changed"));return;
    }
    const auto random=base::RandBytesAsString(16);
    const auto token=base::HexEncodeLower(base::as_byte_span(random));
    NativeResult result;result.status=NativeStatus::kOk;
    result.info=Describe(*job->loaded.extension,registry);result.info->loaded=false;result.info->enabled=false;
    if(job->store)result.info->store_source=job->store->source;
    result.permissions=DescribePermissions(ext::PermissionsParser::GetRequiredPermissions(job->loaded.extension.get()));
    result.install_token=token;
    prepared_.emplace(token,std::move(job));done(std::move(result));
  }
  void Committed(uint64_t request,std::unique_ptr<LocalInstall> job) {
    auto found=pending_.find(request);if(found==pending_.end() || !context_)return;
    auto done=std::move(found->second);pending_.erase(found);
    if(!job->loaded.extension){done(Failure(NativeStatus::kBackendFailure,std::move(job->loaded.error)));return;}
    auto* registry=ext::ExtensionRegistry::Get(context_);
    const auto id=job->loaded.extension->id();
    if(registry->GetInstalledExtension(id)!=job->previous.get()) {
      done(Failure(NativeStatus::kCancelled,"Extension registration changed"));return;
    }
    auto* registrar=ext::ExtensionRegistrar::Get(context_);
    registrar->OnExtensionInstalled(job->loaded.extension.get(),syncer::StringOrdinal(),
        ext::kInstallFlagInstallImmediately,std::move(job->loaded.rules));
    const auto* actual=registry->GetInstalledExtension(id);
    if(actual!=job->loaded.extension.get()) {
      if(job->rollback.extension)registrar->OnExtensionInstalled(job->rollback.extension.get(),syncer::StringOrdinal(),
          ext::kInstallFlagInstallImmediately,std::move(job->rollback.rules));
      done(Failure(NativeStatus::kBackendFailure,"Extension activation failed"));return;
    }
    job->package->directory->Take();
    if(job->store)ext::ExtensionPrefs::Get(context_)->UpdateExtensionPref(id,"pen_store_source",base::Value(job->store->source));
    NativeResult result;result.status=NativeStatus::kOk;result.info=Describe(*actual,registry);done(std::move(result));
  }
  void PermissionsChanged(uint64_t id, scoped_refptr<const ext::Extension> extension) {
    const auto found = pending_.find(id);
    if (found == pending_.end() || !context_) return;
    auto callback = std::move(found->second); pending_.erase(found);
    auto* registry = ext::ExtensionRegistry::Get(context_);
    if (registry->GetInstalledExtension(extension->id()) != extension.get()) {
      callback(Failure(NativeStatus::kCancelled)); return;
    }
    NativeResult result; result.status = NativeStatus::kOk;
    result.permissions = DescribePermissions(*extension);
    callback(std::move(result));
  }
  void Loaded(uint64_t id, LoadedPackage loaded) {
    const auto found = pending_.find(id);
    if (found == pending_.end() || !context_) return;
    auto callback = std::move(found->second); pending_.erase(found);
    scoped_refptr<const ext::Extension> previous;
    const auto reload = reload_targets_.find(id);
    if (reload != reload_targets_.end()) {
      previous = std::move(reload->second);
      reload_targets_.erase(reload);
    }
    if (!loaded.extension) { callback(Failure(NativeStatus::kInvalidRequest, std::move(loaded.error))); return; }
    if (context_->IsOffTheRecord() && !ext::util::CanBeIncognitoEnabled(loaded.extension.get())) {
      callback(Failure(NativeStatus::kPermissionDenied, "Extension disallows Guest execution")); return;
    }
    auto* registry = ext::ExtensionRegistry::Get(context_);
    const auto* current = registry->GetInstalledExtension(loaded.extension->id());
    // A native load cannot overwrite another registration; a delayed reload
    // cannot resurrect a removed/replaced extension after runtime.reload().
    if (previous ? current != previous.get() : current != nullptr) {
      callback(Failure(NativeStatus::kCancelled, "Extension registration changed")); return;
    }
    auto* registrar = ext::ExtensionRegistrar::Get(context_);
    registrar->OnExtensionInstalled(loaded.extension.get(), syncer::StringOrdinal(),
        ext::kInstallFlagInstallImmediately, std::move(loaded.rules));
    const auto* actual = registry->GetInstalledExtension(loaded.extension->id());
    if (!actual) { callback(Failure(NativeStatus::kBackendFailure, "Extension activation failed")); return; }
    NativeResult result; result.status = NativeStatus::kOk; result.info = Describe(*actual, registry);
    callback(std::move(result));
  }
  raw_ptr<content::BrowserContext> context_;
  std::map<uint64_t, pen::extensions::Callback> pending_;
  std::map<uint64_t, scoped_refptr<const ext::Extension>> reload_targets_;
  std::map<std::string,std::unique_ptr<LocalInstall>> prepared_;
  base::WeakPtrFactory<NativeRuntime> weak_factory_{this};
};
}  // namespace

::extensions::ExtensionSystemProvider* GetExtensionSystemFactory() {
  static base::NoDestructor<SystemFactory> factory;
  return factory.get();
}

void RetireGuestDirectory(std::unique_ptr<GuestDirectory> directory) {
  if (!directory) return;
  base::RunLoop drained(base::RunLoop::Type::kNestableTasksAllowed);
  auto runner = ::extensions::GetExtensionFileTaskRunner();
  if (runner->PostTaskAndReply(FROM_HERE, base::DoNothing(), drained.QuitClosure())) {
    drained.Run();
    // The DNR file helper has been destroyed on this same sequence, so an
    // outstanding JSON/reindex callback cannot recreate a removed Guest tree.
    return;
  }
  // ThreadPool shutdown rejects new work. Do not race a still-running file
  // task by deleting its directory on UI; retain this final RAM-only context
  // for process teardown. It is never reopened by a later Guest session.
  static base::NoDestructor<std::vector<std::unique_ptr<GuestDirectory>>> shutdown_directories;
  shutdown_directories->push_back(std::move(directory));
  LOG(ERROR) << "Pen Guest cleanup deferred: extension file runner shutting down";
}

class ExtensionContextServices::Impl {
 public:
  explicit Impl(content::BrowserContext* context) : context_(context) {}
  ~Impl() { Shutdown(); }
  void Initialize(base::OnceCallback<void(bool)> done) {
    CHECK(!prefs_);
    RegisterExtensionBrowserContext(context_);
    registered_ = true;
    GetExtensionSystemFactory();
    ::extensions::EnsureBrowserContextKeyedServiceFactoriesBuilt();
    auto registry = base::MakeRefCounted<user_prefs::PrefRegistrySyncable>();
    ::extensions::ExtensionPrefs::RegisterProfilePrefs(registry.get());
    ::extensions::PermissionsManager::RegisterProfilePrefs(registry.get());
    ::extensions::RuntimeAPI::RegisterPrefs(registry.get());
    ::extensions::AudioAPI::RegisterUserPrefs(registry.get());
    custom_handlers::ProtocolHandlerRegistry::RegisterProfilePrefs(registry.get());
    auto* manager = BrowserContextDependencyManager::GetInstance();
    manager->RegisterProfilePrefsForServices(registry.get());
    PrefServiceFactory factory;
    if (context_->IsOffTheRecord()) factory.set_user_prefs(base::MakeRefCounted<InMemoryPrefStore>());
    else {
      io_ = base::ThreadPool::CreateSequencedTaskRunner({base::MayBlock(),
          base::TaskPriority::USER_VISIBLE, base::TaskShutdownBehavior::BLOCK_SHUTDOWN});
      factory.SetUserPrefsFile(context_->GetPath().AppendASCII("Extension Preferences"), io_.get());
    }
    factory.set_async(true);
    prefs_ = factory.Create(registry);
    user_prefs::UserPrefs::Set(context_, prefs_.get());
    if (prefs_->GetInitializationStatus() == PrefService::INITIALIZATION_STATUS_WAITING) {
      prefs_->AddPrefInitObserver(base::BindOnce(&Impl::PrefsReady, weak_factory_.GetWeakPtr(), std::move(done)));
    } else PrefsReady(std::move(done), user_prefs::UserPrefs::ArePrefsLoaded(context_));
  }
  void PrefsReady(base::OnceCallback<void(bool)> done, bool success) {
    if (!success || stopped_) { std::move(done).Run(false); return; }
    InitializeExtensionProtocolRegistry(context_, prefs_.get());
    BrowserContextDependencyManager::GetInstance()->CreateBrowserContextServices(context_);
    created_ = true;
    auto* system = static_cast<PenExtensionSystem*>(::extensions::ExtensionSystem::Get(context_));
    system->InitForRegularProfile(!base::CommandLine::ForCurrentProcess()->HasSwitch("disable-extensions"));
    std::vector<std::pair<base::FilePath, std::string>> paths;
    std::vector<base::FilePath> registered;
    if (!context_->IsOffTheRecord()) {
      for (const auto& info : ::extensions::ExtensionPrefs::Get(context_)->GetInstalledExtensionsInfo()) {
        registered.push_back(info.extension_path);
        if (system->enabled() && (info.extension_location == ::extensions::mojom::ManifestLocation::kUnpacked ||
            (info.extension_location == ::extensions::mojom::ManifestLocation::kInternal &&
             ManagedPath(context_->GetPath(),info.extension_id,info.extension_path))))
          paths.emplace_back(info.extension_path, info.extension_id);
      }
    }
    if (system->enabled()) for (const auto& path : base::SplitString(
        base::CommandLine::ForCurrentProcess()->GetSwitchValueASCII("load-extension"), ",",
        base::TRIM_WHITESPACE, base::SPLIT_WANT_NONEMPTY)) paths.emplace_back(base::FilePath(path), std::string());
    ext::GetExtensionFileTaskRunner()->PostTaskAndReplyWithResult(FROM_HERE, base::BindOnce(
        [](base::FilePath profile,std::vector<base::FilePath> registered,
            std::vector<std::pair<base::FilePath, std::string>> paths) {
          std::vector<LoadedPackage> packages;
          if(!CleanupLocalExtensionPackages(profile,registered))
            LOG(WARNING)<<"Pen extension retired-file cleanup incomplete";
          for (const auto& path : paths) packages.push_back(ReadPackage(path.first,path.second,
              ManagedPath(profile,path.second,path.first)));
          return packages;
        },context_->GetPath(),std::move(registered),std::move(paths)), base::BindOnce(&Impl::Restore, weak_factory_.GetWeakPtr(), std::move(done)));
  }
  void Restore(base::OnceCallback<void(bool)> done, std::vector<LoadedPackage> packages) {
    if (stopped_) { std::move(done).Run(false); return; }
    auto* registrar = ::extensions::ExtensionRegistrar::Get(context_);
    auto* preferences = ::extensions::ExtensionPrefs::Get(context_);
    for (auto& package : packages) {
      if (!package.extension) { LOG(ERROR) << "Pen extension restore failed validation; registration preserved"; continue; }
      if (context_->IsOffTheRecord() && !::extensions::util::CanBeIncognitoEnabled(package.extension.get())) {
        LOG(WARNING) << "Pen extension disallows Guest execution"; continue;
      }
      if (preferences->GetInstalledExtensionInfo(package.extension->id())) {
        preferences->UpdateExtensionPref(package.extension->id(),
            ext::ExtensionPrefs::kDNRStaticRulesetPref, base::Value(std::move(package.rules)));
        registrar->AddExtension(std::move(package.extension));
      } else registrar->OnExtensionInstalled(package.extension.get(), syncer::StringOrdinal(),
          ext::kInstallFlagInstallImmediately, std::move(package.rules));
    }
    static_cast<PenExtensionSystem*>(::extensions::ExtensionSystem::Get(context_))->FinishStartup();
    std::move(done).Run(true);
  }
  void Shutdown() {
    if (stopped_) return;
    stopped_ = true;
    weak_factory_.InvalidateWeakPtrs();
    if (created_) BrowserContextDependencyManager::GetInstance()->DestroyBrowserContextServices(context_);
    if (prefs_) prefs_->CommitPendingWrite();
    if (registered_) UnregisterExtensionBrowserContext(context_);
  }
  raw_ptr<content::BrowserContext> context_;
  std::unique_ptr<PrefService> prefs_;
  scoped_refptr<base::SequencedTaskRunner> io_;
  bool registered_ = false, created_ = false, stopped_ = false;
  base::WeakPtrFactory<Impl> weak_factory_{this};
};

ExtensionContextServices::ExtensionContextServices(content::BrowserContext* context)
    : impl_(std::make_unique<Impl>(context)) {}
ExtensionContextServices::~ExtensionContextServices() = default;
void ExtensionContextServices::Initialize(base::OnceCallback<void(bool)> done) { impl_->Initialize(std::move(done)); }
std::unique_ptr<extensions::ExtensionsRuntime> ExtensionContextServices::CreateRuntime() {
  if (!impl_->created_ || impl_->stopped_) return nullptr;
  return std::make_unique<NativeRuntime>(impl_->context_);
}
PrefService* ExtensionContextServices::prefs() { return impl_->prefs_.get(); }
void ExtensionContextServices::Shutdown() { impl_->Shutdown(); }
}  // namespace pen
