/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
#ifndef PEN_KEYBOARD_REGION_H
#define PEN_KEYBOARD_REGION_H
#include <fcntl.h>
#include <stdint.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
#ifdef __cplusplus
#include <algorithm>
#include <span>
#include <string_view>
using pen_keyboard_session = std::string_view;
#else
typedef const char *pen_keyboard_session;
#endif

#define PEN_KEYBOARD_REGION_FILE "keyboard-input-region"
#define PEN_KEYBOARD_REGION_MAGIC 0x504b5231u

/* Private /run namespace, shared only by this presentation generation. */
struct pen_keyboard_region {
    uint32_t magic,version,width,height,top,bottom;
    uint64_t generation;
    char session[32];
};

static inline int pen_keyboard_region_valid(const struct pen_keyboard_region *r,
    pen_keyboard_session session,uint64_t generation,int width,int height)
{
    if(!r)return 0;
#ifdef __cplusplus
    if(session.size()!=32 || !std::ranges::equal(std::span(r->session),session))return 0;
#else
    if(!session || strlen(session)!=32)return 0;
    /* Both identity extents are known here: fixed record and checked input. */
    for(unsigned i=0;i<sizeof(r->session);++i)if(r->session[i]!=session[i])return 0;
#endif
    return generation &&
        r->magic==PEN_KEYBOARD_REGION_MAGIC && r->version==1 &&
        r->generation==generation &&
        width>0 && height>width && width<=4096 && height<=4096 &&
        r->width==(uint32_t)width && r->height==(uint32_t)height &&
        r->top>0 && r->top<r->bottom && r->bottom<=(uint32_t)height;
}

static inline int pen_keyboard_region_read(const char *path,struct pen_keyboard_region *r,
    pen_keyboard_session session,uint64_t generation,int width,int height)
{
    if(!path || !r)return 0;
    int fd=open(path,O_RDONLY|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK);
    if(fd<0)return 0;
    struct stat st;
    int got=!fstat(fd,&st) && S_ISREG(st.st_mode) && st.st_uid==geteuid() &&
        (st.st_mode&0777)==0600 && st.st_size==sizeof(*r) &&
        read(fd,r,sizeof(*r))==(ssize_t)sizeof(*r);
    close(fd);
    return got && pen_keyboard_region_valid(r,session,generation,width,height);
}

static inline int pen_keyboard_region_contains(const struct pen_keyboard_region *r,double x,double y)
{
    return r && x>=0 && x<r->width && y>=r->top && y<r->bottom;
}
#endif
