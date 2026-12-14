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
/*
 * Display bootstrap is independent from seat readiness and capture authority.
 */
#ifndef PEN_DISPLAY_LEASE_H
#define PEN_DISPLAY_LEASE_H
#include "pen-touch-lease.h"
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>

struct pen_display_lease { struct pen_touch_lease focus; uint32_t generation,reserved; };
static inline uint32_t pen_display_generation(const char *text,const char *session)
{
    if(!text || !session || strlen(session)!=32 || strlen(text)<34 ||
        memcmp(text,session,32) || text[32]!=':' || text[33]=='0')return 0;
    uint32_t value=0;
    for(const char *p=text+33;*p;++p){
        if(*p<'0'||*p>'9'||value>(UINT32_MAX-(unsigned)(*p-'0'))/10)return 0;
        value=value*10+(unsigned)(*p-'0');
    }
    return value;
}
static inline bool pen_display_accept(const struct pen_display_lease *lease,
    const struct pen_touch_lease *last,const char *session,uint32_t generation,uint64_t now)
{
    return generation && !lease->reserved && lease->generation==generation &&
        pen_touch_accept(&lease->focus,last,session,now);
}
static inline bool pen_display_granted(const struct pen_display_lease *lease)
{
    return lease->focus.reason==PEN_FOCUS_CLEAR && lease->focus.grant_ns &&
        lease->focus.grant_ns<=lease->focus.observed_ns;
}
static inline bool pen_display_read(int directory,struct pen_display_lease *lease)
{
    int fd=openat(directory,"display-lease",O_RDONLY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);
    struct stat st;
    bool valid=fd>=0 && !fstat(fd,&st) && S_ISREG(st.st_mode) && st.st_uid==geteuid() &&
        (st.st_mode&0777)==0600 && st.st_size==(off_t)sizeof(*lease) &&
        read(fd,lease,sizeof(*lease))==(ssize_t)sizeof(*lease);
    if(fd>=0)close(fd);
    return valid;
}
#endif
