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
// Production reclaimer definitions with fake GPU endpoints, real base tasks,
// locks and MemoryConsumer registrations. TransferBuffer has separate real tests.
#include <cstddef>
#include <memory>
#include <new>
#include <optional>
#include <thread>

#include "base/memory/raw_ptr.h"
#include "base/memory_coordinator/async_memory_consumer_registration.h"
#include "base/memory_coordinator/memory_consumer.h"
#include "base/memory_coordinator/test_memory_consumer_registry.h"
#include "base/run_loop.h"
#include "base/sequence_checker.h"
#include "base/synchronization/lock.h"
#include "base/synchronization/waitable_event.h"
#include "base/task/single_thread_task_executor.h"
#include "base/task/single_thread_task_runner.h"
#include "testing/gtest/include/gtest/gtest.h"

namespace gpu::error {
constexpr int kNoError = 0;
}  // namespace gpu::error

namespace viz {
struct Calls {
  int mapped = 0;
  int transfer = 0;
};
struct MappedEndpoint {
  Calls* calls;
  struct Pool {
    Calls* calls;
    void FreeUnused(bool require_completed_tokens) {
      EXPECT_TRUE(require_completed_tokens);
      ++calls->mapped;
    }
  } pool{calls};
  Pool* mapped_memory_ = &pool;
  void FreeUnusedSharedMemory(bool require_completed_tokens) {
PRODUCTION_MAPPED_RELEASE_BODY
  }
};
struct TransferEndpoint {
  Calls* calls;
  bool FreeIfUnused() { ++calls->transfer; return true; }
};
struct ProxyEndpoint {
  struct State { int error = 0; } state;
  State GetLastState() { return state; }
};

class ContextProviderCommandBuffer {
 public:
  class UploadMemoryReclaimer;
  explicit ContextProviderCommandBuffer(Calls* calls);
  ~ContextProviderCommandBuffer();
  void Start();
  void ReleaseUnusedUploadMemory();

  MappedEndpoint mapped_endpoint_;
  TransferEndpoint transfer_endpoint_;
  ProxyEndpoint proxy_endpoint_;
  MappedEndpoint* gles2_impl_ = &mapped_endpoint_;
  MappedEndpoint* impl_ = &mapped_endpoint_;
  TransferEndpoint* transfer_buffer_ = &transfer_endpoint_;
  ProxyEndpoint* command_buffer_ = &proxy_endpoint_;
  bool support_locking_ = false;
  base::Lock context_lock_;
  SEQUENCE_CHECKER(context_sequence_checker_);
  std::unique_ptr<UploadMemoryReclaimer> upload_memory_reclaimer_;
};

PRODUCTION_UPLOAD_RECLAIMER
PRODUCTION_RELEASE_METHOD

ContextProviderCommandBuffer::ContextProviderCommandBuffer(Calls* calls)
    : mapped_endpoint_{calls}, transfer_endpoint_{calls} {}
ContextProviderCommandBuffer::~ContextProviderCommandBuffer() {
  upload_memory_reclaimer_.reset();
}
void ContextProviderCommandBuffer::Start() {
  upload_memory_reclaimer_ = std::make_unique<UploadMemoryReclaimer>(this);
}

class UploadReclaimerTest : public testing::Test {
 protected:
  void Drain() { base::RunLoop().RunUntilIdle(); }
  void TearDown() override {
    Drain();
    EXPECT_EQ(registry_.size(), 0u);
  }
  base::SingleThreadTaskExecutor executor_;
  base::SingleThreadTaskRunner::MainThreadDefaultHandle main_handle_{
      executor_.task_runner()};
  base::TestMemoryConsumerRegistry registry_;
};

TEST_F(UploadReclaimerTest, LimitUpdateDoesNotRelease) {
  Calls calls;
  ContextProviderCommandBuffer owner(&calls);
  owner.Start();
  Drain();
  ASSERT_EQ(registry_.size(), 1u);
  registry_.NotifyUpdateMemoryLimit(50);
  Drain();
  EXPECT_EQ(calls.mapped, 0);
  EXPECT_EQ(calls.transfer, 0);
  registry_.NotifyReleaseMemory();
  Drain();
  EXPECT_EQ(calls.mapped, 1);
  EXPECT_EQ(calls.transfer, 1);
}

TEST_F(UploadReclaimerTest, LostOrUnsupportedContextDoesNotRelease) {
  Calls calls;
  ContextProviderCommandBuffer owner(&calls);
  owner.Start();
  Drain();
  owner.proxy_endpoint_.state.error = 1;
  registry_.NotifyReleaseMemory();
  Drain();
  owner.proxy_endpoint_.state.error = 0;
  owner.gles2_impl_ = nullptr;
  registry_.NotifyReleaseMemory();
  Drain();
  EXPECT_EQ(calls.mapped, 0);
  EXPECT_EQ(calls.transfer, 0);
}

TEST_F(UploadReclaimerTest, BusyLockSkipsWithoutWaiting) {
  Calls calls;
  ContextProviderCommandBuffer owner(&calls);
  owner.support_locking_ = true;
  owner.Start();
  Drain();
  base::WaitableEvent held;
  base::WaitableEvent unlock;
  std::thread worker([&] {
    base::AutoLock hold(owner.context_lock_);
    held.Signal();
    unlock.Wait();
  });
  held.Wait();
  registry_.NotifyReleaseMemory();
  Drain();
  EXPECT_EQ(calls.mapped, 0);
  EXPECT_EQ(calls.transfer, 0);
  unlock.Signal();
  worker.join();
  registry_.NotifyReleaseMemory();
  Drain();
  EXPECT_EQ(calls.mapped, 1);
  EXPECT_EQ(calls.transfer, 1);
}

TEST_F(UploadReclaimerTest, DestroyBeforeRegistrationOrDeliveryCancels) {
  Calls calls;
  {
    auto owner = std::make_unique<ContextProviderCommandBuffer>(&calls);
    owner->Start();
  }
  Drain();
  EXPECT_EQ(registry_.size(), 0u);
  auto owner = std::make_unique<ContextProviderCommandBuffer>(&calls);
  owner->Start();
  Drain();
  registry_.NotifyReleaseMemory();
  owner.reset();
  Drain();
  EXPECT_EQ(calls.mapped, 0);
  EXPECT_EQ(calls.transfer, 0);
}

TEST_F(UploadReclaimerTest, OldCallbackCannotReachReusedOwnerAddress) {
  Calls calls;
  alignas(ContextProviderCommandBuffer)
      std::byte storage[sizeof(ContextProviderCommandBuffer)];
  auto* old_owner = new (storage) ContextProviderCommandBuffer(&calls);
  old_owner->Start();
  Drain();
  registry_.NotifyReleaseMemory();
  old_owner->~ContextProviderCommandBuffer();
  auto* current = new (storage) ContextProviderCommandBuffer(&calls);
  current->Start();
  Drain();
  EXPECT_EQ(calls.mapped, 0);
  EXPECT_EQ(calls.transfer, 0);
  EXPECT_EQ(registry_.size(), 1u);
  registry_.NotifyReleaseMemory();
  Drain();
  EXPECT_EQ(calls.mapped, 1);
  EXPECT_EQ(calls.transfer, 1);
  current->~ContextProviderCommandBuffer();
}
}  // namespace viz
