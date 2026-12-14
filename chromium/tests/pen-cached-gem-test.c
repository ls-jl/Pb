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
#define _GNU_SOURCE
#include <assert.h>
#include <fcntl.h>
#include <stdarg.h>
#include <stdio.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>
static int test_open(const char *, int, ...);
static int test_ioctl(int, unsigned long, ...);
static int test_close(int);
static int test_fstat(int, struct stat *);
static void *test_mmap(void *, size_t, int, int, int, off_t);
static int test_munmap(void *, size_t);
static long test_sysconf(int);
#define open test_open
#define ioctl test_ioctl
#define close test_close
#define fstat test_fstat
#define mmap test_mmap
#define munmap test_munmap
#define sysconf test_sysconf
#include "../platform/pen-cached-gem.c"
#undef open
#undef ioctl
#undef close
#undef fstat
#undef mmap
#undef munmap
#undef sysconf

enum fault { NONE, OPEN, VERSION, NAME, CREATE, HANDLE, SIZE, PRIME, NO_FD,
    STAT, SHORT, MAP_OFFSET, UNALIGNED, HUGE_OFFSET, MMAP, PAGE, INTERRUPTED };
static enum fault fault;
static unsigned opened, devices_closed, primes_closed, mapped, unmapped, calls;
static uint8_t pixels[16384];
static int test_open(const char *path, int flags, ...)
{
    assert(!strcmp(path, "/dev/dri/card3") && flags == (O_RDWR | O_CLOEXEC | O_NOFOLLOW));
    ++opened;
    if (fault == OPEN) { errno = EACCES; return -1; }
    return 101;
}
static int test_ioctl(int fd, unsigned long request, ...)
{
    assert(fd == 101 && !devices_closed);
    va_list ap;
    va_start(ap, request);
    void *arg = va_arg(ap, void *);
    va_end(ap);
    ++calls;
    if (request == DRM_IOCTL_VERSION) {
        assert(calls == 1);
        if (fault == VERSION) { errno = EIO; return -1; }
        struct drm_version *version = arg;
        assert(version->name_len == 31);
        memcpy(version->name, fault == NAME ? "notchips" : "rockchip", 8);
        version->name_len = 8;
    } else if (request == PEN_GEM_CREATE) {
        assert(calls == 2);
        struct pen_gem_create *create = arg;
        assert(create->size == sizeof(pixels) && create->flags == 34 && !create->handle);
        if (fault == CREATE || fault == INTERRUPTED) { errno = fault == CREATE ? ENOMEM : EINTR; return -1; }
        create->handle = fault == HANDLE ? 0 : 23;
        if (fault == SIZE) create->size = 4096;
    } else if (request == DRM_IOCTL_PRIME_HANDLE_TO_FD) {
        assert(calls == 3);
        struct drm_prime_handle *prime = arg;
        assert(prime->handle == 23 && prime->flags == (DRM_CLOEXEC | DRM_RDWR) && prime->fd == -1);
        if (fault == PRIME) { errno = EIO; return -1; }
        prime->fd = fault == NO_FD ? -1 : 102;
    } else {
        assert(request == PEN_GEM_MAP && calls == 4);
        struct pen_gem_map *map = arg;
        assert(map->handle == 23 && !map->pad && !map->offset);
        if (fault == MAP_OFFSET) { errno = EIO; return -1; }
        map->offset = fault == UNALIGNED ? 1 : fault == HUGE_OFFSET ? UINT64_MAX : 65536;
    }
    return 0;
}
static int test_fstat(int fd, struct stat *st)
{
    assert(fd == 102 && !primes_closed);
    if (fault == STAT) { errno = EIO; return -1; }
    st->st_size = fault == SHORT ? 4096 : sizeof(pixels);
    return 0;
}
static void *test_mmap(void *address, size_t bytes, int prot, int flags, int fd, off_t offset)
{
    assert(!address && bytes == sizeof(pixels) && prot == (PROT_READ | PROT_WRITE) &&
        flags == MAP_SHARED && fd == 101 && offset == 65536 && !mapped);
    if (fault == MMAP) { errno = ENOMEM; return MAP_FAILED; }
    ++mapped;
    return pixels;
}
static int test_munmap(void *address, size_t bytes)
{
    assert(address == pixels && bytes == sizeof(pixels) && mapped == 1 && !unmapped &&
        !primes_closed && !devices_closed);
    ++unmapped;
    return 0;
}
static int test_close(int fd)
{
    assert(fd == 101 || fd == 102);
    if (fd == 102) { assert(!primes_closed && !devices_closed); ++primes_closed; }
    else { assert(!devices_closed); ++devices_closed; }
    return 0;
}
static long test_sysconf(int name)
{ assert(name == _SC_PAGESIZE); return fault == PAGE ? 8191 : 4096; }
static void reset(enum fault next)
{ fault = next; opened = devices_closed = primes_closed = mapped = unmapped = calls = 0; }
int main(void)
{
    pen_cached_gem_destroy(NULL);
    assert(!unsetenv("CHROMIUM_DRM_DEVICE"));
    assert(!pen_cached_gem_create(64,64) && !opened);
    assert(!setenv("CHROMIUM_DRM_DEVICE", "/dev/dri/renderD128", 1));
    assert(!pen_cached_gem_create(64,64) && !opened);
    assert(!setenv("CHROMIUM_DRM_DEVICE", "/dev/dri/card3", 1));
    const uint32_t invalid[][2] = { {0,64}, {64,0}, {15,64}, {64,4097}, {UINT32_MAX,64}, {4096,257} };
    for (unsigned i = 0; i < sizeof(invalid)/sizeof(invalid[0]); ++i) {
        reset(NONE);
        assert(!pen_cached_gem_create(invalid[i][0], invalid[i][1]) && !opened);
    }
    reset(NONE);
    struct pen_cached_gem *buffer = pen_cached_gem_create(64,64);
    assert(buffer && buffer->fd == 102 && buffer->device == 101 && buffer->pixels == pixels &&
        buffer->pitch == 256 && buffer->bytes == sizeof(pixels) && !devices_closed && !primes_closed);
    pen_cached_gem_destroy(buffer);
    assert(devices_closed == 1 && primes_closed == 1 && mapped == 1 && unmapped == 1);
    for (enum fault next = OPEN; next <= INTERRUPTED; ++next) {
        reset(next);
        assert(!pen_cached_gem_create(64,64));
        assert(!mapped && !unmapped);
        assert(devices_closed == (unsigned)(next != OPEN && next != PAGE));
        assert(primes_closed == (unsigned)(next >= STAT && next <= MMAP));
        if (next == INTERRUPTED) assert(calls == 2 && errno == EINTR);
    }
    puts("Actual cached GEM allocator failure/namespace/export/map cleanup passes ASan/UBSan");
    return 0;
}
