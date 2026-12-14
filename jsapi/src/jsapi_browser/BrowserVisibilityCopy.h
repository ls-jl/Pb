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
#ifndef BROWSER_VISIBILITY_COPY_H
#define BROWSER_VISIBILITY_COPY_H
#include <cerrno>
#include <cstring>
#include <fcntl.h>
#include <string>
#include <sys/stat.h>
#include <unistd.h>
namespace pen {
inline bool PrepareVisibilityCopyRuntime(const std::string& root,bool cpuOnly,std::string& error)
{
    const std::string marker=root+"/visibility-transfer",worker=root+"/libexec/pen-vis-copy",library=root+"/libexec/visibility/librga.so.2";
    int fd=open(marker.c_str(),O_RDONLY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);
    if(fd<0 && errno==ENOENT){
        struct stat st;
        for(const std::string& p:{worker,library}){
            if(!lstat(p.c_str(),&st) || errno!=ENOENT){error="unmarked visibility copy payload";return false;}
        }
        return true;
    }
    const char expected[]="worker-v1\n";char text[sizeof(expected)]={};struct stat st;
    bool valid=fd>=0 && !fstat(fd,&st) && S_ISREG(st.st_mode) && !(st.st_mode&0022) &&
        (st.st_uid==0 || st.st_uid==geteuid()) && st.st_size==sizeof(expected)-1 &&
        read(fd,text,sizeof(text))==sizeof(expected)-1 && !memcmp(text,expected,sizeof(expected)-1);
    if(fd>=0)close(fd);
    if(!valid || cpuOnly){error="invalid visibility copy capability";return false;}
    for(const std::string& p:{worker,library}){
        if(lstat(p.c_str(),&st) || !S_ISREG(st.st_mode) || (st.st_mode&0022) ||
            (st.st_uid && st.st_uid!=geteuid())){error="unsafe or missing visibility copy payload";return false;}
    }
    /* HaasUI extraction drops ZIP execute bits. Restore only the declared
     * helper; never rewrite bytes or chmod a library or arbitrary path. */
    if(access(worker.c_str(),X_OK) && chmod(worker.c_str(),0755)){
        error="visibility copy executable permission restore failed";return false;
    }
    return true;
}
}
#endif
