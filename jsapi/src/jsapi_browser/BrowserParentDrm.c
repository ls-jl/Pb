/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
#include "BrowserParentDrm.h"
#include <errno.h>
#include <stddef.h>
#include <sys/ioctl.h>
#if __has_include(<drm/drm.h>)
#include <drm/drm.h>
#else
#include <libdrm/drm.h>
#endif
/* Older kernel UAPI headers contain C++ keywords; keep them in this C unit. */
_Static_assert(sizeof(struct drm_prime_handle)==12 && sizeof(struct drm_gem_close)==8,"DRM UAPI layout");
uint32_t pen_parent_drm_import(int device,int buffer)
{
    struct drm_prime_handle value={.fd=buffer};int result;
    do{result=ioctl(device,DRM_IOCTL_PRIME_FD_TO_HANDLE,&value);}while(result<0&&errno==EINTR);
    return result?0:value.handle;
}
int pen_parent_drm_close(int device,uint32_t handle)
{
    struct drm_gem_close value={.handle=handle};int result;
    do{result=ioctl(device,DRM_IOCTL_GEM_CLOSE,&value);}while(result<0&&errno==EINTR);
    return result;
}
int pen_parent_drm_cursor_limits(int device,uint64_t* width,uint64_t* height)
{
    struct drm_get_cap x={.capability=DRM_CAP_CURSOR_WIDTH};
    struct drm_get_cap y={.capability=DRM_CAP_CURSOR_HEIGHT};int result;
    if(!width||!height){errno=EINVAL;return -1;}
    do{result=ioctl(device,DRM_IOCTL_GET_CAP,&x);}while(result<0&&errno==EINTR);
    if(result)return result;
    do{result=ioctl(device,DRM_IOCTL_GET_CAP,&y);}while(result<0&&errno==EINTR);
    if(result)return result;
    *width=x.value;*height=y.value;return 0;
}
