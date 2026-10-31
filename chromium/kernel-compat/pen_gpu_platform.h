/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef PEN_GPU_PLATFORM_H
#define PEN_GPU_PLATFORM_H
#define PEN_GPU_PLATFORM_DRIVER_PREFIX "pen-mali-"
struct platform_device;
/*
 * Optional __symbol_get() acquisition pins this helper. Match its trial token;
 * put_device() the returned device before symbol_put(). Never clear the guard
 * or bind a driver through this diagnostic interface.
 */
struct platform_device *pen_gpu_platform_get_device(const char *request_trial);
/*
 * Caller keeps the borrowed device + symbol pins through synchronous driver
 * register/unregister. Only legacy "mali" or "pen-mali-<trial>" is admitted.
 * A fresh nonce-bound name excludes an existing unrelated Mali driver from
 * matching during power preparation. Admission adds an
 * independent helper/device pin; restore succeeds only after the driver is
 * unbound. Failure retains those pins, rather than unregistering an active or
 * changed device. Neither operation registers a driver or changes DT status.
 */
int pen_gpu_platform_allow_driver(struct platform_device *pdev,
				 const char *request_trial, const char *name);
int pen_gpu_platform_restore_guard(struct platform_device *pdev,
				  const char *request_trial);
/*
 * After unregister/drain: success holds device_lock until same-task end_release.
 * Keep symbol/device pins, do not nest another device lock, and always end a
 * successful begin. This excludes bind/override changes during hardware and
 * metadata teardown. End(false) unlocks but retains admission on cleanup error;
 * end(true) atomically restores the private guard and returns its owner pins.
 */
int pen_gpu_platform_begin_release(struct platform_device *pdev,
				  const char *request_trial);
int pen_gpu_platform_end_release(struct platform_device *pdev,
				const char *request_trial, bool release_guard);
#endif
