/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
#ifndef PEN_CACHED_GEM_H
#define PEN_CACHED_GEM_H
#include <stddef.h>
#include <stdint.h>

/* Private offscreen storage only. Caller must retire all external users before
 * destroy; exporting an fd is not a release fence or permission to reuse it. */
struct pen_cached_gem {
    int device, fd;
    uint8_t *pixels;
    uint32_t width, height, pitch;
    size_t bytes;
};
struct pen_cached_gem *pen_cached_gem_create(uint32_t width, uint32_t height);
void pen_cached_gem_destroy(struct pen_cached_gem *);
#endif
