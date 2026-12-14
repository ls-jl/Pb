// Copyright (c) 2026 ls-jl.
// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
//
// 本文件是 Pb 项目的一部分。
// 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
//
// This file is part of Pb.
// Choose GNU AGPL version 3 only, or separate written authorization
// from the applicable rightsholder(s), limited to the rights expressly granted.
//
// 第三方材料仍适用其原有许可。
// Third-party materials remain under their respective licenses.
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
