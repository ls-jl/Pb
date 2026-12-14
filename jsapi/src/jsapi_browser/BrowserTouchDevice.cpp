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
#include "BrowserTouchDevice.h"
#include "../../../chromium/platform/pen-touch-calibration.h"
#include <cerrno>
#include <cstdio>
#include <cstdlib>
#include <dirent.h>
#include <fcntl.h>
#include <fstream>
#include <limits.h>
#include <set>
#include <sstream>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <unistd.h>

namespace browser { namespace display {
namespace {
bool decimal(const std::string& value) {
    return !value.empty() && value.size()<12 && value.find_first_not_of("0123456789")==std::string::npos;
}
std::string text(const std::string& path) {
    std::ifstream input(path.c_str(),std::ios::binary);
    char data[65537];input.read(data,sizeof(data));
    return input.bad() || !input.eof() ? "" : std::string(data,static_cast<size_t>(input.gcount()));
}
std::string link(const std::string& path) {
    char value[PATH_MAX];const auto size=readlink(path.c_str(),value,sizeof(value));
    return size<=0 || size==sizeof(value)?"":std::string(value,static_cast<size_t>(size));
}
std::string birth(const std::string& path) {
    const auto value=text(path+"/stat");const auto end=value.rfind(')');
    if(end==std::string::npos)return "";
    std::istringstream fields(value.substr(end+1));std::string field;
    for(unsigned i=0;i<20;++i)if(!(fields>>field))return "";
    return decimal(field)?field:"";
}
int master(const std::string& path,unsigned card) {
    std::istringstream input(text(path));std::string line;
    if(!std::getline(input,line) || line.find("master")==std::string::npos)return -1;
    int result=-1;unsigned rows=0;
    while(std::getline(input,line)) {
        std::istringstream row(line);std::string command,extra;unsigned long pid,device,uid,magic;char owner,auth;
        if(++rows>256 || !(row>>command>>pid>>device>>owner>>auth>>uid>>magic) || (row>>extra))return -1;
        if(owner!='y' && owner!='n')return -1;
        if(owner=='y' && device==card) {
            if(result!=-1 || pid<=1 || pid>INT_MAX)return -1;
            result=static_cast<int>(pid);
        }
    }
    return result;
}
bool probe(const std::string& path,const TouchCalibration& calibration,struct stat& identity) {
    const int fd=open(path.c_str(),O_RDONLY|O_NONBLOCK|O_CLOEXEC);
    if(fd<0)return false;
    unsigned long props[(INPUT_PROP_MAX+sizeof(long)*8)/(sizeof(long)*8)]={0};
    struct input_absinfo x{},y{},slots{},tracking{};
    const unsigned bits=sizeof(long)*8;
    pen_touch_config config{};config.width=calibration.width;config.height=calibration.height;config.rotation=calibration.rotation;
    const bool valid=!fstat(fd,&identity) && S_ISCHR(identity.st_mode) && major(identity.st_rdev)==13 &&
        ioctl(fd,EVIOCGPROP(sizeof(props)),props)>=0 && (props[INPUT_PROP_DIRECT/bits]&(1ul<<(INPUT_PROP_DIRECT%bits))) &&
        !ioctl(fd,EVIOCGABS(ABS_MT_SLOT),&slots) && slots.minimum==0 && slots.maximum>=0 && slots.maximum<PEN_TOUCH_SLOTS &&
        !ioctl(fd,EVIOCGABS(ABS_MT_TRACKING_ID),&tracking) && tracking.maximum>tracking.minimum &&
        !ioctl(fd,EVIOCGABS(ABS_MT_POSITION_X),&x) && !ioctl(fd,EVIOCGABS(ABS_MT_POSITION_Y),&y) &&
        pen_touch_calibration_apply(&config,calibration.x,calibration.y,&x,&y);
    close(fd);return valid;
}
bool integrated(const TouchDiscoveryRoots& roots,const std::string& event,dev_t number) {
    std::string device=text(roots.sys+"/"+event+"/dev");unsigned a=0,b=0;char extra;
    if(std::sscanf(device.c_str(),"%u:%u %c",&a,&b,&extra)!=2 || makedev(a,b)!=number)return false;
    char path[PATH_MAX];if(!realpath((roots.sys+"/"+event+"/device").c_str(),path))return false;
    const std::string resolved(path);
    return resolved.compare(0,roots.platform.size()+1,roots.platform+"/")==0 &&
        resolved.find("/usb")==std::string::npos && resolved.find("/virtual/")==std::string::npos;
}
} // namespace
TouchDeviceResult resolveTouchDevice(const std::string& configured,const TouchCalibration& calibration,
    const std::string& drmDevice,const TouchDiscoveryRoots& roots) {
    TouchDeviceResult result;
    if(configured.compare(0,roots.dev.size()+1,roots.dev+"/") || configured.size()>255) {
        result.error="touch-config-invalid";return result;
    }
    struct stat configuredStat{};
    if(!stat(configured.c_str(),&configuredStat)) {
        struct stat opened{};
        if(probe(configured,calibration,opened) && opened.st_rdev==configuredStat.st_rdev) {
            result.path=configured;result.source="system_cfg";
        } else result.error="configured-touch-unusable";
        return result;
    }
    if(errno!=ENOENT) {result.error="configured-touch-unreadable";return result;}
    const std::string prefix="/dev/dri/card";
    if(drmDevice.compare(0,prefix.size(),prefix) || !decimal(drmDevice.substr(prefix.size()))) {
        result.error="touch-panel-unresolved";return result;
    }
    const auto cardText=drmDevice.substr(prefix.size());
    const unsigned card=static_cast<unsigned>(std::strtoul(cardText.c_str(),nullptr,10));
    const auto clients=roots.drm+"/"+cardText+"/clients";
    const int pid=master(clients,card);
    if(pid<0){result.error="touch-master-unavailable";return result;}
    const auto process=roots.proc+"/"+std::to_string(pid);
    const auto started=birth(process);
    if(started.empty()){result.error="touch-master-unavailable";return result;}
    DIR* directory=opendir((process+"/fd").c_str());
    if(!directory){result.error="touch-master-unreadable";return result;}
    std::set<dev_t> found;std::string chosen;unsigned count=0;bool bounded=true;
    while(dirent* row=readdir(directory)) {
        if(row->d_name[0]=='.')continue;
        if(++count>4096){bounded=false;break;}
        const auto fdPath=process+"/fd/"+row->d_name;
        const auto path=link(fdPath);
        if(path.compare(0,roots.dev.size()+6,roots.dev+"/event") ||
            !decimal(path.substr(roots.dev.size()+6)))continue;
        struct stat st{},held{};
        if(!probe(path,calibration,st) || stat(fdPath.c_str(),&held) || held.st_rdev!=st.st_rdev ||
            !integrated(roots,path.substr(roots.dev.size()+1),st.st_rdev))continue;
        found.insert(st.st_rdev);chosen=path;
    }
    closedir(directory);
    if(!bounded || birth(process)!=started || master(clients,card)!=pid) {
        result.error="touch-master-changed";return result;
    }
    if(found.size()!=1){result.error=found.empty()?"touch-master-no-candidate":"touch-master-ambiguous";return result;}
    result.path=chosen;result.source="active_compositor";return result;
}
} }
