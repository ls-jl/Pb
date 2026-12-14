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
#ifndef PEN_COPY_CLIENT_H
#define PEN_COPY_CLIENT_H
#include "pen-copy-wire.h"
#include "pen-alpha-wire.h"
struct pen_copy_client;
/* First failure of the last request, retained until the next submit. These
 * observations are not input authority or proof of child exit. Zero
 * observed_ns means the clock sample was unavailable. */
struct pen_copy_failure {
    const char *reason;
    uint64_t sequence,sent_ns,observed_ns,deadline_ns,resource_deadline_ns,worker_ns;
    ssize_t reply_bytes;
    int error,socket_events,process_events;
    unsigned reply_fds;
};
const struct pen_copy_failure *pen_copy_client_failure(const struct pen_copy_client *);
const struct pen_alpha_observation *pen_copy_client_alpha_observation(const struct pen_copy_client *);
enum pen_copy_outcome {PEN_COPY_READY,PEN_COPY_DISABLED,PEN_COPY_RETIRING,
    PEN_COPY_PENDING,PEN_COPY_BUSY,PEN_COPY_IDLE,PEN_COPY_EXPIRED};
/* EXPIRED is completion-aware only: a validated reply ended the worker's
 * operation, but the result is stale and must never grant input. Worker stays reusable;
 * the caller must end its own source lease and perform a new authority check. */
/* Single Weston main-context owner only. Destinations must be private, never
 * scanout. The caller owns CPU START/END sync and pixel/self-test validation.
 * READY proves the synchronous RGA call and import releases succeeded, not
 * foreground authority or physical frame integrity. RETIRING forbids reading
 * or reusing the destination until a later call confirms DISABLED/exit. */
struct pen_copy_client *pen_copy_client_create(const char *root);
/* Explicit frame-transfer owner: same copy wire, bounded resource-only drain.
 * create() retains the strict compatibility behavior for existing probes. */
struct pen_copy_client *pen_copy_client_create_transfer(const char *root);
/* CPU reader uses the same bounded process/FD/deadline owner, but a different
 * executable, one-FD request and reply ABI. Never dispatch it as a copy job. */
struct pen_copy_client *pen_copy_client_create_alpha(const char *root);
enum pen_copy_outcome pen_copy_client_submit_alpha(struct pen_copy_client *,int source,
    const struct pen_alpha_request *geometry);
enum pen_copy_outcome pen_copy_client_complete_alpha(struct pen_copy_client *,struct pen_alpha_reply *);
/* submit() never waits for a reply. BUSY preserves the existing request/FDs.
 * Watch fd() for readable/error/hangup and arm deadline_ns() on a monotonic
 * timer. Each callback calls complete(); EAGAIN/EINTR remains PENDING without
 * renewing the deadline. Completion-aware freshness is still 200/30ms. A missing
 * completion after freshness can only drain, retaining pins until the fixed
 * 200/100ms resource deadline; it cannot return READY, renew that limit or
 * authorize input. deadline_ns() then exposes the resource timer. A valid late
 * completion returns EXPIRED; unknown completion at the limit retires.
 * READY is consumed exactly once; then it returns IDLE.
 * Borrowed fd lifetime ends at completion/retirement; never close it externally
 * or leave an old watch installed when submitting the next request. RETIRING
 * watches retirement_fd() for process exit; without a pidfd it needs a bounded
 * retirement timer. Neither a timeout nor HUP alone makes buffers reusable.
 * Spawn itself is synchronous; this is not yet an asynchronous input guard. */
enum pen_copy_outcome pen_copy_client_submit(struct pen_copy_client *,int source,int destination,
    uint32_t width,uint32_t height,uint32_t source_pitch,uint32_t destination_pitch);
enum pen_copy_outcome pen_copy_client_complete(struct pen_copy_client *);
int pen_copy_client_fd(const struct pen_copy_client *);
int pen_copy_client_retirement_fd(const struct pen_copy_client *);
uint64_t pen_copy_client_deadline_ns(const struct pen_copy_client *);
/* Blocking compatibility wrapper over the same state machine. */
enum pen_copy_outcome pen_copy_client_run(struct pen_copy_client *,int source,int destination,
    uint32_t width,uint32_t height,uint32_t source_pitch,uint32_t destination_pitch);
enum pen_copy_outcome pen_copy_client_retire(struct pen_copy_client *);
/* A false return retains the object/FDs. The caller must not continue teardown
 * as though its child had exited; fail-stop the compositor if it cannot reap. */
bool pen_copy_client_destroy(struct pen_copy_client *);
#endif
