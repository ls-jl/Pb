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
/* Actual shim; only vendor symbols and allocation/close boundaries are faked. */
#define _GNU_SOURCE
#include <assert.h>
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

struct gbm_device { int fd; };
struct gbm_device *gbm_create_device(int fd);
int gbm_device_get_fd(struct gbm_device *device);
void gbm_device_destroy(struct gbm_device *device);

enum { DEVICE_COUNT = 128, THREAD_COUNT = 16, ISSUED_COUNT = 256 };
static struct gbm_device devices[DEVICE_COUNT];
static struct {
    int fd;
    struct gbm_device *device;
    int closed;
} issued[ISSUED_COUNT];
static atomic_uint allocations, create_calls, get_calls, destroy_calls;
static atomic_uint resolved_create, resolved_get, resolved_destroy;
static atomic_int fail_allocation, fail_create, fail_get;
static unsigned created, issued_count;
static pthread_mutex_t vendor_lock = PTHREAD_MUTEX_INITIALIZER;
static int parent_fd;
static const char *scenario;

void *__real_malloc(size_t size);
void __real_free(void *pointer);
int __real_close(int fd);

void *__wrap_malloc(size_t size)
{
    if (atomic_exchange(&fail_allocation, 0)) {
        errno = ENOMEM;
        return NULL;
    }
    void *pointer = __real_malloc(size);
    if (pointer)
        atomic_fetch_add(&allocations, 1);
    return pointer;
}

void __wrap_free(void *pointer)
{
    if (pointer)
        assert(atomic_fetch_sub(&allocations, 1) > 0);
    __real_free(pointer);
}

int __wrap_close(int fd)
{
    /* The shim must never close a caller descriptor, even during failures. */
    assert(fd != parent_fd);
    assert(!pthread_mutex_lock(&vendor_lock));
    for (unsigned i = issued_count; i > 0; --i) {
        if (issued[i - 1].fd == fd && !issued[i - 1].closed) {
            assert(fcntl(fd, F_GETFD) >= 0);
            issued[i - 1].closed = 1;
            int result = __real_close(fd);
            assert(!pthread_mutex_unlock(&vendor_lock));
            return result;
        }
    }
    /* Includes a duplicate close, an unissued fd, or another caller fd. */
    abort();
}

static struct gbm_device *vendor_create(int fd)
{
    atomic_fetch_add(&create_calls, 1);
    assert(fd == parent_fd && fcntl(fd, F_GETFD) >= 0);
    if (atomic_exchange(&fail_create, 0)) {
        errno = EIO;
        return NULL;
    }
    assert(!pthread_mutex_lock(&vendor_lock));
    assert(created < DEVICE_COUNT / 2);
    struct gbm_device *device = &devices[created++];
    device->fd = fd;
    assert(!pthread_mutex_unlock(&vendor_lock));
    return device;
}

static int vendor_get(struct gbm_device *device)
{
    atomic_fetch_add(&get_calls, 1);
    assert(device && device->fd == parent_fd);
    if (atomic_exchange(&fail_get, 0)) {
        errno = EMFILE;
        return -1;
    }
    if (!strcmp(scenario, "concurrent_fallback")) {
        /* Widen first-miss contention without a barrier inside the vendor:
         * a correct shim permits only one thread to enter this call. */
        struct timespec delay = { 0, 10000000 };
        while (nanosleep(&delay, &delay) && errno == EINTR) {}
    }
    assert(!pthread_mutex_lock(&vendor_lock));
    assert(issued_count < ISSUED_COUNT);
    int fd = fcntl(device->fd, F_DUPFD_CLOEXEC, 3);
    assert(fd >= 0);
    issued[issued_count].fd = fd;
    issued[issued_count].device = device;
    issued[issued_count++].closed = 0;
    assert(!pthread_mutex_unlock(&vendor_lock));
    return fd;
}

static void vendor_destroy(struct gbm_device *device)
{
    atomic_fetch_add(&destroy_calls, 1);
    assert(device && fcntl(device->fd, F_GETFD) >= 0);
    assert(!pthread_mutex_lock(&vendor_lock));
    /* Preserve the old ordering: owned fallback remains valid during destroy. */
    for (unsigned i = 0; i < issued_count; ++i) {
        if (issued[i].device == device && !issued[i].closed)
            assert(fcntl(issued[i].fd, F_GETFD) >= 0);
    }
    assert(!pthread_mutex_unlock(&vendor_lock));
}

void *__wrap_dlsym(void *handle, const char *name)
{
    assert(handle == RTLD_NEXT);
    if (!strcmp(name, "gbm_create_device")) {
        atomic_fetch_add(&resolved_create, 1);
        return !strcmp(scenario, "missing_create") ? NULL : (void *)vendor_create;
    }
    if (!strcmp(name, "gbm_device_get_fd")) {
        atomic_fetch_add(&resolved_get, 1);
        return !strcmp(scenario, "missing_get") ? NULL : (void *)vendor_get;
    }
    if (!strcmp(name, "gbm_device_destroy")) {
        atomic_fetch_add(&resolved_destroy, 1);
        return (!strcmp(scenario, "missing_destroy") ||
            !strcmp(scenario, "concurrent_missing_destroy")) ? NULL : (void *)vendor_destroy;
    }
    abort();
}

static void assert_closed(int fd)
{
    errno = 0;
    assert(fcntl(fd, F_GETFD) == -1 && errno == EBADF);
}

static void overflow(void)
{
    struct gbm_device *wrapped[32];
    int fallback[32];
    for (unsigned i = 0; i < 32; ++i) {
        wrapped[i] = gbm_create_device(parent_fd);
        assert(wrapped[i]);
        assert(gbm_device_get_fd(wrapped[i]) == parent_fd);
        fallback[i] = gbm_device_get_fd(&devices[64 + i]);
        assert(fallback[i] >= 0 && fallback[i] != parent_fd);
        assert(fcntl(fallback[i], F_GETFD) & FD_CLOEXEC);
    }
    assert(atomic_load(&allocations) == 64);
    for (unsigned i = 0; i < 32; ++i) {
        for (unsigned repeat = 0; repeat < 3; ++repeat) {
            assert(gbm_device_get_fd(wrapped[i]) == parent_fd);
            assert(gbm_device_get_fd(&devices[64 + i]) == fallback[i]);
        }
    }
    assert(atomic_load(&get_calls) == 32);
    /* Remove alternating entries to exercise head, middle and tail unlinking. */
    for (unsigned parity = 0; parity < 2; ++parity) {
        for (unsigned i = parity; i < 32; i += 2) {
            gbm_device_destroy(wrapped[i]);
            gbm_device_destroy(&devices[64 + i]);
            assert_closed(fallback[i]);
            assert(fcntl(parent_fd, F_GETFD) >= 0);
        }
    }
    assert(atomic_load(&destroy_calls) == 64);
    /* A recycled opaque address must not retain its retired fd entry. */
    unsigned before = atomic_load(&get_calls);
    int fd = gbm_device_get_fd(&devices[64]);
    assert(fd >= 0 && atomic_load(&get_calls) == before + 1);
    gbm_device_destroy(&devices[64]);
    assert_closed(fd);
}

static pthread_barrier_t start;
static int results[THREAD_COUNT];
static struct gbm_device *thread_devices[THREAD_COUNT];

static void *parallel_call(void *argument)
{
    unsigned index = (unsigned)(uintptr_t)argument;
    int result = pthread_barrier_wait(&start);
    assert(result == 0 || result == PTHREAD_BARRIER_SERIAL_THREAD);
    if (!strcmp(scenario, "concurrent_create")) {
        thread_devices[index] = gbm_create_device(parent_fd);
        assert(thread_devices[index]);
        results[index] = gbm_device_get_fd(thread_devices[index]);
        assert(results[index] == parent_fd);
    } else if (!strcmp(scenario, "concurrent_destroy")) {
        gbm_device_destroy(&devices[64 + index]);
    } else if (!strcmp(scenario, "concurrent_missing_destroy")) {
        errno = 0;
        assert(!gbm_create_device(parent_fd) && errno == ENOSYS);
        errno = 0;
        assert(gbm_device_get_fd(&devices[64]) == -1 && errno == ENOSYS);
        errno = 0;
        gbm_device_destroy(&devices[64]);
        assert(errno == ENOSYS);
    } else {
        results[index] = gbm_device_get_fd(&devices[64]);
        assert(results[index] >= 0);
    }
    return NULL;
}

static void concurrent(void)
{
    pthread_t threads[THREAD_COUNT];
    assert(!pthread_barrier_init(&start, NULL, THREAD_COUNT));
    for (unsigned i = 0; i < THREAD_COUNT; ++i)
        assert(!pthread_create(&threads[i], NULL, parallel_call, (void *)(uintptr_t)i));
    for (unsigned i = 0; i < THREAD_COUNT; ++i)
        assert(!pthread_join(threads[i], NULL));
    assert(!pthread_barrier_destroy(&start));
    if (!strcmp(scenario, "concurrent_create")) {
        assert(atomic_load(&create_calls) == THREAD_COUNT);
        assert(atomic_load(&get_calls) == 0);
        for (unsigned i = 0; i < THREAD_COUNT; ++i)
            gbm_device_destroy(thread_devices[i]);
    } else if (!strcmp(scenario, "concurrent_destroy")) {
        assert(atomic_load(&destroy_calls) == THREAD_COUNT);
    } else if (!strcmp(scenario, "concurrent_missing_destroy")) {
        assert(atomic_load(&create_calls) == 0 && atomic_load(&get_calls) == 0);
        assert(atomic_load(&destroy_calls) == 0 && issued_count == 0);
    } else {
        assert(atomic_load(&get_calls) == 1 && issued_count == 1);
        for (unsigned i = 0; i < THREAD_COUNT; ++i)
            assert(results[i] == results[0]);
        gbm_device_destroy(&devices[64]);
        assert_closed(results[0]);
    }
}

static void allocation_failure(void)
{
    atomic_store(&fail_allocation, 1);
    errno = 0;
    assert(!gbm_create_device(parent_fd) && errno == ENOMEM);
    assert(atomic_load(&create_calls) == 0 && atomic_load(&allocations) == 0);

    /* Allocation failure after exceeding the old capacity must fail closed. */
    struct gbm_device *wrapped[16];
    for (unsigned i = 0; i < 16; ++i) {
        wrapped[i] = gbm_create_device(parent_fd);
        assert(wrapped[i]);
    }
    atomic_store(&fail_allocation, 1);
    errno = 0;
    assert(!gbm_create_device(parent_fd) && errno == ENOMEM);
    assert(atomic_load(&create_calls) == 16 && atomic_load(&allocations) == 16);
    atomic_store(&fail_allocation, 1);
    errno = 0;
    assert(gbm_device_get_fd(&devices[64]) == -1 && errno == ENOMEM);
    assert(atomic_load(&get_calls) == 0 && issued_count == 0);
    assert(atomic_load(&allocations) == 16);
    int fd = gbm_device_get_fd(&devices[64]);
    assert(fd >= 0 && atomic_load(&get_calls) == 1);
    /* Cached hits require no new allocation, including borrowed entries. */
    atomic_store(&fail_allocation, 1);
    assert(gbm_device_get_fd(&devices[64]) == fd);
    assert(gbm_device_get_fd(wrapped[15]) == parent_fd);
    assert(atomic_exchange(&fail_allocation, 0) == 1);
    gbm_device_destroy(&devices[64]);
    assert_closed(fd);
    for (unsigned i = 0; i < 16; ++i)
        gbm_device_destroy(wrapped[i]);
}

static void vendor_failure(void)
{
    atomic_store(&fail_create, 1);
    errno = 0;
    assert(!gbm_create_device(parent_fd) && errno == EIO);
    assert(atomic_load(&allocations) == 0 && atomic_load(&destroy_calls) == 0);
    atomic_store(&fail_get, 1);
    errno = 0;
    assert(gbm_device_get_fd(&devices[64]) == -1 && errno == EMFILE);
    assert(atomic_load(&allocations) == 0 && issued_count == 0);
    int fd = gbm_device_get_fd(&devices[64]);
    assert(fd >= 0 && atomic_load(&get_calls) == 2);
    gbm_device_destroy(&devices[64]);
    assert_closed(fd);
    struct gbm_device *device = gbm_create_device(parent_fd);
    assert(device && gbm_device_get_fd(device) == parent_fd);
    gbm_device_destroy(device);
}

static void missing_symbol(void)
{
    for (unsigned repeat = 0; repeat < 3; ++repeat) {
        errno = 0;
        if (!strcmp(scenario, "missing_create")) {
            assert(!gbm_create_device(parent_fd) && errno == ENOSYS);
            int fd = gbm_device_get_fd(&devices[64]);
            assert(fd >= 0);
            gbm_device_destroy(&devices[64]);
            assert_closed(fd);
        } else if (!strcmp(scenario, "missing_get")) {
            assert(gbm_device_get_fd(&devices[64]) == -1 && errno == ENOSYS);
            struct gbm_device *device = gbm_create_device(parent_fd);
            assert(device && gbm_device_get_fd(device) == parent_fd);
            gbm_device_destroy(device);
        } else {
            assert(!gbm_create_device(parent_fd) && errno == ENOSYS);
            errno = 0;
            assert(gbm_device_get_fd(&devices[64]) == -1 && errno == ENOSYS);
            errno = 0;
            gbm_device_destroy(&devices[64]);
            assert(errno == ENOSYS);
            assert(atomic_load(&create_calls) == 0 && atomic_load(&get_calls) == 0);
        }
        assert(atomic_load(&allocations) == 0);
    }
}

int main(int argc, char **argv)
{
    assert(argc == 2);
    scenario = argv[1];
    parent_fd = open("/dev/null", O_RDONLY | O_CLOEXEC);
    assert(parent_fd >= 0);
    for (unsigned i = 0; i < DEVICE_COUNT; ++i)
        devices[i].fd = parent_fd;
    if (!strcmp(scenario, "overflow"))
        overflow();
    else if (!strncmp(scenario, "concurrent_", strlen("concurrent_")))
        concurrent();
    else if (!strcmp(scenario, "allocation_failure"))
        allocation_failure();
    else if (!strcmp(scenario, "vendor_failure"))
        vendor_failure();
    else if (!strncmp(scenario, "missing_", strlen("missing_")))
        missing_symbol();
    else
        abort();
    assert(atomic_load(&resolved_create) == 1);
    assert(atomic_load(&resolved_get) == 1);
    assert(atomic_load(&resolved_destroy) == 1);
    assert(atomic_load(&allocations) == 0);
    for (unsigned i = 0; i < issued_count; ++i) {
        assert(issued[i].closed);
        assert_closed(issued[i].fd);
    }
    assert(fcntl(parent_fd, F_GETFD) >= 0);
    assert(!__real_close(parent_fd));
    return 0;
}
