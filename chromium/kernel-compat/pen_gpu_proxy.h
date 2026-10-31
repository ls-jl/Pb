/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef PEN_GPU_PROXY_H
#define PEN_GPU_PROXY_H
#include "pen_gpu_supply.h"

struct pen_gpu_proxy;
struct pen_gpu_proxy_status {
	struct pen_gpu_supply_status backing;
	int error;
	int logical_enabled;
	int closing;
};

/* Serialized probe context only; acquire before ordinary GPU regulator lookups. */
struct pen_gpu_proxy *pen_gpu_proxy_attach(struct device *dev, const char *id);
int pen_gpu_proxy_get_status(struct pen_gpu_proxy *proxy, struct pen_gpu_proxy_status *status);
/* Stop new lookups and drain all consumer handles before calling. Always consumes. */
int pen_gpu_proxy_detach(struct pen_gpu_proxy **proxy);
#endif
