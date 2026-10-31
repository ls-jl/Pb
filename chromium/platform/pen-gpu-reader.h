/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
#ifndef PEN_GPU_READER_H
#define PEN_GPU_READER_H
#include "pen-alpha-wire.h"
#define PEN_GPU_READER_ABI 1u
enum pen_gpu_read_state { PEN_GPU_READ_UNSAFE=-2, PEN_GPU_READ_ERROR=-1, PEN_GPU_READ_PENDING=0, PEN_GPU_READ_READY=1 };
/* ERROR is quiescent. PENDING retains the current job even for a stale poll;
 * UNSAFE requires process-owned quarantine, never ordinary source release. */
/* No EGL/GLES types or link dependency in the CPU/backend ABI. */
struct pen_gpu_reader_api {
    uint32_t version, size;
    void *(*create)(void);
    bool (*prepare)(void *);
    int (*begin)(void *, int, const struct pen_alpha_request *);
    int (*complete)(void *, uint64_t, bool *);
    int (*fd)(const void *);
    bool (*destroy)(void *);
};
#endif
