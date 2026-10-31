/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
#ifndef PEN_ADMISSION_H
#define PEN_ADMISSION_H
#include "pen-evdev.h"
#include <stdint.h>
struct pen_admission;
typedef void (*pen_admission_emit)(void *,enum pen_touch_event,int,double,double,
    const struct timespec *source,const struct timespec *delivery);
struct pen_admission *pen_admission_create(pen_admission_emit, void *);
void pen_admission_destroy(struct pen_admission *);
unsigned pen_admission_count(const struct pen_admission *);
int64_t pen_admission_oldest_us(const struct pen_admission *);
/* Retain paced timing for held contacts and delayed successor batches. */
bool pen_admission_needs_queue(const struct pen_admission *, const struct timespec *);
bool pen_admission_push(struct pen_admission *, enum pen_touch_event, int, double, double, const struct timespec *);
int64_t pen_admission_tick(struct pen_admission *, int64_t now_us, bool allowed);
void pen_admission_cancel(struct pen_admission *, const struct timespec *);
#endif
