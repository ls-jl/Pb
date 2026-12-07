/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
#ifndef BROWSER_PARENT_DRM_H
#define BROWSER_PARENT_DRM_H
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif
uint32_t pen_parent_drm_import(int device,int buffer);
int pen_parent_drm_close(int device,uint32_t handle);
#ifdef __cplusplus
}
#endif
#endif
