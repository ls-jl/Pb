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
#pragma once
#include <algorithm>
#include <cerrno>
#include <dirent.h>
#include <fcntl.h>
#include <string>
#include <sys/stat.h>
#include <unistd.h>
#include <vector>

namespace pen_launch {
// Call under the existing diagnostics/lock. Each DB contains at most six
// packets from one launch; its maximum size is smaller than one legacy report.
inline bool groups(int dir,std::vector<std::string>& out,size_t& legacy) {
    int fd=openat(dir,".",O_DIRECTORY|O_RDONLY|O_CLOEXEC);
    DIR* list=fd<0?nullptr:fdopendir(fd);
    if(!list){if(fd>=0)close(fd);return false;}
    legacy=0;size_t count=0;bool ok=true;
    while(true){
        errno=0;auto* e=readdir(list);
        if(!e){ok=!errno;break;}
        if(++count>256){ok=false;break;}
        std::string n=e->d_name;
        if(n.size()==44 && n.substr(36)==".json.gz")++legacy;
        if(n.size()==39 && n.compare(0,7,"launch-")==0 &&
            n.find_first_not_of("0123456789abcdef",7)==std::string::npos)out.push_back(n);
    }
    closedir(list);return ok;
}
inline bool removeGroup(int dir,const std::string& name){
    for(const auto suffix:{"-journal",""})if(unlinkat(dir,(name+suffix).c_str(),0) && errno!=ENOENT)return false;
    return true;
}
inline bool clearGroups(int dir){
    std::vector<std::string> names;size_t count;
    if(!groups(dir,names,count))return false;
    for(const auto& n:names)if(!removeGroup(dir,n))return false;
    return true;
}
}
