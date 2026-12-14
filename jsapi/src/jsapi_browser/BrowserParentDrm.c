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
