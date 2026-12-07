/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
#include <assert.h>
#include <errno.h>
#include <stdarg.h>
#include <stddef.h>
#include <stdint.h>
#include <sys/ioctl.h>
#include <drm/drm.h>
static int calls,interrupts,fail_height;
static int fixture_ioctl(int fd,unsigned long request,...)
{
    assert(fd==7 && request==DRM_IOCTL_GET_CAP);++calls;
    if(interrupts){--interrupts;errno=EINTR;return -1;}
    va_list args;va_start(args,request);struct drm_get_cap *cap=va_arg(args,struct drm_get_cap*);va_end(args);
    if(cap->capability==DRM_CAP_CURSOR_WIDTH)cap->value=64;
    else {assert(cap->capability==DRM_CAP_CURSOR_HEIGHT);
        if(fail_height){errno=EIO;return -1;}cap->value=256;}
    return 0;
}
#define ioctl fixture_ioctl
PRODUCTION_DRM
#undef ioctl
int main(void)
{
    uint64_t x=1,y=2;
    assert(!pen_parent_drm_cursor_limits(7,&x,&y) && x==64 && y==256 && calls==2);
    calls=0;interrupts=2;x=1;y=2;
    assert(!pen_parent_drm_cursor_limits(7,&x,&y) && calls==4 && x==64 && y==256);
    calls=0;fail_height=1;x=1;y=2;
    assert(pen_parent_drm_cursor_limits(7,&x,&y)<0 && errno==EIO && x==1 && y==2);
    calls=0;
    assert(pen_parent_drm_cursor_limits(7,0,&y)<0 && errno==EINVAL && !calls);
    assert(pen_parent_drm_cursor_limits(7,&x,0)<0 && errno==EINVAL && !calls);
}
