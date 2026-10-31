/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef PEN_MPP_IDLE_H
#define PEN_MPP_IDLE_H
struct device;
struct pen_mpp_idle;

/* Independent helper module: do not link into the client holding this handle.
 * Caller owns binding, clocks and an active runtime-PM use, excludes system
 * suspend/DT replacement, keeps the device/factory release-code owner alive,
 * and joins all callers before put. No client callback
 * or task pointer is dereferenced here. begin never resumes a sleeping device.
 * end requires caller-proven reset/DMA quiescence; it proves idle-bit return
 * only. Failed posted writes retain owner and conditional PM use for retry.
 */
struct pen_mpp_idle *pen_mpp_idle_get(struct device *dev);
int pen_mpp_idle_begin(struct pen_mpp_idle *idle, const void *owner);
int pen_mpp_idle_end(struct pen_mpp_idle *idle, const void *owner);
/* Read-only: 0 unowned, 1 this token (including unknown completion), -ESTALE
 * another token. Does not read hardware or change the saved operation error.
 */
int pen_mpp_idle_owned(struct pen_mpp_idle *idle, const void *owner);
/* Failure leaves the pointer, module/device refs and registry entry intact. */
int pen_mpp_idle_put(struct pen_mpp_idle **idle);
#endif
