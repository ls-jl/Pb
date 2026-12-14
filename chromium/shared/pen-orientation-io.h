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
#ifndef PEN_ORIENTATION_IO_H
#define PEN_ORIENTATION_IO_H
#include <errno.h>
#include <fcntl.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdio.h>
#include <sys/stat.h>
#include <unistd.h>

static inline int pen_orientation_directory(const char *path)
{
    if(!path || path[0]!='/')return -1;
    int fd=open(path,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
    struct stat st;
    if(fd>=0 && (fstat(fd,&st) || st.st_uid!=geteuid() || (st.st_mode&0777)!=0700)) {
        close(fd);fd=-1;
    }
    return fd;
}
static inline bool pen_orientation_read(int directory,const char *name,void *value,size_t size)
{
    int fd=openat(directory,name,O_RDONLY|O_NOFOLLOW|O_CLOEXEC|O_NONBLOCK);
    struct stat st;
    bool ok=fd>=0 && !fstat(fd,&st) && S_ISREG(st.st_mode) && st.st_uid==geteuid() &&
        st.st_nlink==1 && (st.st_mode&0777)==0600 && st.st_size==(off_t)size;
    size_t at=0;
    while(ok && at<size) {
        ssize_t n=read(fd,(char*)value+at,size-at);
        if(n<0 && errno==EINTR)continue;
        if(n<=0){ok=false;break;}at+=(size_t)n;
    }
    if(fd>=0)close(fd);
    return ok;
}
static inline bool pen_orientation_write(int directory,const char *name,const void *value,size_t size,bool durable)
{
    char temporary[128];
    int length=snprintf(temporary,sizeof(temporary),".%s.%ld.tmp",name,(long)getpid());
    if(length<1 || length>=(int)sizeof(temporary))return false;
    int fd=openat(directory,temporary,O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0600);
    if(fd<0)return false;
    bool ok=true;size_t at=0;
    while(at<size) {
        ssize_t n=write(fd,(const char*)value+at,size-at);
        if(n<0 && errno==EINTR)continue;
        if(n<=0){ok=false;break;}at+=(size_t)n;
    }
    if(durable && fsync(fd))ok=false;
    if(close(fd))ok=false;
    if(ok && renameat(directory,temporary,directory,name))ok=false;
    if(!ok)unlinkat(directory,temporary,0);
    return ok && (!durable || !fsync(directory));
}
#endif
