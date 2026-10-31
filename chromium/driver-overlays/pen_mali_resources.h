/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef PEN_MALI_RESOURCES_H
#define PEN_MALI_RESOURCES_H
struct kbase_device;
/* Single-threaded probe: root already owns calibrated OPPs and prepared power. */
int pen_mali_resources_init(struct kbase_device *kbdev);
/* Device teardown has drained devfreq and clock-trace notifiers before this. */
void pen_mali_resources_term(struct kbase_device *kbdev);
#endif
