/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef PEN_GPU_DEVFREQ_H
#define PEN_GPU_DEVFREQ_H
#include <linux/devfreq.h>

/* Caller owns profile storage; exit must be NULL. Data/table are copied.
 * One outstanding registration is allowed, including unknown error retention.
 */
struct devfreq *pen_gpu_devfreq_add(struct device *parent,
	const struct devfreq_dev_profile *profile,
	const struct devfreq_simple_ondemand_data *data);
/* No GPU/PM/devfreq lock held. Closes and joins client callbacks before remove.
 * A zero result is detach, not proof that foreign devfreq refs were released.
 */
int pen_gpu_devfreq_remove(struct device *parent, struct devfreq *devfreq);
/* Same exact successful add pair, with one client-owned suspend reference.
 * Close callbacks before returning it. returned is true once core resume has
 * consumed that reference, even if resume reports a later target/governor error.
 * The function result is core unregister status, not a hardware-resume claim.
 */
int pen_gpu_devfreq_remove_suspended(struct device *parent, struct devfreq *devfreq,
	bool *returned);

/* Helper-only lifecycle, not part of the exported Mali interface. */
int pen_gpu_devfreq_init(void);
void pen_gpu_devfreq_term(void);
#endif
