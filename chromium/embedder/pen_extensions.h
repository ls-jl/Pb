// Copyright (c) 2026 ls-jl.
// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
//
// 本文件是 Pb 项目的一部分。
// 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
//
// This file is part of Pb.
// Choose GNU AGPL version 3 only, or separate written authorization
// from the applicable rightsholder(s), limited to the rights expressly granted.
//
// 第三方材料仍适用其原有许可。
// Third-party materials remain under their respective licenses.
#ifndef PEN_BROWSER_EXTENSIONS_H_
#define PEN_BROWSER_EXTENSIONS_H_

#include <cstddef>
#include <cstdint>
#include <functional>
#include <memory>
#include <optional>
#include <set>
#include <string>
#include <vector>

namespace pen::extensions {

inline constexpr char kInstallPickerRoot[]="/userdisk/Favorite";
// Picker confinement only; package preparation separately checks the real
// canonical file tree before staging. Managed Profile storage is unaffected.
bool InstallPickerPathAllowed(const std::string& path);

enum class Operation {
  kList, kGetInfo, kLoadUnpacked, kEnable, kDisable, kUnload, kReload,
  kGetPermissions, kGrantPermissions, kRevokePermissions, kInvokeAction,
  kOpenOptions, kPrepareInstall, kCommitInstall, kCancelInstall, kUninstall
};

struct Context {
  std::string session;  // Exactly 32 lowercase hexadecimal characters.
  uint32_t generation = 0;
  std::string context_nonce;  // Fresh 32-character hex nonce per BrowserContext.
  bool guest = false;
  bool operator==(const Context& other) const;
};
using ContextToken = Context;

struct Capabilities {
  bool runtime = false;
  bool content_scripts = false;
  bool service_worker = false;
  bool messaging = false;
  bool storage = false;
  bool scripting = false;
  bool dnr = false;
  bool action = false;
  bool options = false;
  std::set<Operation> operations;
};
struct Permissions {
  std::vector<std::string> api_permissions;
  std::vector<std::string> host_permissions;
};
struct ExtensionInfo {
  std::string id;
  std::string name;
  std::string version;
  std::string description;
  std::string unpacked_path;
  // Registered with the context's manager, including its disabled set; NOT
  // executing or registered in renderers. Disable retains this registration;
  // Unload removes it. Neither operation implies deleting package files.
  bool loaded = false;
  // Execution eligibility, not proof of a live worker/renderer. Requires loaded.
  bool enabled = false;
  bool has_action = false;
  bool has_options = false;
  std::string store_source;
};
struct StorePackageIdentity {
  std::string source,id,version,sha256;
  int64_t size=0;
};
struct Request {
  uint64_t request_id = 0;  // Nonzero; accepted IDs strictly increase per service.
  ContextToken context;
  Operation operation = Operation::kList;
  std::string extension_id;  // 32 [a-p]; optional update target for PrepareInstall.
  // LoadUnpacked/PrepareInstall: absolute path, no root/dot/empty components.
  // Lexical validation is NOT filesystem canonicalization or package validation.
  std::string unpacked_path;
  // Only a prepared, context-bound token can commit a local installation.
  std::string install_token;
  std::optional<StorePackageIdentity> store_package;
  Permissions permissions;  // GrantPermissions/RevokePermissions only.
  std::optional<int64_t> tab_id;  // InvokeAction/OpenOptions only; context-local.
};
enum class Status {
  kOk, kRuntimeUnavailable, kUnsupportedOperation, kInvalidRequest,
  kContextMismatch, kDuplicateRequest, kTooManyPending, kCancelled,
  kBackendFailure, kInvalidBackendResult, kNotFound, kPermissionDenied, kBusy,
  kSuspended
};
struct Result {
  Status status = Status::kBackendFailure;  // Success must be explicit.
  std::string message;
  std::vector<ExtensionInfo> extensions;  // Successful List only.
  // Successful GetInfo/LoadUnpacked/Enable/Disable/Unload/Reload require info.
  std::optional<ExtensionInfo> info;
  // Successful Get/Grant/RevokePermissions require the resulting permissions.
  std::optional<Permissions> permissions;
  std::string install_token;
};
using Callback = std::function<void(Result)>;

// Native browser-process contract only. No renderer bindings or discovery.
// Construct/use/destroy the service and adapter, and deliver ALL completions,
// on one owning thread. Callbacks may be synchronous and reenter/destroy the
// service; callbacks/adapter methods must not throw. No extra threads are made.
// User callbacks are deferred until adapter Execute/Cancel/Shutdown calls have
// unwound. For an ASYNC completion, the adapter must not access itself or its
// BrowserContext after invoking completion: it may synchronously destroy both.
// The adapter is dedicated to this Context. It must validate/canonicalize actual
// package files, IDs, permission patterns, context-local tabs and runtime state.
// Guest must not inherit persistent registrations or write persistent state.
class ExtensionsRuntime {
 public:
  virtual ~ExtensionsRuntime();
  // Report only implemented features/operations. Snapshot taken at construction.
  virtual Capabilities capabilities() const;
  virtual void Execute(const Context&, const Request&, Callback) = 0;
  // Best-effort stop of an admitted operation, not rollback of committed work.
  // May be called reentrantly during Execute. Late completions are ignored.
  virtual void Cancel(uint64_t request_id) = 0;
  // Called once, after active adapter calls unwind. Stop owned work; late
  // callbacks are ignored. The adapter is destroyed immediately afterwards,
  // before user callbacks run. Never retain references to Execute's arguments.
  virtual void Shutdown();
};

class ExtensionService {
 public:
  static constexpr size_t kMaxPending = 16;
  static constexpr size_t kMaxListEntries = 1024;
  explicit ExtensionService(Context context,
      std::unique_ptr<ExtensionsRuntime> runtime = nullptr);
  ~ExtensionService();
  ExtensionService(const ExtensionService&) = delete;
  ExtensionService& operator=(const ExtensionService&) = delete;
  ExtensionService(ExtensionService&&) = delete;
  ExtensionService& operator=(ExtensionService&&) = delete;

  Capabilities capabilities() const;
  Context context() const;
  size_t pending_count() const;
  // Nonempty callback required. Every submitted callback is delivered exactly
  // once (possibly before Execute returns, but never during an adapter call).
  // Accepted IDs strictly increase over the lifetime;
  // completed/cancelled IDs cannot be reused, including across suspension.
  void Execute(Request request, Callback callback);
  void Cancel(uint64_t request_id);
  // Reversible restart gate. Suspending cancels pending callbacks; resuming
  // retains the runtime but never revives cancelled requests. No-op if closed.
  void SetSuspended(bool suspended);
  // Idempotent. Closes admission before cancelling outstanding requests.
  void Shutdown();

 private:
  struct State;
  std::shared_ptr<State> state_;
};

}  // namespace pen::extensions
#endif  // PEN_BROWSER_EXTENSIONS_H_
