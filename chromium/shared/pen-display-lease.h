/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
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
