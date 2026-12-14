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
#include <cassert>
#include <cerrno>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <dirent.h>
#include <fcntl.h>
#include <filesystem>
#include <fstream>
#include <map>
#include <set>
#include <sstream>
#include <string>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <unistd.h>
#include <linux/input.h>

namespace fs=std::filesystem;
struct Node { int minor=64;bool direct=true,slots=true;int maximum=479; };
static std::map<std::string,Node> nodes;
static std::string denied,change_birth;
static Node* node(const char* path) {
    char resolved[4096];if(!realpath(path,resolved))return nullptr;
    auto found=nodes.find(resolved);return found==nodes.end()?nullptr:&found->second;
}
static int fake_stat(const char* path,struct stat* st) {
    if(path==denied){errno=EACCES;return -1;}
    const int rc=::stat(path,st);
    if(!rc)if(auto* item=node(path)){st->st_mode=S_IFCHR|0600;st->st_rdev=makedev(13,item->minor);}
    return rc;
}
static int fake_fstat(int fd,struct stat* st) {
    const int rc=::fstat(fd,st);const auto path="/proc/self/fd/"+std::to_string(fd);
    if(!rc)if(auto* item=node(path.c_str())){st->st_mode=S_IFCHR|0600;st->st_rdev=makedev(13,item->minor);}
    return rc;
}
static int fake_ioctl(int fd,unsigned long request,void* value) {
    auto* item=node(("/proc/self/fd/"+std::to_string(fd)).c_str());
    if(!item){errno=EINVAL;return -1;}
    if(!change_birth.empty()){std::ofstream(change_birth)<<"changed\n";change_birth.clear();}
    if(_IOC_NR(request)==_IOC_NR(EVIOCGPROP(1))) {
        std::memset(value,0,_IOC_SIZE(request));
        if(item->direct)static_cast<unsigned long*>(value)[0]=1ul<<INPUT_PROP_DIRECT;
        return 0;
    }
    auto* axis=static_cast<input_absinfo*>(value);*axis={};
    const auto code=_IOC_NR(request)-_IOC_NR(EVIOCGABS(0));
    switch(code) {
    case ABS_MT_SLOT:if(!item->slots)return -1;axis->maximum=4;break;
    case ABS_MT_TRACKING_ID:axis->maximum=65535;break;
    case ABS_MT_POSITION_X:axis->maximum=item->maximum;break;
    case ABS_MT_POSITION_Y:axis->maximum=799;break;
    default:return -1;
    }
    return 0;
}
#define stat(...) fake_stat(__VA_ARGS__)
#define fstat(...) fake_fstat(__VA_ARGS__)
#define ioctl(...) fake_ioctl(__VA_ARGS__)
#include "../src/jsapi_browser/BrowserTouchDevice.cpp"
#undef stat
#undef fstat
#undef ioctl

static void put(const std::string& path,const std::string& value) {
    fs::create_directories(fs::path(path).parent_path());std::ofstream(path)<<value;
}
int main() {
    using namespace browser::display;
    char pattern[]="/tmp/pb-touch-selection-XXXXXX";const std::string root=mkdtemp(pattern);
    TouchDiscoveryRoots paths;paths.dev=root+"/dev";paths.sys=root+"/sys";
    paths.platform=root+"/platform";paths.proc=root+"/proc";paths.drm=root+"/drm";
    const auto clients=paths.drm+"/0/clients",process=paths.proc+"/123";
    put(clients,"command pid dev master a uid magic\ncompositor 123 0 y y 0 1\n");
    std::string process_stat="123 (compositor) S";for(int i=0;i<18;++i)process_stat+=" 0";
    process_stat+=" 12345\n";put(process+"/stat",process_stat);
    const auto configured=paths.dev+"/by-path/old-touch";
    auto add=[&](int index,bool external=false) {
        const auto event="event"+std::to_string(index),path=paths.dev+"/"+event;
        put(path,"");nodes[path].minor=64+index;
        const auto physical=paths.platform+(external?"/usb1/input":"/i2c/input")+std::to_string(index);
        fs::create_directories(physical);put(paths.sys+"/"+event+"/dev","13:"+std::to_string(64+index)+"\n");
        fs::create_directory_symlink(physical,paths.sys+"/"+event+"/device");
        fs::create_directories(process+"/fd");fs::create_symlink(path,process+"/fd/"+std::to_string(index+10));
        return path;
    };
    const auto first=add(0);TouchCalibration calibration;
    calibration.width=800;calibration.height=254;calibration.rotation=270;calibration.x=113;
    auto select=[&]{return resolveTouchDevice(configured,calibration,"/dev/dri/card0",paths);};
    assert(select().path==first && select().source=="active_compositor");
    nodes[first].direct=false;assert(select().error=="touch-master-no-candidate");nodes[first].direct=true;
    nodes[first].slots=false;assert(select().path.empty());nodes[first].slots=true;
    nodes[first].maximum=200;assert(select().path.empty());nodes[first].maximum=479;
    denied=configured;assert(select().error=="configured-touch-unreadable");denied.clear();
    const auto second=add(1);assert(select().error=="touch-master-ambiguous");
    fs::create_directories(fs::path(configured).parent_path());fs::create_symlink(first,configured);
    assert(select().path==configured && select().source=="system_cfg");
    nodes[first].direct=false;assert(select().error=="configured-touch-unusable");nodes[first].direct=true;
    fs::remove(configured);fs::remove(process+"/fd/11");
    const auto external=add(2,true);assert(select().path==first);
    change_birth=process+"/stat";assert(select().error=="touch-master-changed");put(process+"/stat",process_stat);
    put(clients,"command pid dev master a uid magic\na 123 0 y y 0 1\nb 456 0 y y 0 2\n");
    assert(select().error=="touch-master-unavailable");
    put(clients,"command pid dev master a uid magic\ncompositor 123 0 y y 0 1\n");
    fs::remove(process+"/fd/10");assert(select().error=="touch-master-no-candidate");
    fs::remove_all(root);
    puts("Actual touch selector: configured-first, missing-only discovery, unique active owner, Type-B/direct, bounds, external and stale rejection passed");
}
