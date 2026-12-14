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
#include "../src/jsapi_browser/BrowserVisibilityCopy.h"
#include <cassert>
#include <filesystem>
#include <fstream>
#include <iostream>
namespace fs=std::filesystem;
static void put(const fs::path& p,const std::string& text,mode_t mode=0644)
{std::ofstream file(p);file<<text;file.close();assert(!chmod(p.c_str(),mode));}
static std::string bytes(const fs::path& p)
{std::ifstream f(p);return std::string(std::istreambuf_iterator<char>(f),{});}
int main()
{
    char temporary[]="/tmp/pen-copy-permissions-XXXXXX";assert(mkdtemp(temporary));fs::path root(temporary);
    auto reset=[&]{fs::remove_all(root);fs::create_directories(root/"libexec/visibility");};
    auto ready=[&](bool cpu=false){std::string error;return pen::PrepareVisibilityCopyRuntime(root.string(),cpu,error);};
    reset();assert(ready());put(root/"libexec/pen-vis-copy","helper");assert(!ready());
    for(unsigned failure=0;failure<10;++failure){
        reset();put(root/"visibility-transfer","worker-v1\n");put(root/"libexec/pen-vis-copy","unchanged helper",0444);
        put(root/"libexec/visibility/librga.so.2","unchanged library");
        if(!failure){
            assert(ready() && !access((root/"libexec/pen-vis-copy").c_str(),X_OK));
            assert(bytes(root/"libexec/pen-vis-copy")=="unchanged helper" && bytes(root/"libexec/visibility/librga.so.2")=="unchanged library");
            struct stat st;assert(!stat((root/"libexec/visibility/librga.so.2").c_str(),&st) && (st.st_mode&0777)==0644);
        }else{
            if(failure==1)put(root/"visibility-transfer","worker-v0\n");
            if(failure==2)put(root/"visibility-transfer","worker-v1");
            if(failure==3)assert(!chmod((root/"visibility-transfer").c_str(),0666));
            if(failure==4){fs::rename(root/"visibility-transfer",root/"target");fs::create_symlink(root/"target",root/"visibility-transfer");}
            if(failure==5){fs::remove(root/"visibility-transfer");assert(!mkfifo((root/"visibility-transfer").c_str(),0600));}
            if(failure==6)fs::remove(root/"libexec/visibility/librga.so.2");
            if(failure==7){fs::remove(root/"libexec/pen-vis-copy");fs::create_symlink(root/"visibility-transfer",root/"libexec/pen-vis-copy");}
            if(failure==8)assert(!chmod((root/"libexec/visibility/librga.so.2").c_str(),0666));
            assert(!ready(failure==9));
        }
    }
    fs::remove_all(root);std::cout<<"Actual runtime copy admission: marker, CPU rejection, symlink/FIFO, fixed executable restore and unchanged bytes passed\n";
}
