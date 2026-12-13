/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
/* AGPL section 7, Covered Pb Code only: LICENSES/Pb-Mali-Linking-Exception-1.0.txt */
#ifndef PEN_ALPHA_GPU_H
#define PEN_ALPHA_GPU_H
#include "pen-alpha-wire.h"
#include <EGL/egl.h>

struct pen_alpha_gpu;
enum pen_alpha_gpu_result { PEN_ALPHA_GPU_ERROR = -1, PEN_ALPHA_GPU_PENDING, PEN_ALPHA_GPU_READY };
/* Component experiment, not input authority. Caller owns a dedicated current
 * GLES3.1 context and completed source storage; keep both alive until READY.
 * No CPU source mapping, foreign framebuffer access or implicit CPU fallback. */
struct pen_alpha_gpu *pen_alpha_gpu_create(EGLDisplay display);
bool pen_alpha_gpu_begin(struct pen_alpha_gpu *, int dma_buf, const struct pen_alpha_request *);
enum pen_alpha_gpu_result pen_alpha_gpu_complete(struct pen_alpha_gpu *, uint64_t sequence, bool *covered);
/* False retains unknown/in-flight resources: only process teardown may dispose
 * them. A timeout or failed wait is never evidence that rendering completed. */
bool pen_alpha_gpu_destroy(struct pen_alpha_gpu *);
bool pen_alpha_gpu_idle(const struct pen_alpha_gpu *);
#endif
