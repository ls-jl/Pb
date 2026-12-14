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
#include "pen_extensions.h"

#include <cassert>
#include <deque>
#include <map>
#include <string_view>
#include <thread>
#include <utility>

namespace pen::extensions {
namespace {
bool Known(Operation operation) {
  switch (operation) {
    case Operation::kList: case Operation::kGetInfo:
    case Operation::kLoadUnpacked: case Operation::kEnable:
    case Operation::kDisable: case Operation::kUnload: case Operation::kReload:
    case Operation::kGetPermissions: case Operation::kGrantPermissions:
    case Operation::kRevokePermissions: case Operation::kInvokeAction:
    case Operation::kOpenOptions: case Operation::kPrepareInstall:
    case Operation::kCommitInstall: case Operation::kCancelInstall:
    case Operation::kUninstall: return true;
  }
  return false;
}
bool Known(Status status) {
  switch (status) {
    case Status::kOk: case Status::kRuntimeUnavailable:
    case Status::kUnsupportedOperation: case Status::kInvalidRequest:
    case Status::kContextMismatch: case Status::kDuplicateRequest:
    case Status::kTooManyPending: case Status::kCancelled:
    case Status::kBackendFailure: case Status::kInvalidBackendResult:
    case Status::kNotFound: case Status::kPermissionDenied:
    case Status::kBusy: case Status::kSuspended: return true;
  }
  return false;
}
bool HexNonce(const std::string& value) {
  return value.size() == 32 &&
      value.find_first_not_of("0123456789abcdef") == std::string::npos;
}
bool Text(const std::string& value, size_t maximum, bool required = false) {
  if ((required && value.empty()) || value.size() > maximum) return false;
  for (unsigned char byte : value) if (byte < 32 || byte == 127) return false;
  return true;
}
bool LocalPath(const std::string& path) {
  if (!Text(path, 4096, true) || path.front() != '/' || path.size() < 2) return false;
  std::string_view remaining(path);
  remaining.remove_prefix(1);
  while (true) {
    const auto slash = remaining.find('/');
    const auto component = remaining.substr(0, slash);
    if (component.empty() || component == "." || component == "..") return false;
    if (slash == std::string_view::npos) return true;
    remaining.remove_prefix(slash + 1);
  }
}
bool ExtensionId(const std::string& id) {
  return id.size() == 32 && id.find_first_not_of("abcdefghijklmnop") == std::string::npos;
}
bool ValidPermissions(const Permissions& permissions) {
  if (permissions.api_permissions.size() > 256 ||
      permissions.host_permissions.size() > 256) return false;
  for (const auto& name : permissions.api_permissions)
    if (!Text(name, 256, true)) return false;
  for (const auto& host : permissions.host_permissions)
    if (!Text(host, 4096, true)) return false;
  return true;
}
bool Empty(const Permissions& permissions) {
  return permissions.api_permissions.empty() && permissions.host_permissions.empty();
}
bool ValidRequest(const Request& request) {
  if (!Known(request.operation) || !request.request_id) return false;
  const bool prepare = request.operation == Operation::kPrepareInstall;
  if(request.store_package) {
    const auto& package=*request.store_package;
    if(!prepare || !Text(package.source,2048,true) ||
        !(package.source.rfind("https://",0)==0 || package.source.rfind("http://",0)==0) ||
        !ExtensionId(package.id) || !Text(package.version,64,true) || package.size<=0 || package.size>64*1024*1024 ||
        package.sha256.size()!=64 || package.sha256.find_first_not_of("0123456789abcdef")!=std::string::npos)return false;
  }
  const bool commit = request.operation == Operation::kCommitInstall || request.operation == Operation::kCancelInstall;
  const bool load = request.operation == Operation::kLoadUnpacked || prepare;
  const bool id = !load && request.operation != Operation::kList;
  if (id ? !ExtensionId(request.extension_id) : (!request.extension_id.empty() &&
      !(prepare && ExtensionId(request.extension_id)))) return false;
  if (commit ? !HexNonce(request.install_token) : !request.install_token.empty()) return false;
  if (load ? !LocalPath(request.unpacked_path) : !request.unpacked_path.empty()) return false;
  const bool permissions = request.operation == Operation::kGrantPermissions ||
      request.operation == Operation::kRevokePermissions;
  if (!ValidPermissions(request.permissions) ||
      (permissions ? Empty(request.permissions) : !Empty(request.permissions))) return false;
  const bool target = request.operation == Operation::kInvokeAction ||
      request.operation == Operation::kOpenOptions;
  return !request.tab_id || (target && *request.tab_id >= 0);
}
bool ValidInfo(const ExtensionInfo& info) {
  return ExtensionId(info.id) && Text(info.name, 1024) &&
      Text(info.version, 256) && Text(info.description, 16384) &&
      (info.unpacked_path.empty() || LocalPath(info.unpacked_path)) &&
      (!info.enabled || info.loaded) && Text(info.store_source,2048);
}
Result Error(Status status) {
  Result result;
  result.status = status;
  return result;
}
Result CheckedResult(const Request& request, Result result) {
  if (!Known(result.status)) return Error(Status::kInvalidBackendResult);
  if (result.status != Status::kOk) {
    result.extensions.clear();
    result.info.reset();
    result.permissions.reset();
    result.install_token.clear();
    if (!Text(result.message, 4096)) result.message.clear();
    return result;
  }
  bool valid = Text(result.message, 4096) &&
      (request.operation == Operation::kPrepareInstall ? HexNonce(result.install_token) : result.install_token.empty());
  switch (request.operation) {
    case Operation::kList: {
      valid &= !result.info && !result.permissions &&
          result.extensions.size() <= ExtensionService::kMaxListEntries;
      std::set<std::string> ids;
      if (valid) for (const auto& info : result.extensions)
        valid &= ValidInfo(info) && ids.insert(info.id).second;
      break;
    }
    case Operation::kGetInfo: case Operation::kLoadUnpacked:
    case Operation::kEnable: case Operation::kDisable:
    case Operation::kUnload: case Operation::kReload: case Operation::kUninstall: case Operation::kCommitInstall:
      valid &= result.extensions.empty() && !result.permissions &&
          result.info && ValidInfo(*result.info);
      if (result.info) {
        const auto& info = *result.info;
        if (request.operation != Operation::kLoadUnpacked) valid &= info.id == request.extension_id;
        if (request.operation == Operation::kLoadUnpacked ||
            request.operation == Operation::kReload || request.operation == Operation::kEnable)
          valid &= info.loaded;
        if (request.operation == Operation::kEnable) valid &= info.enabled;
        if (request.operation == Operation::kDisable) valid &= info.loaded && !info.enabled;
        if (request.operation == Operation::kUnload || request.operation == Operation::kUninstall)
          valid &= !info.loaded && !info.enabled;
        if (request.operation == Operation::kCommitInstall) valid &= info.loaded;
      }
      break;
    case Operation::kGetPermissions: case Operation::kGrantPermissions:
    case Operation::kRevokePermissions:
      valid &= result.extensions.empty() && !result.info && result.permissions &&
          ValidPermissions(*result.permissions);
      break;
    case Operation::kPrepareInstall:
      valid &= result.extensions.empty() && result.info && ValidInfo(*result.info) &&
          !result.info->loaded && !result.info->enabled && result.permissions && ValidPermissions(*result.permissions);
      if (result.info && !request.extension_id.empty())valid &= result.info->id == request.extension_id;
      break;
    case Operation::kInvokeAction: case Operation::kOpenOptions: case Operation::kCancelInstall:
      valid &= result.extensions.empty() && !result.info && !result.permissions;
      break;
  }
  return valid ? std::move(result) : Error(Status::kInvalidBackendResult);
}
}  // namespace

bool InstallPickerPathAllowed(const std::string& path) {
  const std::string_view root(kInstallPickerRoot);
  return LocalPath(path) && (path==root ||
      (path.size()>root.size() && std::string_view(path).substr(0,root.size())==root && path[root.size()]=='/'));
}

ExtensionsRuntime::~ExtensionsRuntime() = default;
Capabilities ExtensionsRuntime::capabilities() const { return {}; }
void ExtensionsRuntime::Shutdown() {}

bool Context::operator==(const Context& other) const {
  return session == other.session && generation == other.generation &&
      context_nonce == other.context_nonce && guest == other.guest;
}

struct ExtensionService::State {
  struct Pending {
    Request request;
    Callback callback;
    std::optional<Result> result;
  };
  Context context;
  std::unique_ptr<ExtensionsRuntime> runtime;
  Capabilities capabilities;
  std::map<uint64_t, std::shared_ptr<Pending>> pending;
  std::deque<std::shared_ptr<Pending>> ready;
  const std::thread::id thread = std::this_thread::get_id();
  bool closed = false;
  bool suspended = false;
  bool runtime_stopped = false;
  size_t runtime_depth = 0;
  uint64_t last_request_id = 0;

  void CheckThread() const { assert(thread == std::this_thread::get_id()); }
  void StopRuntime() {
    if (!closed || runtime_depth || runtime_stopped || !runtime) return;
    runtime_stopped = true;
    auto stopping = std::move(runtime);
    ++runtime_depth;
    stopping->Shutdown();
    stopping.reset();
    --runtime_depth;
  }
  void Queue(const std::shared_ptr<Pending>& entry, Result result) {
    if (entry->result) return;
    entry->result = std::move(result);
    ready.push_back(entry);
  }
  void Drain() {
    if (runtime_depth) return;
    StopRuntime();
    while (!ready.empty()) {
      auto entry = std::move(ready.front());
      ready.pop_front();
      const auto found = pending.find(entry->request.request_id);
      if (found != pending.end() && found->second == entry) pending.erase(found);
      auto callback = std::move(entry->callback);
      callback(std::move(*entry->result));
    }
  }
  std::vector<std::shared_ptr<Pending>> CancelPending() {
    std::vector<std::shared_ptr<Pending>> active;
    for (const auto& item : pending) {
      const auto& entry = item.second;
      if (entry->result) entry->result = Error(Status::kCancelled);
      else {
        active.push_back(entry);
        Queue(entry, Error(Status::kCancelled));
      }
    }
    return active;
  }
  static void Complete(std::weak_ptr<State> weak,
      std::weak_ptr<Pending> operation, Result result) {
    auto state = weak.lock();
    if (!state) return;
    state->CheckThread();
    auto entry = operation.lock();
    if (!entry || state->closed || entry->result) return;
    auto found = state->pending.find(entry->request.request_id);
    if (found == state->pending.end() || found->second != entry) return;
    state->Queue(entry, CheckedResult(entry->request, std::move(result)));
    state->Drain();
  }
};

ExtensionService::ExtensionService(Context context,
    std::unique_ptr<ExtensionsRuntime> runtime) : state_(std::make_shared<State>()) {
  state_->context = std::move(context);
  state_->runtime = std::move(runtime);
  if (state_->runtime) state_->capabilities = state_->runtime->capabilities();
  auto& caps = state_->capabilities;
  if (!caps.runtime || !HexNonce(state_->context.session) ||
      !HexNonce(state_->context.context_nonce) || !state_->context.generation) caps = {};
  for (auto it = caps.operations.begin(); it != caps.operations.end();) {
    if (!Known(*it) || (*it == Operation::kInvokeAction && !caps.action) ||
        (*it == Operation::kOpenOptions && !caps.options)) it = caps.operations.erase(it);
    else ++it;
  }
}
ExtensionService::~ExtensionService() { Shutdown(); }
Capabilities ExtensionService::capabilities() const {
  state_->CheckThread();
  return state_->closed ? Capabilities{} : state_->capabilities;
}
Context ExtensionService::context() const {
  state_->CheckThread();
  return state_->context;
}
size_t ExtensionService::pending_count() const {
  state_->CheckThread();
  return state_->pending.size();
}
void ExtensionService::Execute(Request request, Callback callback) {
  auto state = state_;
  state->CheckThread();
  assert(callback);
  if (!callback) return;
  const auto& context = state->context;
  Status status = Status::kOk;
  if (state->closed) status = Status::kCancelled;
  else if (state->suspended) status = Status::kSuspended;
  else if (!HexNonce(context.session) || !HexNonce(context.context_nonce) ||
      !context.generation || !(request.context == context)) status = Status::kContextMismatch;
  else if (!ValidRequest(request)) status = Status::kInvalidRequest;
  else if (!state->capabilities.runtime) status = Status::kRuntimeUnavailable;
  else if (!state->capabilities.operations.count(request.operation)) status = Status::kUnsupportedOperation;
  else if (request.request_id <= state->last_request_id) status = Status::kDuplicateRequest;
  else if (state->pending.size() >= kMaxPending) status = Status::kTooManyPending;
  auto entry = std::make_shared<State::Pending>(
      State::Pending{std::move(request), std::move(callback), std::nullopt});
  if (status != Status::kOk) {
    state->Queue(entry, Error(status));
    state->Drain();
    return;
  }
  state->last_request_id = entry->request.request_id;
  state->pending.emplace(entry->request.request_id, entry);
  std::weak_ptr<State> weak = state;
  std::weak_ptr<State::Pending> operation = entry;
  ++state->runtime_depth;
  state->runtime->Execute(context, entry->request,
      [weak, operation](Result result) { State::Complete(weak, operation, std::move(result)); });
  --state->runtime_depth;
  state->Drain();
}
void ExtensionService::Cancel(uint64_t request_id) {
  auto state=state_;state->CheckThread();
  const auto found=state->pending.find(request_id);
  if(state->closed || found==state->pending.end())return;
  auto entry=found->second;
  const bool cancel_runtime=!entry->result;
  if(cancel_runtime)state->Queue(entry,Error(Status::kCancelled));
  else entry->result=Error(Status::kCancelled);
  if(cancel_runtime && state->runtime && !state->runtime_stopped) {
    ++state->runtime_depth;state->runtime->Cancel(request_id);--state->runtime_depth;
  }
  state->Drain();
}
void ExtensionService::SetSuspended(bool suspended) {
  auto state = state_;
  state->CheckThread();
  if (state->closed || state->suspended == suspended) return;
  state->suspended = suspended;
  if (!suspended) return;
  auto active = state->CancelPending();
  // Hold delivery until the entire cancellation batch has left the adapter.
  ++state->runtime_depth;
  for (const auto& entry : active) {
    if (state->closed) break;
    state->runtime->Cancel(entry->request.request_id);
  }
  --state->runtime_depth;
  state->Drain();
}
void ExtensionService::Shutdown() {
  auto state = state_;
  state->CheckThread();
  if (state->closed) {
    state->Drain();
    return;
  }
  state->closed = true;
  state->CancelPending();
  state->Drain();
}

}  // namespace pen::extensions
