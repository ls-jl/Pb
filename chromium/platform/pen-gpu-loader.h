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
#ifndef PEN_GPU_LOADER_H
#define PEN_GPU_LOADER_H
#include "pen-gpu-reader.h"
#include <dlfcn.h>
#include <fcntl.h>
#include <stdio.h>
#include <sys/stat.h>
#include <unistd.h>
struct pen_gpu_module { void *library,*owner;const struct pen_gpu_reader_api *api; };
static inline bool pen_gpu_module_open(struct pen_gpu_module *m,const char *root)
{
    if(!root || root[0]!='/')return false;
    char path[4096],pinned[64];struct stat st;
    int n=snprintf(path,sizeof(path),"%s/libexec/pen-gpu-reader.so",root);
    if(n<=0 || (size_t)n>=sizeof(path))return false;
    int fd=open(path,O_RDONLY|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK);
    bool valid=fd>=0 && !fstat(fd,&st) && S_ISREG(st.st_mode) && !(st.st_mode&0022) &&
        (st.st_uid==0 || st.st_uid==geteuid());
    if(valid) {
        snprintf(pinned,sizeof(pinned),"/proc/self/fd/%d",fd);
        m->library=dlopen(pinned,RTLD_NOW|RTLD_LOCAL);
    }
    if(fd>=0)close(fd);
    if(m->library) {
        m->api=dlsym(m->library,"pen_gpu_reader_v1");
        if(m->api && m->api->version==PEN_GPU_READER_ABI && m->api->size==sizeof(*m->api) &&
            m->api->create && m->api->prepare && m->api->begin && m->api->complete && m->api->fd && m->api->destroy)
            m->owner=m->api->create();
    }
    if(m->owner)return true;
    if(m->library)dlclose(m->library);
    *m=(struct pen_gpu_module){0};return false;
}
static inline bool pen_gpu_module_close(struct pen_gpu_module *m)
{
    if(m->owner && !m->api->destroy(m->owner))return false;
    if(m->library)dlclose(m->library);
    *m=(struct pen_gpu_module){0};return true;
}
#endif
