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
 * Capture an explicitly retained cooperative Weston scanout, not a CDP image.
 */
#define _GNU_SOURCE
#include "pen-capture.h"
#include <errno.h>
#include <fcntl.h>
#include <linux/dma-buf.h>
#include <png.h>
#include <stdbool.h>
#include <stdint.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>
#include <drm_fourcc.h>
#include <xf86drmMode.h>

static int exchange(int socket, struct pen_capture_message *message, int *prime)
{
    if (send(socket, message, sizeof(*message), MSG_NOSIGNAL) != sizeof(*message)) return -1;
    struct iovec io = { .iov_base = message, .iov_len = sizeof(*message) };
    union { struct cmsghdr alignment; char bytes[CMSG_SPACE(sizeof(int))]; } control = { 0 };
    struct msghdr header = { .msg_iov = &io, .msg_iovlen = 1,
        .msg_control = control.bytes, .msg_controllen = sizeof(control.bytes) };
    ssize_t size = recvmsg(socket, &header, MSG_CMSG_CLOEXEC);
    int received = -1;
    unsigned received_count = 0;
    bool invalid_control = false;
    for (struct cmsghdr *item = CMSG_FIRSTHDR(&header); item; item = CMSG_NXTHDR(&header, item)) {
        if (item->cmsg_level != SOL_SOCKET || item->cmsg_type != SCM_RIGHTS ||
            item->cmsg_len < CMSG_LEN(sizeof(int)) || (item->cmsg_len - CMSG_LEN(0)) % sizeof(int)) {
            invalid_control = true; continue;
        }
        for (size_t i = 0; i < (item->cmsg_len - CMSG_LEN(0)) / sizeof(int); ++i) {
            int fd; memcpy(&fd, (char *)CMSG_DATA(item) + i * sizeof(int), sizeof(fd));
            if (!received_count++) received = fd;
            else close(fd);
        }
    }
    if (size != sizeof(*message) || invalid_control || received_count > 1 || (!prime && received_count) ||
        (header.msg_flags & (MSG_TRUNC | MSG_CTRUNC)) ||
        message->magic != PEN_CAPTURE_MAGIC || message->version != 1) {
        if (received >= 0) close(received);
        errno = EPROTO;
        return -1;
    }
    if (message->error) {
        if (received >= 0) close(received);
        errno = (int)message->error; return -1;
    }
    if (prime) *prime = received;
    else if (received >= 0) { close(received); errno = EPROTO; return -1; }
    return 0;
}

static int connect_private(const char *path)
{
    struct sockaddr_un address = { .sun_family = AF_UNIX };
    if (strlen(path) >= sizeof(address.sun_path)) { errno = EINVAL; return -1; }
    strcpy(address.sun_path, path);
    int fd = socket(AF_UNIX, SOCK_SEQPACKET | SOCK_CLOEXEC, 0);
    if (fd < 0) return -1;
    struct timeval timeout = { .tv_sec = 1 };
    if (setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &timeout, sizeof(timeout)) ||
        setsockopt(fd, SOL_SOCKET, SO_SNDTIMEO, &timeout, sizeof(timeout)) ||
        connect(fd, (void *)&address, sizeof(address))) {
        int saved = errno; close(fd); errno = saved; return -1;
    }
    return fd;
}

static int read_trace(const char *path)
{
    struct pen_frame_timing *records = calloc(PEN_TRACE_RECORDS, sizeof(*records));
    if (!records) return 1;
    struct pen_trace_chunk meta = { 0 };
    uint32_t used = 0, cursor = 0;
    bool first = true, valid = true;
    do {
        int fd = connect_private(path);
        if (fd < 0) { valid = false; break; }
        struct pen_capture_message request = { .magic = PEN_CAPTURE_MAGIC, .version = 1,
            .op = PEN_CAPTURE_TRACE_READ, .serial = cursor };
        struct pen_trace_chunk reply = { 0 };
        struct iovec io = { .iov_base = &reply, .iov_len = sizeof(reply) };
        struct msghdr message = { .msg_iov = &io, .msg_iovlen = 1 };
        ssize_t received = send(fd, &request, sizeof(request), MSG_NOSIGNAL) == sizeof(request) ?
            recvmsg(fd, &message, MSG_TRUNC | MSG_CMSG_CLOEXEC) : -1;
        close(fd);
        if (received != sizeof(reply) || (message.msg_flags & (MSG_TRUNC | MSG_CTRUNC)) ||
            reply.magic != PEN_CAPTURE_MAGIC || reply.version != 1 ||
            reply.op != PEN_CAPTURE_TRACE_READ || reply.error || reply.count > PEN_TRACE_CHUNK ||
            reply.total > PEN_TRACE_RECORDS || reply.gpu > 1 || !reply.started_ns || reply.stopped_ns < reply.started_ns ||
            !reply.stopped_ns || (reply.total ? !reply.first_serial : reply.first_serial != 0) ||
            reply.count > reply.total || used > reply.total - reply.count) { valid = false; break; }
        if (first) { meta = reply; first = false; }
        else if (reply.total != meta.total || reply.first_serial != meta.first_serial || reply.gpu != meta.gpu ||
                 reply.started_ns != meta.started_ns || reply.stopped_ns != meta.stopped_ns ||
                 reply.overwritten != meta.overwritten || reply.incomplete != meta.incomplete ||
                 reply.clock_errors != meta.clock_errors) { valid = false; break; }
        for (uint32_t i = 0; i < reply.count; ++i) {
            if (reply.records[i].serial <= cursor || reply.records[i].serial > UINT32_MAX ||
                (!used && reply.records[i].serial != reply.first_serial)) { valid = false; break; }
            records[used++] = reply.records[i]; cursor = (uint32_t)reply.records[i].serial;
        }
        if (!reply.count && used < meta.total) valid = false;
    } while (valid && used < meta.total);
    if (!valid) { free(records); fprintf(stderr, "Frame trace unavailable or inconsistent\n"); return 1; }
    printf("{\"version\":1,\"capacity\":%u,\"gpu\":%s,\"started_ns\":%" PRIu64
           ",\"stopped_ns\":%" PRIu64 ",\"overwritten\":%u,\"incomplete\":%u,\"clock_errors\":%" PRIu64 ",\"records\":[",
           PEN_TRACE_RECORDS, meta.gpu ? "true" : "false", meta.started_ns, meta.stopped_ns,
           meta.overwritten, meta.incomplete, meta.clock_errors);
    for (uint32_t i = 0; i < used; ++i) {
        const struct pen_frame_timing *p = &records[i];
        printf("%s{\"serial\":%" PRIu64 ",\"client_serial\":%" PRIu64 ",\"client_ns\":%" PRIu64
               ",\"repaint_ns\":%" PRIu64 ",\"render_done_ns\":%" PRIu64 ",\"fence_armed_ns\":%" PRIu64
               ",\"fence_ready_ns\":%" PRIu64 ",\"atomic_begin_ns\":%" PRIu64 ",\"atomic_done_ns\":%" PRIu64
               ",\"finish_ns\":%" PRIu64 ",\"target_ns\":%" PRIu64 "}", i ? "," : "", p->serial,
               p->client_serial, p->client_ns, p->repaint_ns, p->render_done_ns, p->fence_armed_ns,
               p->fence_ready_ns, p->atomic_begin_ns, p->atomic_done_ns, p->finish_ns, p->target_ns);
    }
    puts("]}"); free(records); return 0;
}

int main(int argc, char **argv)
{
    bool statistics = argc == 3 && !strcmp(argv[2], "--stats");
    bool trace_start = argc == 3 && !strcmp(argv[2], "--trace-start");
    bool trace_stop = argc == 3 && !strcmp(argv[2], "--trace-stop");
    bool trace_read = argc == 3 && !strcmp(argv[2], "--trace");
    if (argc != 4 && !statistics && !trace_start && !trace_stop && !trace_read) {
        fprintf(stderr, "usage: %s PRIVATE_CAPTURE_SOCKET /dev/dri/card0 NEW_OUTPUT.png\n", argv[0]);
        fprintf(stderr, "       %s PRIVATE_CAPTURE_SOCKET --stats\n", argv[0]);
        fprintf(stderr, "       %s PRIVATE_CAPTURE_SOCKET --trace-start|--trace-stop|--trace\n", argv[0]);
        return 2;
    }
    if (trace_read) return read_trace(argv[1]);
    int connection = connect_private(argv[1]);
    if (connection < 0) { perror("DRM capture connect"); return 1; }
    if (trace_start || trace_stop) {
        const uint32_t op = trace_start ? PEN_CAPTURE_TRACE_START : PEN_CAPTURE_TRACE_STOP;
        struct pen_capture_message message = { .magic = PEN_CAPTURE_MAGIC, .version = 1, .op = op };
        bool valid = !exchange(connection, &message, NULL) && message.op == op;
        close(connection);
        if (!valid) { fprintf(stderr, "Frame trace control unavailable\n"); return 1; }
        printf("{\"op\":%u,\"accepted\":true}\n", op);
        return 0;
    }
    if (statistics) {
        struct pen_capture_message request = { .magic = PEN_CAPTURE_MAGIC, .version = 1, .op = PEN_CAPTURE_STATS };
        struct pen_frame_stats reply = { 0 };
        bool valid = send(connection, &request, sizeof(request), MSG_NOSIGNAL) == sizeof(request) &&
            recv(connection, &reply, sizeof(reply), MSG_TRUNC) == sizeof(reply) &&
            reply.magic == PEN_CAPTURE_MAGIC && reply.version == 1 && reply.op == PEN_CAPTURE_STATS &&
            !reply.error && reply.interval_count <= PEN_FRAME_INTERVALS && reply.sampled_ns && reply.clock_ticks;
        close(connection);
        if (!valid) { fprintf(stderr, "Frame statistics unavailable\n"); return 1; }
        printf("{\"sampled_ns\":%" PRIu64 ",\"commits\":%" PRIu64 ",\"last_ns\":%" PRIu64
               ",\"commit_total_ns\":%" PRIu64 ",\"commit_max_ns\":%" PRIu64 ",\"clock_errors\":%" PRIu64
               ",\"clock_ticks\":%u,\"intervals_ns\":[", reply.sampled_ns, reply.commits, reply.last_ns,
               reply.commit_total_ns, reply.commit_max_ns, reply.clock_errors, reply.clock_ticks);
        for (uint32_t i = 0; i < reply.interval_count; ++i)
            printf("%s%" PRIu64, i ? "," : "", reply.intervals_ns[i]);
        puts("]}");
        return 0;
    }
    struct pen_capture_message message = { .magic = PEN_CAPTURE_MAGIC, .version = 1, .op = PEN_CAPTURE_HOLD };
    int prime = -1, drm = -1, output = -1, result = 1;
    FILE *file = NULL;
    bool synced = false, created = false, held = false;
    uint8_t *mapped = MAP_FAILED, *rgba = NULL;
    size_t bytes = 0;
    drmModeFB2 *fb = NULL;
    struct dma_buf_sync sync = { .flags = DMA_BUF_SYNC_START | DMA_BUF_SYNC_READ };
    if (exchange(connection, &message, &prime)) {
        if (errno == EBUSY) {
            close(connection);
            fprintf(stderr, "DRM capture lease busy\n");
            return 75;
        }
        goto done;
    }
    if (prime < 0) { errno = EPROTO; goto done; }
    held = true;
    if (!message.width || !message.height || message.width > 4096 || message.height > 4096 ||
        message.pitch < message.width * 4 || message.pitch > 65536 || message.offset > 65536 ||
        (message.format != DRM_FORMAT_ARGB8888 && message.format != DRM_FORMAT_XRGB8888)) goto done;
    bytes = (size_t)message.offset + (size_t)message.pitch * message.height;
    if (bytes > 128 * 1024 * 1024) goto done;
    drm = open(argv[2], O_RDWR | O_CLOEXEC | O_NOFOLLOW);
    if (drm < 0) goto done;
    fb = drmModeGetFB2(drm, message.fb);
    if (!fb || fb->width != message.width || fb->height != message.height ||
        fb->pitches[0] != message.pitch || fb->offsets[0] != message.offset || fb->pixel_format != message.format) goto done;
    if (ioctl(prime, DMA_BUF_IOCTL_SYNC, &sync)) goto done;
    synced = true;
    mapped = mmap(NULL, bytes, PROT_READ, MAP_SHARED, prime, 0);
    if (mapped == MAP_FAILED) goto done;
    rgba = malloc((size_t)message.width * message.height * 4);
    if (!rgba) goto done;
    for (uint32_t y = 0; y < message.height; ++y) {
        const uint8_t *row = mapped + message.offset + (size_t)y * message.pitch;
        for (uint32_t x = 0; x < message.width; ++x) {
            uint8_t *pixel = rgba + ((size_t)y * message.width + x) * 4;
            pixel[0] = row[x * 4 + 2]; pixel[1] = row[x * 4 + 1]; pixel[2] = row[x * 4];
            pixel[3] = message.format == DRM_FORMAT_XRGB8888 ? 255 : row[x * 4 + 3];
        }
    }
    munmap(mapped, bytes); mapped = MAP_FAILED;
    sync.flags = DMA_BUF_SYNC_END | DMA_BUF_SYNC_READ;
    if (ioctl(prime, DMA_BUF_IOCTL_SYNC, &sync)) goto done;
    synced = false;
    message.op = PEN_CAPTURE_RELEASE;
    if (exchange(connection, &message, NULL)) goto done;
    held = false;
    output = open(argv[3], O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC, 0600);
    if (output < 0) goto done;
    created = true;
    file = fdopen(output, "wb");
    if (!file) goto done;
    output = -1;
    png_image image = { .version = PNG_IMAGE_VERSION, .width = message.width,
        .height = message.height, .format = PNG_FORMAT_RGBA };
    if (!png_image_write_to_stdio(&image, file, 0, rgba, 0, NULL)) { png_image_free(&image); goto done; }
    png_image_free(&image);
    if (fclose(file)) { file = NULL; goto done; }
    file = NULL;
    printf("{\"source\":\"retained_drm_scanout\",\"plane\":%u,\"fb\":%u,\"serial\":%u,\"width\":%u,\"height\":%u,\"pitch\":%u,\"released\":true}\n",
           message.plane, message.fb, message.serial, message.width, message.height, message.pitch);
    result = 0;
done:
    if (mapped != MAP_FAILED) munmap(mapped, bytes);
    if (synced) { sync.flags = DMA_BUF_SYNC_END | DMA_BUF_SYNC_READ; ioctl(prime, DMA_BUF_IOCTL_SYNC, &sync); }
    if (held) { message.op = PEN_CAPTURE_RELEASE; exchange(connection, &message, NULL); }
    if (file) fclose(file);
    if (output >= 0) close(output);
    if (fb) drmModeFreeFB2(fb);
    if (drm >= 0) close(drm);
    if (prime >= 0) close(prime);
    close(connection);
    free(rgba);
    if (result) {
        if (created) unlink(argv[3]);
        fprintf(stderr, "DRM capture failed: %s\n", strerror(errno));
    }
    return result;
}
