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
#include "DMABufCPUAccess.h"

#include <cassert>
#include <cstdio>
#include <fcntl.h>
#include <type_traits>
#include <unistd.h>
#include <vector>

using Pen::DRM::DMABufCPUAccess;

static_assert(!std::is_copy_constructible<DMABufCPUAccess>::value, "Access ownership is not copyable");
static_assert(!std::is_copy_assignable<DMABufCPUAccess>::value, "Access ownership is not copy assignable");
static_assert(!std::is_move_constructible<DMABufCPUAccess>::value, "Access ownership is not implicitly movable");
static_assert(!std::is_move_assignable<DMABufCPUAccess>::value, "Access ownership is not implicitly move assignable");

struct Call {
    int fd;
    uint64_t flags;
};

struct Synchronizer {
    std::vector<Call> calls;
    int startFailures { 0 };
    int endFailures { 0 };

    static int synchronize(int fd, uint64_t flags, void* data)
    {
        auto& self = *static_cast<Synchronizer*>(data);
        self.calls.push_back({ fd, flags });
        int& failures = flags & DMA_BUF_SYNC_END ? self.endFailures : self.startFailures;
        if (failures) {
            --failures;
            return flags & DMA_BUF_SYNC_END ? EBUSY : EIO;
        }
        return 0;
    }

    void expect(size_t index, int fd, uint64_t flags) const
    {
        assert(index < calls.size());
        assert(calls[index].fd == fd);
        assert(calls[index].flags == flags);
    }
};

static void testDirectionsAndIdempotence()
{
    for (uint64_t direction : { DMA_BUF_SYNC_READ, DMA_BUF_SYNC_WRITE, DMA_BUF_SYNC_RW }) {
        Synchronizer sync;
        {
            DMABufCPUAccess access(Synchronizer::synchronize, &sync);
            assert(!access.active() && !access.error());
            assert(access.finish());
            assert(sync.calls.empty());
            assert(access.begin(17, direction));
            assert(access.active() && !access.error());
            assert(access.begin(17, direction));
            assert(sync.calls.size() == 1);
            sync.expect(0, 17, DMA_BUF_SYNC_START | direction);
            assert(access.finish());
            assert(!access.active() && !access.error());
            assert(access.finish());
            assert(sync.calls.size() == 2);
            sync.expect(1, 17, DMA_BUF_SYNC_END | direction);
        }
        assert(sync.calls.size() == 2);
    }
}

static void testStartFailure()
{
    Synchronizer sync;
    sync.startFailures = 1;
    {
        DMABufCPUAccess access(Synchronizer::synchronize, &sync);
        assert(!access.begin(18, DMA_BUF_SYNC_READ));
        assert(!access.active() && access.error() == EIO);
        assert(access.finish());
        assert(sync.calls.size() == 1);
    }
    assert(sync.calls.size() == 1);
    sync.expect(0, 18, DMA_BUF_SYNC_START | DMA_BUF_SYNC_READ);

    sync.calls.clear();
    sync.startFailures = 1;
    {
        DMABufCPUAccess access(Synchronizer::synchronize, &sync);
        assert(!access.begin(19, DMA_BUF_SYNC_WRITE));
        assert(access.begin(19, DMA_BUF_SYNC_WRITE));
        assert(access.active() && !access.error());
    }
    assert(sync.calls.size() == 3);
    sync.expect(0, 19, DMA_BUF_SYNC_START | DMA_BUF_SYNC_WRITE);
    sync.expect(1, 19, DMA_BUF_SYNC_START | DMA_BUF_SYNC_WRITE);
    sync.expect(2, 19, DMA_BUF_SYNC_END | DMA_BUF_SYNC_WRITE);
}

static void testTransitions()
{
    Synchronizer sync;
    {
        DMABufCPUAccess access(Synchronizer::synchronize, &sync);
        assert(access.begin(20, DMA_BUF_SYNC_READ));
        assert(access.begin(20, DMA_BUF_SYNC_WRITE));
        assert(access.begin(21, DMA_BUF_SYNC_WRITE));
        assert(access.begin(22, DMA_BUF_SYNC_RW));
    }
    assert(sync.calls.size() == 8);
    sync.expect(0, 20, DMA_BUF_SYNC_START | DMA_BUF_SYNC_READ);
    sync.expect(1, 20, DMA_BUF_SYNC_END | DMA_BUF_SYNC_READ);
    sync.expect(2, 20, DMA_BUF_SYNC_START | DMA_BUF_SYNC_WRITE);
    sync.expect(3, 20, DMA_BUF_SYNC_END | DMA_BUF_SYNC_WRITE);
    sync.expect(4, 21, DMA_BUF_SYNC_START | DMA_BUF_SYNC_WRITE);
    sync.expect(5, 21, DMA_BUF_SYNC_END | DMA_BUF_SYNC_WRITE);
    sync.expect(6, 22, DMA_BUF_SYNC_START | DMA_BUF_SYNC_RW);
    sync.expect(7, 22, DMA_BUF_SYNC_END | DMA_BUF_SYNC_RW);
}

static void testEndFailureRetainsOwnership()
{
    Synchronizer sync;
    {
        DMABufCPUAccess access(Synchronizer::synchronize, &sync);
        assert(access.begin(23, DMA_BUF_SYNC_RW));
        sync.endFailures = 3;
        assert(!access.finish());
        assert(access.active() && access.error() == EBUSY);
        assert(!access.begin(24, DMA_BUF_SYNC_READ));
        assert(access.active() && access.error() == EBUSY);
        assert(!access.begin(23, DMA_BUF_SYNC_WRITE));
        assert(access.active() && access.error() == EBUSY);
        assert(sync.calls.size() == 4);
        for (size_t index = 1; index < 4; ++index)
            sync.expect(index, 23, DMA_BUF_SYNC_END | DMA_BUF_SYNC_RW);
        assert(access.begin(24, DMA_BUF_SYNC_READ));
        assert(access.active() && !access.error());
        sync.expect(4, 23, DMA_BUF_SYNC_END | DMA_BUF_SYNC_RW);
        sync.expect(5, 24, DMA_BUF_SYNC_START | DMA_BUF_SYNC_READ);
    }
    assert(sync.calls.size() == 7);
    sync.expect(6, 24, DMA_BUF_SYNC_END | DMA_BUF_SYNC_READ);
}

static void testReplacementStartFailure()
{
    Synchronizer sync;
    {
        DMABufCPUAccess access(Synchronizer::synchronize, &sync);
        assert(access.begin(28, DMA_BUF_SYNC_READ));
        sync.startFailures = 1;
        assert(!access.begin(29, DMA_BUF_SYNC_WRITE));
        assert(!access.active() && access.error() == EIO);
        assert(access.finish());
    }
    assert(sync.calls.size() == 3);
    sync.expect(0, 28, DMA_BUF_SYNC_START | DMA_BUF_SYNC_READ);
    sync.expect(1, 28, DMA_BUF_SYNC_END | DMA_BUF_SYNC_READ);
    sync.expect(2, 29, DMA_BUF_SYNC_START | DMA_BUF_SYNC_WRITE);
}

static void testSameAccessAfterEndFailure()
{
    Synchronizer sync;
    {
        DMABufCPUAccess access(Synchronizer::synchronize, &sync);
        assert(access.begin(25, DMA_BUF_SYNC_READ));
        sync.endFailures = 2;
        assert(!access.finish());
        assert(!access.begin(25, DMA_BUF_SYNC_READ));
        assert(access.active() && access.error() == EBUSY);
        assert(access.begin(25, DMA_BUF_SYNC_READ));
        assert(access.active() && !access.error());
    }
    assert(sync.calls.size() == 6);
    sync.expect(0, 25, DMA_BUF_SYNC_START | DMA_BUF_SYNC_READ);
    for (size_t index = 1; index < 4; ++index)
        sync.expect(index, 25, DMA_BUF_SYNC_END | DMA_BUF_SYNC_READ);
    sync.expect(4, 25, DMA_BUF_SYNC_START | DMA_BUF_SYNC_READ);
    sync.expect(5, 25, DMA_BUF_SYNC_END | DMA_BUF_SYNC_READ);
}

static void testDestructor()
{
    Synchronizer sync;
    {
        DMABufCPUAccess inactive(Synchronizer::synchronize, &sync);
    }
    assert(sync.calls.empty());
    {
        DMABufCPUAccess access(Synchronizer::synchronize, &sync);
        assert(access.begin(26, DMA_BUF_SYNC_WRITE));
        sync.endFailures = 1;
        assert(!access.finish());
    }
    assert(sync.calls.size() == 3);
    sync.expect(1, 26, DMA_BUF_SYNC_END | DMA_BUF_SYNC_WRITE);
    sync.expect(2, 26, DMA_BUF_SYNC_END | DMA_BUF_SYNC_WRITE);

    sync.calls.clear();
    {
        DMABufCPUAccess access(Synchronizer::synchronize, &sync);
        assert(access.begin(27, DMA_BUF_SYNC_RW));
        sync.endFailures = 2;
        assert(!access.finish());
    }
    assert(sync.calls.size() == 3);
    assert(sync.endFailures == 0);
    sync.expect(1, 27, DMA_BUF_SYNC_END | DMA_BUF_SYNC_RW);
    sync.expect(2, 27, DMA_BUF_SYNC_END | DMA_BUF_SYNC_RW);
}

static void testNegativeDescriptorsAndSystemFailure()
{
    Synchronizer sync;
    {
        DMABufCPUAccess access(Synchronizer::synchronize, &sync);
        assert(access.begin(-1, DMA_BUF_SYNC_READ));
        assert(access.active() && !access.error());
        assert(access.begin(-1, DMA_BUF_SYNC_WRITE));
        assert(access.finish());
        assert(!access.active() && !access.error());
        assert(access.begin(-1, DMA_BUF_SYNC_RW));
    }
    assert(sync.calls.empty());

    int descriptors[2];
    assert(!pipe(descriptors));
    {
        DMABufCPUAccess access;
        assert(!access.begin(descriptors[0], DMA_BUF_SYNC_READ));
        assert(!access.active() && access.error() == ENOTTY);
        assert(access.finish());
    }
    assert(fcntl(descriptors[0], F_GETFD) >= 0);
    assert(!close(descriptors[0]));
    assert(!close(descriptors[1]));
}

int main()
{
    testDirectionsAndIdempotence();
    testStartFailure();
    testTransitions();
    testEndFailureRetainsOwnership();
    testReplacementStartFailure();
    testSameAccessAfterEndFailure();
    testDestructor();
    testNegativeDescriptorsAndSystemFailure();
    std::puts("DMA-BUF CPU access: directions, START/END faults, ownership, retries and destructor passed");
}
