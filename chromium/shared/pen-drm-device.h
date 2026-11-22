/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
#ifndef PEN_DRM_DEVICE_H
#define PEN_DRM_DEVICE_H
#include <stdbool.h>
#include <string.h>

/* KMS primary minors are 0..63. Never accept a render node, a path alias
 * or arbitrary device text as the target of vendor GEM/probe ioctls. */
static inline bool pen_drm_card_number(const char *p)
{
    if (!p || *p<'0' || *p>'9') return false;
    if (!p[1]) return true;
    return *p!='0' && p[1]>='0' && p[1]<='9' && !p[2] &&
        (*p<'6' || (*p=='6' && p[1]<='3'));
}
static inline bool pen_drm_device_valid(const char *p)
{
    return p && !strncmp(p,"/dev/dri/card",13) && pen_drm_card_number(p+13);
}
#endif
