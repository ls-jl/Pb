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
#ifndef PEN_PLANE_RELEASE_H_
#define PEN_PLANE_RELEASE_H_
#include <errno.h>
#include <fcntl.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

/* Called only after successful blocking plane disable and renderer cleanup.
 * The fresh supervisor-owned generation directory makes this receipt one-shot.
 * Never publish an acknowledgement merely because a process is about to exit. */
static inline bool pen_write_plane_release(const char *directory,const char *session,
                                          const char *generation,bool released)
{
    if(!released || !directory || directory[0]!='/' || !session || strlen(session)!=32 ||
       strspn(session,"0123456789abcdef")!=32 || !generation || !generation[0] ||
       generation[0]=='0' || strlen(generation)>10 || strspn(generation,"0123456789")!=strlen(generation))return false;
    int dir=open(directory,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
    if(dir<0)return false;
    struct stat st;
    if(fstat(dir,&st) || st.st_uid!=geteuid() || (st.st_mode&0777)!=0700){close(dir);return false;}
    int fd=openat(dir,"plane-release",O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0600);
    if(fd<0){close(dir);return false;}
    char text[128];
    int length=snprintf(text,sizeof(text),"%s\n%s\n%ld\nreleased",session,generation,(long)getpid());
    bool ok=length>0 && length<(int)sizeof(text);
    for(size_t at=0;ok && at<(size_t)length;) {
        ssize_t n=write(fd,text+at,(size_t)length-at);
        if(n<0 && errno==EINTR)continue;
        if(n<=0){ok=false;break;}at+=(size_t)n;
    }
    if(ok)ok=fsync(fd)==0;
    if(close(fd))ok=false;
    if(ok)ok=fsync(dir)==0;
    if(!ok)unlinkat(dir,"plane-release",0);
    close(dir);return ok;
}
#endif
