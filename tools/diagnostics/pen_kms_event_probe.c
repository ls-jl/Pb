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
/*
 * Bounded owned-overlay experiment, never a compositor or production fallback.
 * Share production selection, fresh ownership and request construction; the
 * asynchronous lifetime below is diagnostic-only until backend integration.
 */
#define _GNU_SOURCE
#include "../../chromium/platform/pen-kms.c"
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <sys/mman.h>
#include <time.h>
#include <unistd.h>

struct buffer { uint32_t fb, handle; size_t size; void *map; };
struct flip {
    int fd;
    uint32_t crtc, sequence;
    uint64_t began, callback, timestamp;
    bool done, valid;
};
static volatile sig_atomic_t interrupted;
static void interrupt_probe(int value) { (void)value; interrupted = 1; }
static uint64_t monotonic_ns(void)
{
    struct timespec now;
    if (clock_gettime(CLOCK_MONOTONIC, &now)) return 0;
    return (uint64_t)now.tv_sec * 1000000000u + now.tv_nsec;
}
static bool number(const char *value, int minimum, int maximum, int *result)
{
    char *end = NULL;
    errno = 0;
    long parsed = strtol(value, &end, 10);
    if (errno || !*value || *end || parsed < minimum || parsed > maximum) return false;
    *result = parsed;
    return true;
}
static int create_buffer(struct pen_kms *kms, struct buffer *buffer, uint32_t color)
{
    struct drm_mode_create_dumb create = { .width = kms->width, .height = kms->height, .bpp = 32 };
    if (drmIoctl(kms->fd, DRM_IOCTL_MODE_CREATE_DUMB, &create)) return -1;
    buffer->handle = create.handle; buffer->size = create.size;
    uint32_t handles[4] = {create.handle}, pitches[4] = {create.pitch}, offsets[4] = {0};
    if (drmModeAddFB2(kms->fd, create.width, create.height, kms->format,
                      handles, pitches, offsets, &buffer->fb, 0)) return -1;
    struct drm_mode_map_dumb map = { .handle = create.handle };
    if (drmIoctl(kms->fd, DRM_IOCTL_MODE_MAP_DUMB, &map)) return -1;
    buffer->map = mmap(NULL, create.size, PROT_READ | PROT_WRITE, MAP_SHARED, kms->fd, map.offset);
    if (buffer->map == MAP_FAILED) { buffer->map = NULL; return -1; }
    for (uint32_t y = 0; y < create.height; ++y) {
        uint32_t *row = (uint32_t *)((char *)buffer->map + y * create.pitch);
        for (uint32_t x = 0; x < create.width; ++x) row[x] = color;
    }
    return 0;
}
static void flip_complete(int fd, unsigned int sequence, unsigned int seconds,
                          unsigned int useconds, unsigned int crtc, void *data)
{
    struct flip *flip = data;
    uint64_t now = monotonic_ns();
    if (flip->done) { flip->valid = false; return; }
    flip->done = true; flip->callback = now; flip->sequence = sequence;
    flip->timestamp = (uint64_t)seconds * 1000000000u + (uint64_t)useconds * 1000u;
    flip->valid = fd == flip->fd && crtc == flip->crtc && useconds < 1000000u &&
        now && now >= flip->began && flip->timestamp >= flip->began &&
        flip->timestamp <= now && now - flip->timestamp <= 100000000u;
}
static int wait_flip(struct flip *flip)
{
    drmEventContext context = { .version = 3, .page_flip_handler2 = flip_complete };
    const uint64_t deadline = flip->began + 2000000000u;
    while (!flip->done && !interrupted) {
        uint64_t now = monotonic_ns();
        if (!now || now >= deadline) { errno = ETIMEDOUT; return -1; }
        struct pollfd pollfd = { .fd = flip->fd, .events = POLLIN };
        int result = poll(&pollfd, 1, (int)((deadline - now + 999999u) / 1000000u));
        if (result < 0 && errno == EINTR) continue;
        if (result < 0) return -1;
        if (pollfd.revents & (POLLERR | POLLHUP | POLLNVAL)) { errno = EIO; return -1; }
        if ((pollfd.revents & POLLIN) && drmHandleEvent(flip->fd, &context)) return -1;
    }
    if (interrupted) { errno = EINTR; return -1; }
    if (!flip->valid) { errno = EPROTO; return -1; }
    return 0;
}
static int disable_owned(struct pen_kms *kms, const struct buffer *buffers)
{
    if (!kms->plane) return 0;
    drmModeObjectProperties *props = drmModeObjectGetProperties(kms->fd, kms->plane, DRM_MODE_OBJECT_PLANE);
    if (!props) return -1;
    uint64_t fb = UINT64_MAX, crtc = UINT64_MAX;
    for (uint32_t i = 0; i < props->count_props; ++i) {
        if (props->props[i] == kms->properties[PEN_FB]) fb = props->prop_values[i];
        if (props->props[i] == kms->properties[PEN_CRTC]) crtc = props->prop_values[i];
    }
    drmModeFreeObjectProperties(props);
    if (!fb && !crtc) { kms->current_fb = 0; return 0; }
    if (crtc != kms->crtc || !fb || (fb != buffers[0].fb && fb != buffers[1].fb)) {
        errno = EBUSY; return -1;
    }
    kms->current_fb = (uint32_t)fb;
    return pen_kms_disable(kms);
}
int main(int argc, char **argv)
{
    int width, height, x, y, frames;
    if (argc != 7 || strncmp(argv[1], "/dev/dri/card", 13) || !argv[1][13] ||
        strspn(argv[1] + 13, "0123456789") != strlen(argv[1] + 13) ||
        !number(argv[2], 64, 4096, &width) || !number(argv[3], 64, 4096, &height) ||
        !number(argv[4], 0, 4096, &x) || !number(argv[5], 0, 4096, &y) ||
        !number(argv[6], 3, 120, &frames)) return 2;
    int fd = open(argv[1], O_RDWR | O_CLOEXEC | O_NOFOLLOW);
    if (fd < 0) { perror("open DRM"); return 1; }
    struct pen_kms kms = { .fd = fd };
    struct buffer buffers[2] = {{0}};
    struct flip flip = {0};
    struct sigaction action = { .sa_handler = interrupt_probe };
    sigemptyset(&action.sa_mask); sigaction(SIGTERM, &action, NULL); sigaction(SIGINT, &action, NULL);
    int result = 1, saved_error = 0, blocking_count = 0, event_count = 0;
    uint64_t monotonic = 0, blocking_total = 0, blocking_max = 0;
    uint64_t submit_total = 0, submit_max = 0, completion_total = 0, completion_max = 0;
    uint64_t event_age_max = 0; uint32_t previous_sequence = 0;
    if (drmGetCap(fd, DRM_CAP_TIMESTAMP_MONOTONIC, &monotonic) || !monotonic) { errno = ENOTSUP; goto done; }
    if (pen_kms_open(&kms, fd, 0, width, height, x, y)) goto done;
    if (create_buffer(&kms, &buffers[0], 0xff102030u) ||
        create_buffer(&kms, &buffers[1], 0xff304050u)) goto done;
    for (int i = 0; i < frames && !interrupted; ++i) {
        uint64_t began = monotonic_ns();
        if (!began || pen_kms_present(&kms, buffers[i % 2].fb, -1)) goto done;
        uint64_t end = monotonic_ns();
        if (end < began) { errno = EIO; goto done; }
        uint64_t elapsed = end - began;
        blocking_total += elapsed; if (elapsed > blocking_max) blocking_max = elapsed;
        ++blocking_count;
    }
    for (int i = 0; i < frames && !interrupted; ++i) {
        uint32_t fb = buffers[0].fb == kms.current_fb ? buffers[1].fb : buffers[0].fb;
        drmModeAtomicReq *request = present_request(&kms, fb, -1);
        if (!request) goto done;
        flip = (struct flip){ .fd = fd, .crtc = kms.crtc, .began = monotonic_ns() };
        int ret = drmModeAtomicCommit(fd, request, DRM_MODE_ATOMIC_NONBLOCK | DRM_MODE_PAGE_FLIP_EVENT, &flip);
        uint64_t submitted = monotonic_ns();
        drmModeAtomicFree(request);
        if (ret) goto done;
        if (wait_flip(&flip)) goto done;
        if (event_count && (!((uint32_t)(flip.sequence - previous_sequence)) ||
            (uint32_t)(flip.sequence - previous_sequence) > 1000)) { errno = EPROTO; goto done; }
        previous_sequence = flip.sequence;
        /* Only the verified completion allows the old target to be reused. */
        kms.current_fb = fb;
        if (!submitted || submitted < flip.began || submitted > flip.callback) { errno = EIO; goto done; }
        uint64_t submit = submitted - flip.began, completion = flip.callback - flip.began;
        submit_total += submit; completion_total += completion;
        if (submit > submit_max) submit_max = submit;
        if (completion > completion_max) completion_max = completion;
        if (flip.callback - flip.timestamp > event_age_max) event_age_max = flip.callback - flip.timestamp;
        ++event_count;
    }
    if (interrupted || blocking_count != frames || event_count != frames) { errno = EINTR; goto done; }
    result = 0;
done:
    saved_error = result ? (errno ? errno : EIO) : 0;
    bool disabled = !disable_owned(&kms, buffers);
    if (!disabled) { result = 1; if (!saved_error) saved_error = errno ? errno : EIO; }
    if (disabled) for (int i = 0; i < 2; ++i) {
        if (buffers[i].map) munmap(buffers[i].map, buffers[i].size);
        if (buffers[i].fb) drmModeRmFB(fd, buffers[i].fb);
        if (buffers[i].handle) {
            struct drm_mode_destroy_dumb destroy = { .handle = buffers[i].handle };
            drmIoctl(fd, DRM_IOCTL_MODE_DESTROY_DUMB, &destroy);
        }
    }
    printf("{\"crtc\":%u,\"plane\":%u,\"blocking\":%d,\"events\":%d,\"disabled\":%s,\"error\":%d,"
        "\"blocking_mean_ms\":%.6f,\"blocking_max_ms\":%.6f,\"submit_mean_ms\":%.6f,\"submit_max_ms\":%.6f,"
        "\"completion_mean_ms\":%.6f,\"completion_max_ms\":%.6f,\"event_age_max_ms\":%.6f}\n",
        kms.crtc, kms.plane, blocking_count, event_count, disabled ? "true" : "false", saved_error,
        blocking_count ? (double)blocking_total/blocking_count/1e6 : 0, (double)blocking_max/1e6,
        event_count ? (double)submit_total/event_count/1e6 : 0, (double)submit_max/1e6,
        event_count ? (double)completion_total/event_count/1e6 : 0, (double)completion_max/1e6,
        (double)event_age_max/1e6);
    close(fd);
    return result;
}
