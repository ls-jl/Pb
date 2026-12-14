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
// Real MappedMemoryManager/FencedAllocator; only GPU command execution is fake.
#include <memory>

#include "gpu/command_buffer/client/client_test_helper.h"
#include "gpu/command_buffer/client/cmd_buffer_helper.h"
#include "gpu/command_buffer/client/mapped_memory.h"
#include "testing/gmock/include/gmock/gmock.h"
#include "testing/gtest/include/gtest/gtest.h"

namespace gpu {
using testing::_;
using testing::AtMost;
using testing::StrictMock;

class UploadMappedMemoryTest : public testing::Test {
 protected:
  void SetUp() override {
    command_ = std::make_unique<StrictMock<MockClientCommandBufferMockFlush>>();
    command_->SetTokenForSetGetBuffer(0);
    helper_ = std::make_unique<CommandBufferHelper>(command_.get());
    ASSERT_EQ(helper_->Initialize(1600), ContextResult::kSuccess);
    manager_ = std::make_unique<MappedMemoryManager>(helper_.get(), MappedMemoryManager::kNoLimit);
    manager_->set_chunk_size_multiple(1024);
  }
  void TearDown() override {
    if (manager_->num_chunks()) {
      EXPECT_CALL(*command_, DestroyTransferBuffer(_))
          .Times(manager_->num_chunks()).RetiresOnSaturation();
    }
    EXPECT_CALL(*command_, OrderingBarrier(_)).Times(AtMost(2));
    EXPECT_CALL(*command_, Flush(_)).Times(AtMost(1));
    manager_.reset();
    EXPECT_CALL(*command_, DestroyTransferBuffer(_)).Times(1);
    helper_.reset();
  }
  base::span<uint8_t> Allocate(uint32_t size, int32_t* id) {
    uint32_t offset = 0;
    return manager_->Alloc(size, id, &offset);
  }
  std::unique_ptr<MockClientCommandBufferMockFlush> command_;
  std::unique_ptr<CommandBufferHelper> helper_;
  std::unique_ptr<MappedMemoryManager> manager_;
};

TEST_F(UploadMappedMemoryTest, StrictRetainsCpuAllocation) {
  int32_t id = -1;
  auto memory = Allocate(128, &id);
  ASSERT_FALSE(memory.empty());
  EXPECT_CALL(*command_, DestroyTransferBuffer(id)).Times(0);
  manager_->FreeUnused(true);
  ASSERT_EQ(manager_->num_chunks(), 1u);
  EXPECT_EQ(manager_->allocated_memory(), 1024u);
  manager_->Free(memory.data());
  EXPECT_CALL(*command_, DestroyTransferBuffer(id)).Times(1).RetiresOnSaturation();
  manager_->FreeUnused(true);
  EXPECT_EQ(manager_->num_chunks(), 0u);
  EXPECT_EQ(manager_->allocated_memory(), 0u);
}

TEST_F(UploadMappedMemoryTest, StrictRetainsPendingUntilCompleted) {
  int32_t id = -1;
  auto memory = Allocate(128, &id);
  ASSERT_FALSE(memory.empty());
  const auto token = helper_->InsertToken();
  manager_->FreePendingToken(memory.data(), token);
  ASSERT_FALSE(helper_->HasTokenPassed(token));
  EXPECT_CALL(*command_, DestroyTransferBuffer(id)).Times(0);
  manager_->FreeUnused(true);
  ASSERT_EQ(manager_->num_chunks(), 1u);
  EXPECT_FALSE(helper_->HasTokenPassed(token));
  command_->SetToken(token);
  EXPECT_CALL(*command_, DestroyTransferBuffer(id)).Times(1).RetiresOnSaturation();
  manager_->FreeUnused(true);
  EXPECT_EQ(manager_->num_chunks(), 0u);
}

TEST_F(UploadMappedMemoryTest, StrictReleasesOnlyCompletedChunkAndCanReallocate) {
  int32_t pending_id = -1, free_id = -1;
  auto pending = Allocate(128, &pending_id);
  auto unused = Allocate(1024, &free_id);
  ASSERT_FALSE(pending.empty());
  ASSERT_FALSE(unused.empty());
  ASSERT_NE(pending_id, free_id);
  const auto token = helper_->InsertToken();
  manager_->FreePendingToken(pending.data(), token);
  manager_->Free(unused.data());
  EXPECT_CALL(*command_, DestroyTransferBuffer(pending_id)).Times(0);
  EXPECT_CALL(*command_, DestroyTransferBuffer(free_id)).Times(1).RetiresOnSaturation();
  manager_->FreeUnused(true);
  ASSERT_EQ(manager_->num_chunks(), 1u);
  EXPECT_EQ(manager_->allocated_memory(), 1024u);
  command_->SetToken(token);
  EXPECT_CALL(*command_, DestroyTransferBuffer(pending_id)).Times(1).RetiresOnSaturation();
  manager_->FreeUnused(true);
  ASSERT_EQ(manager_->num_chunks(), 0u);
  int32_t next_id = -1;
  auto next = Allocate(128, &next_id);
  ASSERT_FALSE(next.empty());
  EXPECT_EQ(manager_->num_chunks(), 1u);
  manager_->Free(next.data());
}

TEST_F(UploadMappedMemoryTest, LegacyDefaultKeepsOrderedRetirementSemantics) {
  int32_t id = -1;
  auto memory = Allocate(128, &id);
  ASSERT_FALSE(memory.empty());
  const auto token = helper_->InsertToken();
  manager_->FreePendingToken(memory.data(), token);
  ASSERT_FALSE(helper_->HasTokenPassed(token));
  EXPECT_CALL(*command_, OrderingBarrier(_)).Times(1).RetiresOnSaturation();
  EXPECT_CALL(*command_, DestroyTransferBuffer(id)).Times(1).RetiresOnSaturation();
  manager_->FreeUnused();
  EXPECT_EQ(manager_->num_chunks(), 0u);
  EXPECT_FALSE(helper_->HasTokenPassed(token));
}
}  // namespace gpu
