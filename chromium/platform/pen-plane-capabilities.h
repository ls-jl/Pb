/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
#ifndef PEN_PLANE_CAPABILITIES_H
#define PEN_PLANE_CAPABILITIES_H
#include <stddef.h>
#include <stdbool.h>
#include <string.h>

enum pen_plane_soc { PEN_PLANE_GENERIC, PEN_PLANE_RK3566, PEN_PLANE_RK3568 };
static inline enum pen_plane_soc pen_plane_soc(const char *driver,const char *compatible,size_t bytes)
{
    if(!driver || strcmp(driver,"rockchip") || !compatible || !bytes || bytes>512 || compatible[bytes-1])
        return PEN_PLANE_GENERIC;
    enum pen_plane_soc soc=PEN_PLANE_GENERIC;
    for(size_t at=0;at<bytes;) {
        size_t length=strlen(compatible+at);
        if(!strcmp(compatible+at,"rockchip,rk3566"))return PEN_PLANE_RK3566;
        if(!strcmp(compatible+at,"rockchip,rk3568"))soc=PEN_PLANE_RK3568;
        at+=length+1;
    }
    return soc;
}
static inline bool pen_plane_prefix(const char *name,const char *prefix)
{ return name && !strncmp(name,prefix,strlen(prefix)); }
/* RK356x Cluster windows require AFBC. RK3566's second set mirrors the first
 * and cannot fetch an independent buffer, despite old drivers advertising it.
 * These are VOP hardware constraints, not firmware or commercial-model gates. */
static inline bool pen_plane_linear(enum pen_plane_soc soc,const char *name)
{
    if(soc==PEN_PLANE_GENERIC)return true;
    if(soc==PEN_PLANE_RK3566 && (!name || !*name || pen_plane_prefix(name,"Smart1-") ||
        pen_plane_prefix(name,"Esmart1-") || pen_plane_prefix(name,"Cluster1-")))return false;
    return !pen_plane_prefix(name,"Cluster");
}
static inline bool pen_plane_unused_primary(enum pen_plane_soc soc,const char *name)
{
    return soc==PEN_PLANE_RK3566 && (pen_plane_prefix(name,"Smart0-") || pen_plane_prefix(name,"Esmart0-"));
}
#endif
