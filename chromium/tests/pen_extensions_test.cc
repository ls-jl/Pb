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

#include <algorithm>
#include <cassert>
#include <iostream>
#include <limits>
#include <memory>
#include <utility>

namespace {
using namespace pen::extensions;
const std::vector<Operation> kOperations = {
    Operation::kList, Operation::kGetInfo, Operation::kLoadUnpacked,
    Operation::kEnable, Operation::kDisable, Operation::kUnload,
    Operation::kReload, Operation::kGetPermissions, Operation::kGrantPermissions,
    Operation::kRevokePermissions, Operation::kInvokeAction, Operation::kOpenOptions,
    Operation::kPrepareInstall, Operation::kCommitInstall, Operation::kCancelInstall, Operation::kUninstall};

Context Token(char nonce = 'b', bool guest = false) {
  return {std::string(32, 'a'), 7, std::string(32, nonce), guest};
}
Capabilities AllCapabilities() {
  Capabilities result;
  result.runtime = result.content_scripts = result.service_worker = true;
  result.messaging = result.storage = result.scripting = result.dnr = true;
  result.action = result.options = true;
  result.operations.insert(kOperations.begin(), kOperations.end());
  return result;
}
void AssertUnavailable(const Capabilities& value) {
  assert(!value.runtime && !value.content_scripts && !value.service_worker &&
      !value.messaging && !value.storage && !value.scripting && !value.dnr &&
      !value.action && !value.options && value.operations.empty());
}
Request MakeRequest(uint64_t id, Operation operation = Operation::kList,
    Context context = Token()) {
  Request request;
  request.request_id = id;
  request.context = std::move(context);
  request.operation = operation;
  if (operation == Operation::kLoadUnpacked || operation == Operation::kPrepareInstall) request.unpacked_path = "/host/packages/example";
  else if (operation != Operation::kList) request.extension_id = std::string(32, 'a');
  if (operation == Operation::kGrantPermissions || operation == Operation::kRevokePermissions)
    request.permissions = {{"storage"}, {"https://example.test/*"}};
  if (operation == Operation::kInvokeAction || operation == Operation::kOpenOptions)
    request.tab_id = 42;
  if (operation == Operation::kCommitInstall || operation == Operation::kCancelInstall)
    request.install_token = std::string(32,'c');
  return request;
}
Result Success(const Request& request) {
  Result result;
  result.status = Status::kOk;
  switch (request.operation) {
    case Operation::kList: break;
    case Operation::kGetInfo: case Operation::kLoadUnpacked:
    case Operation::kEnable: case Operation::kDisable:
    case Operation::kUnload: case Operation::kReload: case Operation::kCommitInstall:
    case Operation::kPrepareInstall: case Operation::kUninstall: {
      ExtensionInfo info;
      info.id = request.extension_id.empty() ? std::string(32, 'b') : request.extension_id;
      info.name = "Native test adapter";
      info.version = "1.0";
      info.unpacked_path = "/host/packages/example";
      info.loaded = request.operation != Operation::kUnload && request.operation != Operation::kUninstall &&
          request.operation != Operation::kPrepareInstall;
      info.enabled = info.loaded && request.operation != Operation::kDisable;
      result.info = std::move(info);
      if (request.operation == Operation::kPrepareInstall) {
        result.install_token=std::string(32,'c');result.permissions=Permissions{};
      }
      break;
    }
    case Operation::kGetPermissions: case Operation::kGrantPermissions:
    case Operation::kRevokePermissions: result.permissions = request.permissions; break;
    case Operation::kInvokeAction: case Operation::kOpenOptions: case Operation::kCancelInstall: break;
  }
  return result;
}
struct Call { Context context; Request request; Callback complete; };
struct Probe {
  Capabilities capabilities;
  std::vector<Call> calls;
  std::vector<uint64_t> cancelled;
  unsigned shutdowns = 0;
  unsigned destroyed = 0;
  unsigned executing = 0;
  unsigned cancelling = 0;
  unsigned shutting_down = 0;
  unsigned destroying = 0;
  bool track_storage = false;
  bool storage_alive = true;
  std::vector<std::string> lifetime;
  bool complete_on_cancel = false;
  std::function<void(const Request&, Callback)> inline_handler;
  std::function<void()> cancel_handler;
  std::function<void()> shutdown_handler;
  std::function<void()> destructor_handler;
};
class DefaultRuntime : public ExtensionsRuntime {
 public:
  explicit DefaultRuntime(std::shared_ptr<Probe> probe) : probe_(std::move(probe)) {}
  ~DefaultRuntime() override {
    assert(!probe_->executing && !probe_->cancelling && !probe_->shutting_down);
    if (probe_->track_storage) assert(probe_->storage_alive);
    ++probe_->destroying;
    if (probe_->destructor_handler) probe_->destructor_handler();
    --probe_->destroying;
    ++probe_->destroyed;
    probe_->lifetime.push_back("adapter-destroy");
  }
  void Execute(const Context& context, const Request& request, Callback complete) override {
    ++probe_->executing;
    probe_->lifetime.push_back("execute-enter");
    probe_->calls.push_back({context, request, complete});
    if (probe_->inline_handler) probe_->inline_handler(request, std::move(complete));
    --probe_->executing;
    probe_->lifetime.push_back("execute-exit");
  }
  void Cancel(uint64_t id) override {
    ++probe_->cancelling;
    probe_->lifetime.push_back("cancel-enter");
    probe_->cancelled.push_back(id);
    if (probe_->complete_on_cancel) {
      for (const auto& call : probe_->calls)
        if (call.request.request_id == id) call.complete(Success(call.request));
    }
    if (probe_->cancel_handler) probe_->cancel_handler();
    --probe_->cancelling;
    probe_->lifetime.push_back("cancel-exit");
  }
  void Shutdown() override {
    assert(!probe_->executing && !probe_->cancelling);
    if (probe_->track_storage) assert(probe_->storage_alive);
    ++probe_->shutting_down;
    ++probe_->shutdowns;
    probe_->lifetime.push_back("adapter-shutdown");
    if (probe_->shutdown_handler) probe_->shutdown_handler();
    --probe_->shutting_down;
  }
 protected:
  std::shared_ptr<Probe> probe_;
};
class FakeRuntime final : public DefaultRuntime {
 public:
  using DefaultRuntime::DefaultRuntime;
  Capabilities capabilities() const override { return probe_->capabilities; }
};
std::shared_ptr<Probe> ReadyProbe() {
  auto probe = std::make_shared<Probe>();
  probe->capabilities = AllCapabilities();
  return probe;
}
void Expect(ExtensionService& service, Request request, Status expected) {
  unsigned callbacks = 0;
  service.Execute(std::move(request), [&](Result result) {
    ++callbacks;
    assert(result.status == expected);
    assert(result.extensions.empty() && !result.info && !result.permissions);
  });
  assert(callbacks == 1);
}

void NoBackendAndCapabilities() {
  ExtensionService absent(Token());
  AssertUnavailable(absent.capabilities());
  assert(absent.context() == Token());
  auto copy = absent.context();
  copy.context_nonce = std::string(32, 'c');
  assert(!(copy == absent.context()));
  uint64_t id = 0;
  for (auto operation : kOperations)
    Expect(absent, MakeRequest(++id, operation), Status::kRuntimeUnavailable);
  assert(absent.pending_count() == 0);

  auto defaults = ReadyProbe();
  ExtensionService unreported(Token(), std::make_unique<DefaultRuntime>(defaults));
  AssertUnavailable(unreported.capabilities());
  Expect(unreported, MakeRequest(1), Status::kRuntimeUnavailable);
  assert(defaults->calls.empty());

  auto disabled = ReadyProbe();
  disabled->capabilities.runtime = false;  // Other reported flags cannot enable it.
  ExtensionService unavailable(Token(), std::make_unique<FakeRuntime>(disabled));
  AssertUnavailable(unavailable.capabilities());
  Expect(unavailable, MakeRequest(1), Status::kRuntimeUnavailable);

  auto probe = ReadyProbe();
  probe->capabilities.operations.clear();
  ExtensionService unsupported(Token(), std::make_unique<FakeRuntime>(probe));
  for (auto operation : kOperations)
    Expect(unsupported, MakeRequest(1, operation), Status::kUnsupportedOperation);
  assert(probe->calls.empty());

  probe = ReadyProbe();
  probe->capabilities.action = probe->capabilities.options = false;
  probe->capabilities.operations.insert(static_cast<Operation>(999));
  ExtensionService filtered(Token(), std::make_unique<FakeRuntime>(probe));
  Expect(filtered, MakeRequest(1, Operation::kInvokeAction), Status::kUnsupportedOperation);
  Expect(filtered, MakeRequest(1, Operation::kOpenOptions), Status::kUnsupportedOperation);
  assert(!filtered.capabilities().operations.count(static_cast<Operation>(999)));
  assert(!filtered.capabilities().operations.count(Operation::kInvokeAction));
  assert(!filtered.capabilities().operations.count(Operation::kOpenOptions));

  probe = ReadyProbe();
  probe->capabilities = {};
  probe->capabilities.runtime = true;
  probe->capabilities.operations = {Operation::kList};
  ExtensionService minimal(Token(), std::make_unique<FakeRuntime>(probe));
  auto capabilities = minimal.capabilities();
  assert(capabilities.runtime);
  capabilities.runtime = false;
  capabilities.operations.clear();
  AssertUnavailable(capabilities);  // No feature is inferred from runtime alone.
  assert(minimal.capabilities().runtime);  // Returned capabilities are copies.
}

void Validation() {
  auto probe = ReadyProbe();
  ExtensionService service(Token(), std::make_unique<FakeRuntime>(probe));
  for (int field = 0; field < 4; ++field) {
    auto request = MakeRequest(1);
    if (field == 0) request.context.session[0] = 'c';
    if (field == 1) ++request.context.generation;
    if (field == 2) request.context.context_nonce[0] = 'c';
    if (field == 3) request.context.guest = true;
    Expect(service, request, Status::kContextMismatch);
  }
  for (int field = 0; field < 3; ++field) {
    auto context = Token();
    if (field == 0) context.session = "bad";
    if (field == 1) context.generation = 0;
    if (field == 2) context.context_nonce = std::string(32, 'Z');
    ExtensionService invalid(context, std::make_unique<FakeRuntime>(ReadyProbe()));
    AssertUnavailable(invalid.capabilities());
    Expect(invalid, MakeRequest(1, Operation::kList, context), Status::kContextMismatch);
  }
  Expect(service, MakeRequest(0), Status::kInvalidRequest);
  Expect(service, MakeRequest(1, static_cast<Operation>(999)), Status::kInvalidRequest);
  auto request = MakeRequest(1, Operation::kGetInfo);
  request.extension_id.clear();
  Expect(service, request, Status::kInvalidRequest);
  for (const auto& id : {std::string(31, 'a'), std::string(33, 'a'),
      std::string(32, 'q'), std::string(32, 'A'), std::string(32, '0')}) {
    request.extension_id = id;
    Expect(service, request, Status::kInvalidRequest);
  }
  request = MakeRequest(1);
  request.extension_id = "unexpected";
  Expect(service, request, Status::kInvalidRequest);
  for (auto path : {std::string(), std::string("relative"), std::string("file:///tmp/x"),
      std::string("//remote/x"), std::string("/"), std::string("/tmp/../x"),
      std::string("/tmp/./x"), std::string("/tmp//x"), std::string("/tmp/x/"),
      std::string("/tmp/."), std::string("/tmp/.."),
      std::string("/tmp/\n"), std::string("/x\0y", 4),
      "/" + std::string(4096, 'x')}) {
    request = MakeRequest(1, Operation::kLoadUnpacked);
    request.unpacked_path = path;
    Expect(service, request, Status::kInvalidRequest);
  }
  request = MakeRequest(1);
  request.unpacked_path = "/unexpected";
  Expect(service, request, Status::kInvalidRequest);
  request = MakeRequest(1);
  request.permissions.api_permissions = {"storage"};
  Expect(service, request, Status::kInvalidRequest);
  request = MakeRequest(1, Operation::kGrantPermissions);
  request.permissions = {};
  Expect(service, request, Status::kInvalidRequest);
  request.permissions.api_permissions.resize(257, "storage");
  Expect(service, request, Status::kInvalidRequest);
  request.permissions = {{"bad\npermission"}, {}};
  Expect(service, request, Status::kInvalidRequest);
  request = MakeRequest(1, Operation::kInvokeAction);
  request.tab_id = -1;
  Expect(service, request, Status::kInvalidRequest);
  request = MakeRequest(1);
  request.tab_id = 1;
  Expect(service, request, Status::kInvalidRequest);
  assert(probe->calls.empty());
}

void DispatchAndResults() {
  auto probe = ReadyProbe();
  std::vector<Result> results;
  ExtensionService service(Token(), std::make_unique<FakeRuntime>(probe));
  uint64_t id = 0;
  for (auto operation : kOperations) {
    auto request = MakeRequest(++id, operation);
    service.Execute(request, [&](Result result) { results.push_back(std::move(result)); });
    assert(service.pending_count() == 1 && results.size() == id - 1);
    const auto call = probe->calls.back();
    assert(call.context == service.context() && call.request.context == service.context());
    assert(call.request.operation == operation && call.request.request_id == id);
    assert(call.request.extension_id == request.extension_id);
    assert(call.request.unpacked_path == request.unpacked_path && call.request.tab_id == request.tab_id);
    assert(call.request.permissions.api_permissions == request.permissions.api_permissions);
    assert(call.request.permissions.host_permissions == request.permissions.host_permissions);
    call.complete(Success(request));
    call.complete(Success(request));
    assert(results.size() == id && results.back().status == Status::kOk);
    assert(service.pending_count() == 0);
  }
  // A failure carrying apparently loaded metadata must expose no success payload.
  for (auto status : {Status::kBackendFailure, Status::kNotFound,
      Status::kPermissionDenied, Status::kRuntimeUnavailable, Status::kUnsupportedOperation}) {
    auto request = MakeRequest(++id, Operation::kGetInfo);
    service.Execute(request, [&](Result result) { results.push_back(std::move(result)); });
    auto result = Success(request);
    result.status = status;
    result.extensions.push_back(*result.info);
    result.permissions = Permissions{{"storage"}, {}};
    probe->calls.back().complete(result);
    assert(results.back().status == status && results.back().extensions.empty());
    assert(!results.back().info && !results.back().permissions);
  }
  for (int fault = 0; fault < 8; ++fault) {
    auto request = MakeRequest(++id, Operation::kEnable);
    if (fault >= 4) request = MakeRequest(id, Operation::kList);
    service.Execute(request, [&](Result result) { results.push_back(std::move(result)); });
    auto result = Success(request);
    if (fault == 0) result.info.reset();
    if (fault == 1) result.info->id = "wrong-id";
    if (fault == 2) result.info->loaded = false;
    if (fault == 3) result.info->enabled = false;
    ExtensionInfo info;
    info.id = std::string(32, 'c');
    if (fault == 4) result.extensions.resize(ExtensionService::kMaxListEntries + 1, info);
    if (fault == 5) result.extensions = {info, info};
    if (fault == 6) result.permissions = Permissions{};
    if (fault == 7) { info.enabled = true; result.extensions.push_back(info); }
    probe->calls.back().complete(result);
    assert(results.back().status == Status::kInvalidBackendResult);
    assert(results.back().extensions.empty() && !results.back().info && !results.back().permissions);
  }
  auto request = MakeRequest(++id, Operation::kGetPermissions);
  service.Execute(request, [&](Result result) { results.push_back(std::move(result)); });
  Result incomplete;
  incomplete.status = Status::kOk;
  probe->calls.back().complete(incomplete);
  assert(results.back().status == Status::kInvalidBackendResult);
  service.Execute(MakeRequest(++id), [&](Result result) { results.push_back(std::move(result)); });
  probe->calls.back().complete(Result{});
  assert(results.back().status == Status::kBackendFailure);
  service.Execute(MakeRequest(++id), [&](Result result) { results.push_back(std::move(result)); });
  Result unknown;
  unknown.status = static_cast<Status>(999);
  probe->calls.back().complete(unknown);
  assert(results.back().status == Status::kInvalidBackendResult);
  for (auto operation : {Operation::kGetInfo, Operation::kLoadUnpacked, Operation::kList}) {
    request = MakeRequest(++id, operation);
    service.Execute(request, [&](Result result) { results.push_back(std::move(result)); });
    auto invalid_id = Success(request);
    if (operation == Operation::kList) invalid_id.extensions.push_back(ExtensionInfo{});
    else invalid_id.info->id = std::string(32, 'q');
    probe->calls.back().complete(invalid_id);
    assert(results.back().status == Status::kInvalidBackendResult);
  }
}

void BoundsAndReplay() {
  auto probe = ReadyProbe();
  unsigned completed = 0;
  ExtensionService service(Token(), std::make_unique<FakeRuntime>(probe));
  for (uint64_t id = 1; id <= ExtensionService::kMaxPending; ++id)
    service.Execute(MakeRequest(id), [&](Result result) { assert(result.status == Status::kOk); ++completed; });
  assert(service.pending_count() == 16 && probe->calls.size() == 16);
  Expect(service, MakeRequest(1), Status::kDuplicateRequest);
  Expect(service, MakeRequest(17), Status::kTooManyPending);
  const auto old = probe->calls.front();
  old.complete(Success(old.request));
  assert(completed == 1 && service.pending_count() == 15);
  Expect(service, MakeRequest(1), Status::kDuplicateRequest);
  // A rejected full-queue request did not consume its ID.
  service.Execute(MakeRequest(17), [&](Result result) { assert(result.status == Status::kOk); ++completed; });
  old.complete(Success(old.request));
  assert(completed == 1 && service.pending_count() == 16);
  for (size_t i = 1; i < probe->calls.size(); ++i)
    probe->calls[i].complete(Success(probe->calls[i].request));
  assert(completed == 17 && service.pending_count() == 0);
  const auto maximum = std::numeric_limits<uint64_t>::max();
  service.Execute(MakeRequest(maximum), [&](Result result) { assert(result.status == Status::kOk); ++completed; });
  probe->calls.back().complete(Success(probe->calls.back().request));
  Expect(service, MakeRequest(maximum), Status::kDuplicateRequest);
  Expect(service, MakeRequest(18), Status::kDuplicateRequest);
}

void LocalInstallValidationAndTargetedCancel() {
  auto probe=ReadyProbe();
  ExtensionService service(Token(),std::make_unique<FakeRuntime>(probe));
  for(auto operation:{Operation::kCommitInstall,Operation::kCancelInstall}) {
    for(const auto& token:{std::string(),std::string(31,'a'),std::string(32,'G'),std::string(33,'b')}) {
      auto request=MakeRequest(1,operation);request.install_token=token;
      Expect(service,std::move(request),Status::kInvalidRequest);
    }
  }
  auto invalid=MakeRequest(1,Operation::kList);invalid.install_token=std::string(32,'a');
  Expect(service,std::move(invalid),Status::kInvalidRequest);
  assert(probe->calls.empty());
  unsigned cancelled=0,completed=0;
  auto request=MakeRequest(1,Operation::kPrepareInstall);
  service.Execute(request,[&](Result result) {
    assert(result.status==Status::kCancelled && result.install_token.empty());++cancelled;
  });
  service.Execute(MakeRequest(2),[&](Result result){assert(result.status==Status::kOk);++completed;});
  probe->complete_on_cancel=true;
  service.Cancel(1);service.Cancel(1);service.Cancel(999);
  assert(cancelled==1 && completed==0 && service.pending_count()==1);
  assert(probe->cancelled==std::vector<uint64_t>({1}));
  probe->calls.front().complete(Success(request));
  assert(cancelled==1);
  probe->calls.back().complete(Success(probe->calls.back().request));
  assert(completed==1 && service.pending_count()==0);
  Expect(service,request,Status::kDuplicateRequest);
  for(int fault=0;fault<3;++fault) {
    request=MakeRequest(3+fault,Operation::kPrepareInstall);
    service.Execute(request,[](Result result) {
      assert(result.status==Status::kInvalidBackendResult && result.install_token.empty());
    });
    auto result=Success(request);
    if(fault==0)result.install_token.clear();
    if(fault==1)result.info->loaded=true;
    if(fault==2)result.permissions.reset();
    probe->calls.back().complete(std::move(result));
  }
}

void SuspensionAndTeardown() {
  auto probe = ReadyProbe();
  probe->complete_on_cancel = true;
  std::vector<Status> statuses;
  auto service = std::make_unique<ExtensionService>(Token(), std::make_unique<FakeRuntime>(probe));
  service->Execute(MakeRequest(1), [&](Result result) { statuses.push_back(result.status); });
  service->Execute(MakeRequest(2), [&](Result result) { statuses.push_back(result.status); });
  service->SetSuspended(true);
  assert(statuses == std::vector<Status>({Status::kCancelled, Status::kCancelled}));
  assert(probe->cancelled == std::vector<uint64_t>({1, 2}));
  assert(service->pending_count() == 0 && probe->shutdowns == 0);
  assert(service->capabilities().runtime);
  service->SetSuspended(true);
  assert(probe->cancelled.size() == 2);
  Expect(*service, MakeRequest(3), Status::kSuspended);
  service->SetSuspended(false);
  Expect(*service, MakeRequest(1), Status::kDuplicateRequest);
  service->Execute(MakeRequest(3), [&](Result result) { statuses.push_back(result.status); });
  probe->calls.front().complete(Success(probe->calls.front().request));
  assert(statuses.size() == 2 && service->pending_count() == 1);
  service->Shutdown();
  assert(statuses.size() == 3 && statuses.back() == Status::kCancelled);
  AssertUnavailable(service->capabilities());
  service->SetSuspended(false);
  Expect(*service, MakeRequest(4), Status::kCancelled);
  service->Shutdown();
  assert(probe->shutdowns == 1);
  service.reset();
  assert(probe->destroyed == 1);
  for (const auto& call : probe->calls) call.complete(Success(call.request));
  assert(statuses.size() == 3);

  probe = ReadyProbe();
  {
    ExtensionService destruction(Token(), std::make_unique<FakeRuntime>(probe));
    destruction.Execute(MakeRequest(1), [&](Result result) { statuses.push_back(result.status); });
  }
  assert(statuses.size() == 4 && statuses.back() == Status::kCancelled);
  assert(probe->shutdowns == 1 && probe->destroyed == 1);
  probe->calls.front().complete(Success(probe->calls.front().request));
  assert(statuses.size() == 4);
}

void Reentrancy() {
  auto probe = ReadyProbe();
  unsigned callbacks = 0;
  auto service = std::make_unique<ExtensionService>(Token(), std::make_unique<FakeRuntime>(probe));
  probe->inline_handler = [](const Request& request, Callback complete) {
    complete(Success(request));
    complete(Success(request));
  };
  service->Execute(MakeRequest(1), [&](Result result) {
    assert(result.status == Status::kOk && service->pending_count() == 0);
    ++callbacks;
    service->Execute(MakeRequest(2), [&](Result nested) {
      assert(nested.status == Status::kOk);
      ++callbacks;
      service.reset();  // Both adapter Execute calls have already unwound.
    });
  });
  assert(!service && callbacks == 2 && probe->destroyed == 1 && probe->shutdowns == 1);

  probe = ReadyProbe();
  service = std::make_unique<ExtensionService>(Token(), std::make_unique<FakeRuntime>(probe));
  service->Execute(MakeRequest(1), [&](Result result) {
    assert(result.status == Status::kCancelled);
    ++callbacks;
    service->SetSuspended(false);
    service->Execute(MakeRequest(3), [&](Result nested) {
      assert(nested.status == Status::kCancelled);
      ++callbacks;
    });
  });
  service->Execute(MakeRequest(2), [&](Result result) {
    assert(result.status == Status::kCancelled);
    ++callbacks;
    service.reset();
  });
  service->SetSuspended(true);  // Cancellation callback resumes then destroys.
  assert(!service && callbacks == 5 && probe->shutdowns == 1 && probe->destroyed == 1);
  for (const auto& call : probe->calls) call.complete(Success(call.request));
  assert(callbacks == 5);

  probe = ReadyProbe();
  service = std::make_unique<ExtensionService>(Token(), std::make_unique<FakeRuntime>(probe));
  probe->inline_handler = [&](const Request&, Callback) { service->SetSuspended(true); };
  service->Execute(MakeRequest(1), [&](Result result) {
    assert(result.status == Status::kCancelled);
    ++callbacks;
    service.reset();
  });
  assert(!service && callbacks == 6 && probe->cancelled == std::vector<uint64_t>({1}));
  assert(probe->shutdowns == 1 && probe->destroyed == 1);

  probe = ReadyProbe();
  service = std::make_unique<ExtensionService>(Token(), std::make_unique<FakeRuntime>(probe));
  service->Execute(MakeRequest(1), [&](Result result) {
    assert(result.status == Status::kCancelled);
    ++callbacks;
  });
  probe->shutdown_handler = [&]() {
    probe->calls[0].complete(Success(probe->calls[0].request));
    service.reset();
  };
  service->Shutdown();
  assert(!service && callbacks == 7 && probe->shutdowns == 1 && probe->destroyed == 1);
}

struct FakeContextStorage {
  explicit FakeContextStorage(std::shared_ptr<Probe> value) : probe(std::move(value)) {}
  ~FakeContextStorage() {
    assert(probe->shutdowns == 1 && probe->destroyed == 1);
    assert(!probe->executing && !probe->cancelling &&
        !probe->shutting_down && !probe->destroying);
    assert(probe->storage_alive);
    probe->storage_alive = false;
    probe->lifetime.push_back("storage-destroy");
  }
  std::shared_ptr<Probe> probe;
};
struct FakeContextOwner {
  explicit FakeContextOwner(std::shared_ptr<Probe> probe)
      : storage(std::make_unique<FakeContextStorage>(probe)),
        extensions(std::make_unique<ExtensionService>(
            Token(), std::make_unique<FakeRuntime>(std::move(probe)))) {}
  ~FakeContextOwner() {
    extensions->Shutdown();
    extensions.reset();
    storage.reset();
  }
  std::unique_ptr<FakeContextStorage> storage;
  std::unique_ptr<ExtensionService> extensions;
};

void ContextDestructionOrder() {
  // Normal completion; suspension; queued success superseded by suspension;
  // direct adapter shutdown; Cancel-originated rejection; Execute rejection.
  for (int mode = 0; mode < 6; ++mode) {
    auto probe = ReadyProbe();
    probe->track_storage = probe->complete_on_cancel = true;
    unsigned callbacks = 0;
    auto context = std::make_unique<FakeContextOwner>(probe);
    auto check_user = [&](const Result& result, Status expected) {
      assert(result.status == expected);
      assert(!probe->executing && !probe->cancelling &&
          !probe->shutting_down && !probe->destroying);
      assert(probe->storage_alive);
      ++callbacks;
      probe->lifetime.push_back("user-callback");
    };
    if (mode == 3) {
      probe->shutdown_handler = [&]() {
        context->extensions->Execute(MakeRequest(2), [&](Result result) {
          check_user(result, Status::kCancelled);
        });
        assert(callbacks == 0);
      };
      probe->destructor_handler = [&]() {
        context->extensions->Execute(MakeRequest(3), [&](Result result) {
          check_user(result, Status::kCancelled);
        });
        assert(callbacks == 0);
      };
    }
    if (mode == 4) probe->cancel_handler = [&]() {
      context->extensions->Execute(MakeRequest(2), [&](Result result) {
        check_user(result, Status::kSuspended);
      });
      assert(callbacks == 0);
    };
    probe->inline_handler = [&](const Request& request, Callback complete) {
      if (mode == 0 || mode == 2) {
        complete(Success(request));
        complete(Result{});  // The first queued result wins.
      }
      if (mode == 1 || mode == 2 || mode == 4)
        context->extensions->SetSuspended(true);
      if (mode == 3) context->extensions->Shutdown();
      if (mode == 5) context->extensions->Execute(MakeRequest(0), [&](Result result) {
        check_user(result, Status::kInvalidRequest);
        context.reset();
      });
      assert(callbacks == 0 && context && probe->storage_alive);
      assert(probe->shutdowns == 0 && probe->destroyed == 0);
    };
    context->extensions->Execute(MakeRequest(1), [&](Result result) {
      check_user(result, mode == 0 ? Status::kOk : Status::kCancelled);
      if (context) context.reset();
    });
    const unsigned expected = mode == 3 ? 3 : mode >= 4 ? 2 : 1;
    assert(!context && callbacks == expected && !probe->storage_alive);
    assert(probe->shutdowns == 1 && probe->destroyed == 1);
    auto position = [&](const char* event) {
      const auto found = std::find(probe->lifetime.begin(), probe->lifetime.end(), event);
      assert(found != probe->lifetime.end());
      return found - probe->lifetime.begin();
    };
    assert(position("execute-exit") < position("user-callback"));
    assert(position("execute-exit") < position("adapter-shutdown"));
    assert(position("adapter-shutdown") < position("adapter-destroy"));
    assert(position("adapter-destroy") < position("storage-destroy"));
    if (mode == 3) assert(position("adapter-destroy") < position("user-callback"));
    for (const auto& call : probe->calls) call.complete(Success(call.request));
    assert(callbacks == expected);
  }
}

void IndependentContexts() {
  auto left_probe = ReadyProbe(), right_probe = ReadyProbe(), guest_probe = ReadyProbe();
  unsigned left_done = 0, right_done = 0, guest_done = 0;
  ExtensionService left(Token('b'), std::make_unique<FakeRuntime>(left_probe));
  ExtensionService right(Token('c'), std::make_unique<FakeRuntime>(right_probe));
  ExtensionService guest(Token('d', true), std::make_unique<FakeRuntime>(guest_probe));
  left.Execute(MakeRequest(1, Operation::kLoadUnpacked, left.context()),
      [&](Result result) { assert(result.status == Status::kCancelled); ++left_done; });
  right.Execute(MakeRequest(1, Operation::kLoadUnpacked, right.context()),
      [&](Result result) { assert(result.status == Status::kOk); ++right_done; });
  guest.Execute(MakeRequest(1, Operation::kLoadUnpacked, guest.context()),
      [&](Result result) { assert(result.status == Status::kOk); ++guest_done; });
  assert(!left_probe->calls[0].context.guest && guest_probe->calls[0].context.guest);
  Expect(left, MakeRequest(2, Operation::kList, right.context()), Status::kContextMismatch);
  Expect(guest, MakeRequest(2, Operation::kList, left.context()), Status::kContextMismatch);
  left.Shutdown();
  assert(left_done == 1 && right.pending_count() == 1 && guest.pending_count() == 1);
  right_probe->calls[0].complete(Success(right_probe->calls[0].request));
  guest_probe->calls[0].complete(Success(guest_probe->calls[0].request));
  assert(right_done == 1 && guest_done == 1);
  assert(right_probe->shutdowns == 0 && guest_probe->shutdowns == 0);
}
}  // namespace

int main() {
  for(const auto* path:{"/userdisk/Favorite","/userdisk/Favorite/addon.zip",
                       "/userdisk/Favorite/nested/addon/manifest.json"})
    assert(pen::extensions::InstallPickerPathAllowed(path));
  for(const auto* path:{"/userdisk","/userdisk/Favorite-other/addon.zip",
                       "/userdisk/Favorite/../secondary/addon.zip","/userdisk/Favorite/./addon",
                       "/userdisk/Favorite//addon","/userdisk/favorite/addon.zip",
                       "/userdisk/secondary/addon.zip","/tmp/addon.zip","Favorite/addon.zip",""})
    assert(!pen::extensions::InstallPickerPathAllowed(path));
  assert(!pen::extensions::InstallPickerPathAllowed(std::string("/userdisk/Favorite/a")+std::string(1,'\0')+"b"));
  NoBackendAndCapabilities();
  Validation();
  DispatchAndResults();
  BoundsAndReplay();
  LocalInstallValidationAndTargetedCancel();
  SuspensionAndTeardown();
  Reentrancy();
  ContextDestructionOrder();
  IndependentContexts();
  std::cout << "Extension facade: dispatch, fail-closed capabilities, context isolation, "
      "bounded pending, replay, cancellation and reentrancy passed; fake adapter only, "
      "no Chromium runtime or persistence certification.\n";
}
