/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
#ifndef PEN_PARENT_H
#define PEN_PARENT_H
#include <stdint.h>
struct wl_event_loop;
struct pen_parent;
typedef void (*pen_parent_done)(void *data,int status,int visible,uint64_t stamp);
struct pen_parent *pen_parent_open(struct wl_event_loop *,const char *socket,const char *session,
    uint32_t generation,unsigned source_width,unsigned source_height,unsigned rotation,
    pen_parent_done done,void *data);
/* The source FD is duplicated; all source fences must already be complete. */
int pen_parent_submit(struct pen_parent *,int source_fd,unsigned pitch,unsigned offset,uint32_t epoch);
int pen_parent_hide(struct pen_parent *);
void pen_parent_close(struct pen_parent *);
#endif
