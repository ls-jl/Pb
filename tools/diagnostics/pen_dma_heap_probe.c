/* SPDX-License-Identifier: GPL-2.0-only */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <linux/dma-buf.h>
#include <linux/dma-heap.h>
#include <signal.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <unistd.h>
#include <dirent.h>
#include <poll.h>
#include <xf86drm.h>
#include <xf86drmMode.h>
#include <drm_fourcc.h>

static void require(bool okay, const char *stage)
{
    if (okay) return;
    fprintf(stderr, "{\"heap_probe_failed\":\"%s\",\"errno\":%d}\n", stage, errno);
    exit(1);
}

static int fd_count(void)
{
    DIR *directory = opendir("/proc/self/fd");
    require(directory != NULL, "fd_census");
    int count = 0;
    struct dirent *entry;
    while ((entry = readdir(directory)))
        if (entry->d_name[0] != '.') ++count;
    closedir(directory);
    return count;
}

static void sync_buffer(int fd, uint64_t flags)
{
    struct dma_buf_sync access = {.flags = flags};
    require(!ioctl(fd, DMA_BUF_IOCTL_SYNC, &access), "cpu_sync");
}

static int allocation(int heap, size_t bytes)
{
    struct dma_heap_allocation_data data = {.len = bytes, .fd_flags = O_RDWR | O_CLOEXEC};
    require(!ioctl(heap, DMA_HEAP_IOCTL_ALLOC, &data), "allocate");
    require(data.fd <= INT32_MAX && (fcntl(data.fd, F_GETFD) & FD_CLOEXEC), "exported_fd");
    return (int)data.fd;
}

static void expect_stage(const char *stage)
{
    printf("{\"heap_hold\":\"%s\",\"pid\":%ld}\n", stage, (long)getpid());
    fflush(stdout);
    char next;
    ssize_t size;
    do { size = read(STDIN_FILENO, &next, 1); } while (size < 0 && errno == EINTR);
    require(size == 1 && next == 'n', "hold_control");
}

static void import_round(int heap)
{
    const size_t len = 64 * 64 * 4;
    int card = open("/dev/dri/card0", O_RDWR | O_CLOEXEC | O_NOFOLLOW);
    struct stat info;
    require(card >= 0 && !fstat(card, &info) && S_ISCHR(info.st_mode), "real_drm_card");
    int fd = allocation(heap, len), duplicate = -1;
    uint32_t handles[4] = {0}, strides[4] = {256}, offsets[4] = {0}, fb = 0;
    unsigned char *data = mmap(NULL, len, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
    require(data != MAP_FAILED, "import_source_map");
    sync_buffer(fd, DMA_BUF_SYNC_START | DMA_BUF_SYNC_WRITE);
    for (size_t i = 0; i < len; ++i) data[i] = (unsigned char)(i * 31 + 7);
    sync_buffer(fd, DMA_BUF_SYNC_END | DMA_BUF_SYNC_WRITE);
    require(!drmPrimeFDToHandle(card, fd, &handles[0]), "drm_prime_import");
    require(!drmPrimeHandleToFD(card, handles[0], DRM_CLOEXEC | DRM_RDWR, &duplicate), "drm_prime_export");
    require(!drmModeAddFB2(card, 64, 64, DRM_FORMAT_XRGB8888, handles, strides, offsets, &fb, 0), "drm_framebuffer_registration");
    require(!close(fd), "import_source_fd_close");
    unsigned char *copy = mmap(NULL, len, PROT_READ, MAP_SHARED, duplicate, 0);
    require(copy != MAP_FAILED, "reexport_map");
    sync_buffer(duplicate, DMA_BUF_SYNC_START | DMA_BUF_SYNC_READ);
    for (size_t i = 0; i < len; ++i) require(copy[i] == (unsigned char)(i * 31 + 7), "reexport_pattern");
    sync_buffer(duplicate, DMA_BUF_SYNC_END | DMA_BUF_SYNC_READ);
    require(!munmap(copy, len) && !munmap(data, len), "import_maps_release");
    require(!drmModeRmFB(card, fb), "framebuffer_release");
    struct drm_gem_close gem = {.handle = handles[0]};
    require(!drmIoctl(card, DRM_IOCTL_GEM_CLOSE, &gem), "drm_gem_release");
    require(!close(duplicate) && !close(card), "import_fds_release");
}

int main(int argc, char **argv)
{
    bool lease = argc == 3 && !strcmp(argv[1], "lease");
    require(lease || (argc == 2 && (!strcmp(argv[1], "selftest") || !strcmp(argv[1], "hold"))), "arguments");
    long seconds = 0;
    if (lease) {
        char *end = NULL;
        errno = 0;
        seconds = strtol(argv[2], &end, 10);
        require(!errno && argv[2][0] && end && !*end && seconds >= 15 && seconds <= 900, "lease_deadline");
    }
    alarm(lease ? (unsigned int)seconds : 30);
    const size_t page = (size_t)sysconf(_SC_PAGESIZE), len = page * 4;
    require(page == 4096, "measured_page_size");
    int heap = open("/dev/dma_heap/system", O_RDWR | O_CLOEXEC | O_NOFOLLOW);
    struct stat info;
    require(heap >= 0 && !fstat(heap, &info) && S_ISCHR(info.st_mode), "real_heap");
    if (lease) {
        printf("{\"heap_lease\":\"ready\",\"pid\":%ld,\"timeout_seconds\":%ld}\n", (long)getpid(), seconds);
        fflush(stdout);
        struct pollfd input = {.fd = STDIN_FILENO, .events = POLLIN | POLLHUP};
        int ready;
        do { ready = poll(&input, 1, -1); } while (ready < 0 && errno == EINTR);
        char command = 0;
        bool stopped = ready == 1 && (input.revents & POLLIN) && read(STDIN_FILENO, &command, 1) == 1 && command == 's';
        require(!close(heap), "lease_close");
        puts("{\"heap_lease\":\"released\"}");
        return stopped ? 0 : 2;
    }
    int before = fd_count();
    const struct dma_heap_allocation_data invalid[] = {
        {.len = 0, .fd_flags = O_RDWR}, {.len = UINT64_MAX, .fd_flags = O_RDWR},
        {.len = 4096, .fd = 1}, {.len = 4096, .fd_flags = O_ACCMODE},
        {.len = 4096, .fd_flags = O_RDWR, .heap_flags = 1},
    };
    for (size_t i = 0; i < sizeof(invalid) / sizeof(invalid[0]); ++i) {
        struct dma_heap_allocation_data bad = invalid[i];
        errno = 0;
        require(ioctl(heap, DMA_HEAP_IOCTL_ALLOC, &bad) == -1 && errno == EINVAL, "invalid_allocation");
    }
    struct dma_heap_allocation_data *readonly = mmap(NULL, page, PROT_READ | PROT_WRITE,
                                                    MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
    require(readonly != MAP_FAILED, "readonly_argument");
    *readonly = (struct dma_heap_allocation_data){.len = 4096, .fd_flags = O_RDWR | O_CLOEXEC};
    require(!mprotect(readonly, page, PROT_READ), "readonly_protect");
    for (int i = 0; i < 16; ++i) {
        errno = 0;
        require(ioctl(heap, DMA_HEAP_IOCTL_ALLOC, readonly) == -1 && errno == EFAULT, "output_efault");
    }
    require(!munmap(readonly, page) && fd_count() == before, "efault_fd_release");
    for (int round = 0; round < 8; ++round) {
        int fd = allocation(heap, page * 3 + 17);
        require(!fstat(fd, &info) && (size_t)info.st_size == len, "aligned_size");
        unsigned char *data = mmap(NULL, len, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
        require(data != MAP_FAILED, "buffer_map");
        sync_buffer(fd, DMA_BUF_SYNC_START | DMA_BUF_SYNC_RW);
        for (size_t i = 0; i < len; ++i) require(data[i] == 0, "zeroed_pages");
        for (size_t i = 0; i < len; ++i) data[i] = (unsigned char)(i * 17 + round);
        sync_buffer(fd, DMA_BUF_SYNC_END | DMA_BUF_SYNC_RW);
        unsigned char *offset = mmap(NULL, page, PROT_READ, MAP_SHARED, fd, page);
        require(offset != MAP_FAILED, "offset_map");
        sync_buffer(fd, DMA_BUF_SYNC_START | DMA_BUF_SYNC_READ);
        for (size_t i = 0; i < page; ++i)
            require(offset[i] == (unsigned char)((i + page) * 17 + round), "offset_pixels");
        sync_buffer(fd, DMA_BUF_SYNC_END | DMA_BUF_SYNC_READ);
        require(!munmap(offset, page), "offset_unmap");
        errno = 0;
        require(mmap(NULL, page, PROT_READ, MAP_SHARED, fd, len) == MAP_FAILED && errno == EINVAL,
                "out_of_range_map");
        require(!munmap(data, len) && !close(fd), "buffer_release");
    }
    import_round(heap);
    require(fd_count() == before, "final_fd_census");
    puts("{\"heap_selftest\":\"passed\",\"rounds\":8,\"efault_rounds\":16,\"dma_import_tested\":true,\"plane_committed\":false}");
    fflush(stdout);
    if (!strcmp(argv[1], "selftest")) { close(heap); return 0; }

    int fd = allocation(heap, page);
    void *mapping = mmap(NULL, page, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
    require(mapping != MAP_FAILED, "hold_map");
    expect_stage("heap_and_buffer_fds");
    require(!close(heap), "close_heap");
    expect_stage("buffer_fd_and_mapping");
    require(!close(fd), "close_buffer_fd");
    expect_stage("mapping_only");
    int control[2];
    require(!pipe2(control, O_CLOEXEC), "child_control");
    pid_t child = fork();
    require(child >= 0, "child_fork");
    if (!child) {
        alarm(20); close(control[1]);
        char done;
        ssize_t size;
        do { size = read(control[0], &done, 1); } while (size < 0 && errno == EINTR);
        _exit(size == 1 && !munmap(mapping, page) ? 0 : 1);
    }
    close(control[0]);
    require(!munmap(mapping, page), "parent_unmap");
    expect_stage("child_mapping_only");
    require(write(control[1], "n", 1) == 1 && !close(control[1]), "child_release");
    int status = 0;
    require(waitpid(child, &status, 0) == child && WIFEXITED(status) && !WEXITSTATUS(status), "child_exit");
    puts("{\"heap_hold\":\"released\"}");
    return 0;
}
