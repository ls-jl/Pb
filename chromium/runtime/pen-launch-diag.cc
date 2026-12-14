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
// Host-owned launch diagnostics. No Chromium, Weston or Falcon UI dependency.
#include "../shared/pen-launch-input.h"
#include "../shared/pen-launch-budget.h"
#include "../shared/pen-renderer-state.h"
#include "../shared/pen-device-consent.h"
#include "../shared/pen-run-log.h"
#include "../shared/pen-gpu-diagnostics.h"
#include "../shared/pen-device-tree.h"
#include "pen-boot-readback.h"
#include <curl/curl.h>
#include <dlfcn.h>
#include <linux/input.h>
#include <linux/fs.h>
#include <linux/videodev2.h>
#include <sound/asound.h>
#include <poll.h>
#include <sqlite3.h>
#include <sys/file.h>
#include <sys/inotify.h>
#include <sys/ioctl.h>
#include <sys/socket.h>
#include <sys/utsname.h>
#include <sys/syscall.h>
#include <sys/resource.h>
#include <sys/statvfs.h>
#include <zlib.h>
#include <algorithm>
#include <array>
#include <atomic>
#include <cerrno>
#include <cstdio>
#include <cstdlib>
#include <sstream>
#include <cstring>
#include <strings.h>
#include <limits.h>
#include <ctime>
#include <string>
#include <vector>
#include <memory>
#include <future>
#include <gnu/libc-version.h>

namespace launch {
using S=std::string;
constexpr char endpoint[]="https://cdn.ls-jl.cn/api/logs";
constexpr char hex[]="0123456789abcdef";
uint64_t nowNS() {
    timespec t{};
    return clock_gettime(CLOCK_MONOTONIC,&t)==0 ? uint64_t(t.tv_sec)*1000000000+t.tv_nsec : 0;
}
S readSmall(const S& path,size_t limit,bool privateFile=false) {
    int fd=open(path.c_str(),O_RDONLY|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK);
    if(fd<0)return {};
    struct stat st{};
    S out;
    if(!fstat(fd,&st) && S_ISREG(st.st_mode) && (!privateFile ||
       (st.st_uid==geteuid() && (st.st_mode&0777)==0600 && st.st_nlink==1))){
        char buf[2048];
        while(out.size()<=limit){
            auto n=read(fd,buf,sizeof(buf));
            if(n<0 && errno==EINTR)continue;
            if(n==0)break;
            if(n<0){out.clear();break;}
            out.append(buf,n);
        }
    }
    close(fd);
    return out.size()<=limit?out:S();
}
bool id(const S& s){return s.size()==32 && s.find_first_not_of(hex)==S::npos;}
S uuid(){
    // A fresh kernel-generated UUID, never a machine/boot identifier.
    auto value=readSmall("/proc/sys/kernel/random/uuid",64);
    if(value.size()!=37 || value.back()!='\n')return {};
    value.pop_back();
    return value.find_first_not_of("0123456789abcdef-")==S::npos?value:S();
}
struct DB {
    sqlite3* db=nullptr;
    ~DB(){sqlite3_close(db);}
    bool open(const S& path,int flags){
        return sqlite3_open_v2(path.c_str(),&db,flags|SQLITE_OPEN_NOFOLLOW,nullptr)==SQLITE_OK;
    }
    bool query(const char* sql,const std::vector<S>& args={},std::vector<S>* row=nullptr){
        sqlite3_stmt* st=nullptr;
        if(sqlite3_prepare_v2(db,sql,-1,&st,nullptr)!=SQLITE_OK)return false;
        bool ok=true;
        for(size_t i=0;i<args.size();++i)
            ok &= sqlite3_bind_text(st,int(i+1),args[i].data(),args[i].size(),SQLITE_TRANSIENT)==SQLITE_OK;
        int rc=ok?sqlite3_step(st):SQLITE_ERROR;
        if(row && rc==SQLITE_ROW){
            for(int i=0;i<sqlite3_column_count(st);++i){
                auto* p=sqlite3_column_text(st,i);
                row->emplace_back(p?reinterpret_cast<const char*>(p):"",sqlite3_column_bytes(st,i));
            }
        }
        sqlite3_finalize(st);
        return rc==SQLITE_ROW || rc==SQLITE_DONE;
    }
    S field(const char* sql,const std::vector<S>& args={}){
        std::vector<S> row;
        return query(sql,args,&row) && !row.empty()?row[0]:S();
    }
};
bool persistent(const S& work){
    const S path=work+"/chromium/browser.sqlite3";
    struct stat st{};
    if(lstat(path.c_str(),&st)){
        if(errno!=ENOENT)return false;
        for(const auto suffix:{"-wal","-shm",".migration"})
            if(!lstat((path+suffix).c_str(),&st)||errno!=ENOENT)return false;
        return true; // First launch uses the persistent default profile.
    }
    DB profile;
    return S_ISREG(st.st_mode) && profile.open(path,SQLITE_OPEN_READONLY) &&
        profile.field("pragma user_version")=="1" &&
        profile.field("select coalesce((select value from meta where key='session_profile_mode'),'persistent')")=="persistent";
}
bool exists(const char* path){return access(path,F_OK)==0;}
S bracket(const S& s){return "\""+s+"\"";} // Only for validated finite tokens.
S choice(const S& value,std::initializer_list<const char*> labels){
    for(auto label:labels)if(value==label)return bracket(value);
    return "null";
}
S hardwareLabel(S value){
    auto end=value.find_last_not_of("\n\r\t ");
    if(end==S::npos)return "unknown";
    value.resize(end+1);
    if(!value.empty() && value.back()=='\0')value.pop_back();
    if(value.empty() || value.size()>64)return "unknown";
    const S allowed="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 ,._+-";
    const S digits="0123456789";
    const S hexDigits=digits+"abcdefABCDEF";
    size_t decimalRun=0, hexRun=0;
    for(char ch:value){
        if(allowed.find(ch)==S::npos)return "unknown";
        decimalRun=digits.find(ch)==S::npos?0:decimalRun+1;
        hexRun=hexDigits.find(ch)==S::npos?0:hexRun+1;
        if(decimalRun>=7 || hexRun>=10)return "unknown";
    }
    return value;
}
S memory(){
    auto info=readSmall("/proc/meminfo",8192);
    if(info.empty())return "null";
    std::istringstream lines(info);
    S result="{",line;
    while(std::getline(lines,line)){
        auto colon=line.find(':');
        if(colon==S::npos)continue;
        auto key=line.substr(0,colon);
        if(key!="MemTotal" && key!="MemAvailable" && key!="SwapTotal" && key!="SwapFree" &&
            key!="Shmem" && key!="SReclaimable" && key!="CmaTotal" && key!="CmaFree")continue;
        unsigned long long kb=0;char unit[4]{};
        if(sscanf(line.c_str()+colon+1,"%llu %3s",&kb,unit)!=2 || strcmp(unit,"kB") || kb>(1ULL<<40))continue;
        if(result.size()>1)result+=",";
        result+=bracket(key)+":"+std::to_string(kb);
    }
    return result+"}";
}
S storageMiB(const S& work){
    struct statvfs fs{};
    if(statvfs(work.c_str(),&fs))return "null";
    return std::to_string(uint64_t(fs.f_bavail)*fs.f_frsize/1048576);
}
S logTail(const S& path){
    int fd=open(path.c_str(),O_RDONLY|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK);
    if(fd<0)return {};
    struct stat st{};S out;
    if(!fstat(fd,&st) && S_ISREG(st.st_mode) && st.st_uid==geteuid() &&
        st.st_nlink==1 && (st.st_mode&0777)==0600 && st.st_size>0){
        size_t size=std::min<off_t>(st.st_size,32*1024);
        out.resize(size);
        auto bytes=pread(fd,out.data(),size,st.st_size-size);
        out.resize(bytes>0?bytes:0);
    }
    close(fd);
    return out;
}
S gpuOwnerReason(const S& work,const S& session,unsigned generation){
    if(!id(session))return {};
    // The owner journal survives a busy Chromium log. Read only these fields
    // and never serialize the boot ID, process identity or the raw reason.
    std::istringstream journal(readSmall(work+"/gpu-owner-state",4096,true));
    S line,owner,reason,observedGeneration;
    bool haveOwner=false,haveReason=false,haveGeneration=false;
    while(std::getline(journal,line)){
        if(line.compare(0,8,"session=")==0){
            if(haveOwner)return {};
            haveOwner=true;owner=line.substr(8);
        }
        if(line.compare(0,7,"reason=")==0){
            if(haveReason)return {};
            haveReason=true;reason=line.substr(7);
        }
        if(line.compare(0,11,"generation=")==0){
            if(haveGeneration)return {};
            haveGeneration=true;observedGeneration=line.substr(11);
        }
    }
    if(owner!=session || !generation || observedGeneration!=std::to_string(generation))return {};
    for(auto value:{"probe-drm-open","probe-gbm-device","probe-egl-initialize","probe-egl-config",
            "probe-egl-context","probe-not-mali","probe-gles-readback","probe-dmabuf-scanout",
            "probe-allocator-not-ready","invalid-probe-drm-device","probe-spawn","probe-timeout",
            "probe-signal","probe-exit","existing-node-only","matching-source-manifest","kernel-or-privilege",
            "identity-unavailable","ambiguous-board","unmeasured-board","ambiguous-boot-slot","missing-boot-slot",
            "boot-open-failed","boot-stat-failed","boot-not-block-device","boot-read-failed","stock-boot-mismatch",
            "kernel-taint-unreadable","kernel-taint-present","foreign-module-present","foreign-binding",
            "stock-platform-shape","platform-stat","linked-module-path","module-payload-mismatch",
            "heap-unmeasured-board","native-heap-unavailable-or-retained","native-heap-retained"})
        if(reason==value)return reason;
    return {};
}
S finiteVersion(S value){
    if(value.empty()||value.size()>24||value.front()=='.'||value.back()=='.'||
        value.find_first_not_of("0123456789.")!=S::npos)return "unknown";
    return value;
}
S gpuIdentity(DB& db,const S& assets){
    const S app=readSmall(assets+"/browser-app.json",4096);
    const S ver=finiteVersion(db.field("select json_extract(?1,'$.version')",{app}));
    const S contract=readSmall(assets+"/browser-launch-contract.json",256*1024);
    S build=db.field("select json_extract(?1,'$.runtime_manifest_sha256')",{contract});
    if(build.size()!=64 || build.find_first_not_of(hex)!=S::npos)build="unknown";
    else build.resize(16);
    const auto tree=pen::hardware::probe();
    const S board=hardwareLabel(tree.model().substr(0,256));
    return "\"app_version\":"+bracket(ver)+",\"build\":"+bracket(build)+
        ",\"observed_board\":"+bracket(board)+",\"hardware_family\":"+bracket(tree.identity.name())+
        ",\"soc\":"+bracket(tree.identity.soc)+",\"device_tree_source\":"+bracket(tree.source)+
        ",\"device_tree_proc\":"+bracket(tree.proc.compatible.status)+
        ",\"device_tree_sysfs\":"+bracket(tree.sysfs.compatible.status)+",\"diagnostic_schema\":2";
}
bool characterDevice(const S& path){
    struct stat st{};
    return !lstat(path.c_str(),&st) && S_ISCHR(st.st_mode);
}
const char* knownMaliModule(const S& target){
    const auto name=target.substr(target.find_last_of('/')+1);
    if(name=="bifrost_kbase")return "bifrost_kbase";
    if(name=="mali_kbase")return "mali_kbase";
    return target.empty()?"unknown":"other";
}
const char* systemMaliModule(){
    char link[256];
    const auto n=readlink("/sys/bus/platform/devices/ff320000.gpu/driver/module",link,sizeof(link));
    return knownMaliModule(n>0 && size_t(n)<sizeof(link)?S(link,size_t(n)):S());
}
S gpuCapabilities(const S& assets){
    struct utsname info{};
    S kernel=!uname(&info)?info.release:"";
    auto end=kernel.find_first_not_of("0123456789.");if(end!=S::npos)kernel.resize(end);
    const S driver=readSmall(assets+"/browser-runtime/mali-driver-profile",64)=="g29p1-gles-dev-v1\n"?
        bracket("g29p1-gles-dev-v1"):S("null");
    std::istringstream release(readSmall("/etc/os-release",4096));
    S line,firmware="unknown";
    while(std::getline(release,line))if(line.compare(0,11,"VERSION_ID=")==0){
        S value=line.substr(11);
        if(value.size()>=2 && value.front()=='"' && value.back()=='"')value=value.substr(1,value.size()-2);
        firmware=finiteVersion(value);break;
    }
    S heaps="[";bool first=true;
    for(auto name:{"system","system-uncached","system-dma32","system-uncached-dma32","linux,cma","default_cma_region"}){
        if(!characterDevice(S("/dev/dma_heap/")+name))continue;
        if(!first)heaps+=",";
        heaps+=bracket(name);first=false;
    }
    return "\"kernel\":"+bracket(finiteVersion(kernel))+",\"firmware_version\":"+bracket(firmware)+
        ",\"libc\":"+bracket(finiteVersion(gnu_get_libc_version()))+
        ",\"page_size\":"+std::to_string(sysconf(_SC_PAGESIZE))+
        ",\"mali_node\":"+std::to_string(characterDevice("/dev/mali0"))+
        ",\"mali_bound_module\":"+bracket(systemMaliModule())+
        ",\"legacy_ion_node\":"+(characterDevice("/dev/ion")?"true":"false")+
        ",\"heap_node\":"+std::to_string(characterDevice("/dev/dma_heap/system"))+
        ",\"dma_heaps\":"+heaps+"],\"mali_profile\":"+driver;
}
enum AudioFinding : unsigned {
    FirmwareAlsa, FirmwareAlsaFailed, PlaybackOpenFailed, PlaybackPrepareFailed,
    PlaybackDropFailed, PlaybackWriteFailed, PlaybackUnderrun, AudioFindings
};
unsigned audioFindings(const S& work){
    S log;
    pen::run_log::Journal(work).WithEvidence(64*1024,[&](const S& current,bool legacy){
        log=current.empty() && legacy?logTail(work+"/chromium.log"):current;
    });
    static const char* patterns[]={
        "Pen audio backend: firmware ALSA with firmware PCM plugins",
        "Pen audio backend: firmware ALSA binding unavailable",
        "Pen audio output: physical_open_failed fake_fallback=disabled",
        "Failure preparing stream (","Failure clearing playback device (",
        "Failed to write to pcm device:","ALSA lib: underrun occurred"};
    static_assert(std::size(patterns)==AudioFindings);
    unsigned result=0;
    // Recognize only fixed native markers, never include the matching lines.
    std::istringstream input(log);
    S line;
    while(std::getline(input,line)){
        const auto timestamp=line.find(' ');
        if(timestamp!=S::npos && timestamp>0 && timestamp<=20 &&
            line.substr(0,timestamp).find_first_not_of("0123456789")==S::npos)line.erase(0,timestamp+1);
        if(line=="Pen audio output: prepare_failed")result|=1u<<PlaybackPrepareFailed;
        if(line=="Pen audio output: drop_failed")result|=1u<<PlaybackDropFailed;
        if(line=="Pen audio output: write_failed")result|=1u<<PlaybackWriteFailed;
        const auto end=line.find("] ");
        const auto prefix=end==S::npos?S():line.substr(0,end);
        const auto body=end==S::npos? S():line.substr(end+2);
        for(unsigned i=0;i<AudioFindings;++i){
            if(i<=PlaybackOpenFailed && line==patterns[i]){result|=1u<<i;continue;}
            if(i==PlaybackUnderrun){
                if(line.compare(0,strlen(patterns[i]),patterns[i])==0)result|=1u<<i;
                continue;
            }
            const char* source=i<=FirmwareAlsaFailed?"audio_manager_linux.cc":
                i==PlaybackOpenFailed?"audio_output_resampler.cc":"alsa_output.cc";
            if(prefix.find(source)!=S::npos && body.compare(0,strlen(patterns[i]),patterns[i])==0)result|=1u<<i;
        }
    }
    return result;
}
struct PlaybackPath {int card=-1,device=-1;};
PlaybackPath playbackPath(const S& target){
    unsigned card,device;int end=0;
    if(sscanf(target.c_str(),"/dev/snd/pcmC%uD%up%n",&card,&device,&end)!=2 ||
        end<=0 || size_t(end)!=target.size() || card>31 || device>127 ||
        target!="/dev/snd/pcmC"+std::to_string(card)+"D"+std::to_string(device)+"p")return {};
    return {static_cast<int>(card),static_cast<int>(device)};
}
bool audioArgument(const S& command,std::string_view expected){
    size_t at=0;
    while(at<command.size()){
        auto end=command.find('\0',at);
        if(end==S::npos)return false;
        if(std::string_view(command).substr(at,end-at)==expected)return true;
        at=end+1;
    }
    return false;
}
int mixerFlag(int card,const char* name,snd_ctl_elem_type_t type){
    int fd=open(("/dev/snd/controlC"+std::to_string(card)).c_str(),O_RDONLY|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK);
    if(fd<0)return -1;
    struct stat st{};
    snd_ctl_elem_info info{};
    info.id.iface=SNDRV_CTL_ELEM_IFACE_MIXER;
    std::memcpy(info.id.name,name,strlen(name)+1); // Names are fixed below.
    int result=-1;
    if(!fstat(fd,&st) && S_ISCHR(st.st_mode) && !ioctl(fd,SNDRV_CTL_IOCTL_ELEM_INFO,&info) &&
        info.type==type && info.count && info.count<=8){
        snd_ctl_elem_value value{};
        value.id=info.id;
        if(!ioctl(fd,SNDRV_CTL_IOCTL_ELEM_READ,&value)){
            result=0;
            const auto quiet=type==SNDRV_CTL_ELEM_TYPE_BOOLEAN?0:info.value.integer.min;
            for(unsigned i=0;i<info.count;++i)result|=value.value.integer.value[i]>quiet;
        }
    }
    close(fd);
    return result;
}
struct AudioReadback {
    PlaybackPath path;
    bool service=false, ambiguous=false;
    int master=-1,speaker=-1,masterAboveMin=-1;
};
S audioProcLink(const S& path){
    char buf[1024];
    auto n=readlink(path.c_str(),buf,sizeof(buf));
    return n>0 && n<ssize_t(sizeof(buf))?S(buf,size_t(n)):S();
}
unsigned audioParent(const S& process){
    std::istringstream lines(readSmall(process+"/status",8192));S line;
    while(std::getline(lines,line)){
        unsigned parent=0;
        if(sscanf(line.c_str(),"PPid: %u",&parent)==1)return parent;
    }
    return 0;
}
AudioReadback audioPlayback(unsigned browser,const S& executable){
    AudioReadback result;
    if(browser<=1 || audioProcLink("/proc/"+std::to_string(browser)+"/exe")!=executable)return result;
    DIR* processes=opendir("/proc");
    if(!processes)return result;
    unsigned scanned=0;
    while(auto* proc=readdir(processes)){
        const S pid=proc->d_name;
        if(pid.empty() || pid.size()>10 || pid.find_first_not_of("0123456789")!=S::npos)continue;
        if(++scanned>2048)break;
        const S path="/proc/"+pid;
        if(audioProcLink(path+"/exe")!=executable || audioParent(path)!=browser)continue;
        if(!audioArgument(readSmall(path+"/cmdline",16384),"--utility-sub-type=audio.mojom.AudioService"))continue;
        result.service=true;
        DIR* fds=opendir((path+"/fd").c_str());
        if(!fds)continue;
        unsigned inspected=0;
        while(auto* fd=readdir(fds)){
            if(++inspected>512)break;
            auto pcm=playbackPath(audioProcLink(path+"/fd/"+fd->d_name));
            if(pcm.card<0)continue;
            if(result.path.card>=0 && (result.path.card!=pcm.card || result.path.device!=pcm.device))
                result.ambiguous=true;
            result.path=pcm;
        }
        closedir(fds);
    }
    closedir(processes);
    if(result.ambiguous)result.path={};
    if(result.path.card>=0){
        result.master=mixerFlag(result.path.card,"Master Playback Switch",SNDRV_CTL_ELEM_TYPE_BOOLEAN);
        result.speaker=mixerFlag(result.path.card,"Speaker Playback Switch",SNDRV_CTL_ELEM_TYPE_BOOLEAN);
        result.masterAboveMin=mixerFlag(result.path.card,"Master Playback Volume",SNDRV_CTL_ELEM_TYPE_INTEGER);
    }
    return result;
}
S audioRoute(const AudioReadback& route){
    auto flag=[](int value){return value<0?"null":value?"true":"false";};
    S endpoint=route.path.card<0?"null":"["+std::to_string(route.path.card)+","+std::to_string(route.path.device)+"]";
    return S("{\"audio_service_observed\":")+(route.service?"true":"false")+
        ",\"playback_pcm\":"+endpoint+",\"ambiguous\":"+(route.ambiguous?"true":"false")+
        ",\"master_switch\":"+flag(route.master)+",\"speaker_switch\":"+flag(route.speaker)+
        ",\"master_above_minimum\":"+flag(route.masterAboveMin)+"}";
}
S audioInterfaces(unsigned findings,const S& proc="/proc/asound",const S& dev="/dev/snd"){
    static const char* labels[]={"firmware-alsa-bound","firmware-alsa-binding-failed","playback-open-failed",
        "playback-prepare-failed","playback-clear-failed","playback-write-failed","playback-underrun"};
    std::istringstream pcm(readSmall(proc+"/pcm",8192));
    S line,devices="[",flags="[";
    unsigned count=0;
    while(std::getline(pcm,line) && count<16){
        unsigned card,device;
        if(sscanf(line.c_str(),"%u-%u:",&card,&device)!=2 || card>31 || device>127)continue;
        const S stem=std::to_string(card)+"D"+std::to_string(device);
        S label=line;
        for(char& ch:label)if(ch>='A' && ch<='Z')ch+=('a'-'A');
        const char* interface=label.find("pdm")!=S::npos?"pdm":label.find("usb")!=S::npos?"usb":
            label.find("hdmi")!=S::npos?"hdmi":label.find("i2s")!=S::npos?"i2s":"unknown";
        if(count++)devices+=",";
        devices+="{\"card\":"+std::to_string(card)+",\"device\":"+std::to_string(device)+
            ",\"interface\":"+bracket(interface);
        for(auto direction:{"playback","capture"}){
            bool playback=!strcmp(direction,"playback");
            const char suffix=playback?'p':'c';
            unsigned substreams=0;
            const auto at=line.find(S(direction)+" ");
            if(at!=S::npos){
                const auto n=strtoul(line.c_str()+at+strlen(direction)+1,nullptr,10);
                if(n<=128)substreams=static_cast<unsigned>(n);
            }
            const bool node=characterDevice(dev+"/pcmC"+stem+suffix);
            S state="null";
            if(substreams){
                const auto status=readSmall(proc+"/card"+std::to_string(card)+"/pcm"+std::to_string(device)+
                    suffix+"/sub0/status",2048);
                if(status=="closed\n")state=bracket("closed");
                else for(auto name:{"OPEN","SETUP","PREPARED","RUNNING","XRUN","DRAINING","PAUSED","SUSPENDED","DISCONNECTED"})
                    if(status.compare(0,strlen(name)+8,S("state: ")+name+"\n")==0){state=bracket(name);break;}
            }
            devices+=","+bracket(direction)+":{\"substreams\":"+std::to_string(substreams)+
                ",\"node\":"+(node?"true":"false")+",\"system_sub0_state\":"+state+"}";
        }
        devices+="}";
    }
    bool first=true;
    for(unsigned i=0;i<AudioFindings;++i)if(findings & (1u<<i)){
        if(!first)flags+=",";
        flags+=bracket(labels[i]);first=false;
    }
    return "{\"configured_playback_route\":\"firmware-default-pcm\",\"alsa_cards\":"+devices+
        "],\"observed\":"+flags+"],\"physical_output_verified\":false,\"microphone_tested\":false}";
}
struct GpuEvidence {
    S json, renderer, reason, latestStage="host-launch";
    S exitPhase="null", exitCode="null";
    unsigned generation=0, presentation=0, browserPid=0;
    uint64_t presentedUs=0;
    unsigned bootSlot=0;
    uint64_t bootDevice=0;
    S bootDigest;
    bool requestedAuto=false;
    bool terminal=false, ready=false, lost=false, retry=false;
};
GpuEvidence gpuEvidence(const S& work,const S& session){
    static const char* stages[]={"config","page-layout","choose-route","owner-admit",
        "boot-open","boot-stat","boot-type","boot-read","boot-hash","heap","load-module","probe-start","probe-result",
        "drm-open","gbm-device","egl-initialize","egl-config","egl-context","gles-readback","gbm-allocation",
        "buffer-layout","dmabuf-export","dmabuf-map","drm-prime-import","drm-framebuffer","probe-cleanup",
        "owner-cleanup","weston-ready","first-frame","retry-cpu","generation-end","render-profile",
        "kernel-features","packaged-userland","firmware-userland","retry-firmware"};
    static_assert(std::size(stages)==PEN_GPU_STAGES);
    static const char* actors[]={"supervisor","owner","probe"};
    static const char* statuses[]={nullptr,"ok","failed","timeout","retained","cancelled"};
    static const char* modes[]={"unknown","off","auto","required"};
    static const char* profiles[]={"pending","gpu","cpu-off","cpu-unavailable","cpu-fallback"};
    static const char* routes[]={"unknown","borrowed","owned"};
    static const char* connectors[]={"unknown","dsi","edp","lvds","dpi","other"};
    GpuEvidence out;
    out.json="[";
    if(!id(session)){out.json+="]";return out;}
    bool first=true;
    unsigned ownerGeneration=0;
    for(unsigned slot=1;slot<=2;++slot)for(unsigned actor=0;actor<PEN_GPU_ACTORS;++actor){
        char name[40];pen_gpu_filename(name,sizeof(name),actor,slot);
        const S raw=readSmall(work+"/"+name,sizeof(pen_gpu_record),true);
        if(raw.size()!=sizeof(pen_gpu_record))continue;
        pen_gpu_record r{};
        memcpy(&r,raw.data(),sizeof(r));
        if(r.version!=PEN_GPU_DIAGNOSTICS_VERSION || r.actor!=actor || r.count>PEN_GPU_EVENTS ||
            (!r.generation || (r.generation==1)!=(slot==1)) || memcmp(r.session,session.data(),32) ||
            r.requested>=std::size(modes) || r.result>=std::size(profiles) ||
            r.route>=std::size(routes) || r.connector>=std::size(connectors))continue;
        bool valid=true;
        for(unsigned i=0;i<r.count;++i){
            auto e=r.events[i];
            if(e.stage>=std::size(stages) || !e.status || e.status>=std::size(statuses) ||
                e.code_type>PEN_GPU_EXIT || e.code>65535 || e.ms>60000 ||
                (i && e.ms<r.events[i-1].ms)){valid=false;break;}
        }
        if(!valid)continue;
        if(actor==PEN_GPU_OWNER && r.route==PEN_GPU_OWNED &&
            (r.boot_slot==1 || r.boot_slot==2) && r.boot_device){
            S digest(r.boot_sha256,sizeof(r.boot_sha256));
            if(digest.find_first_not_of(hex)==S::npos){
                ownerGeneration=r.generation;out.bootSlot=r.boot_slot;
                out.bootDevice=r.boot_device;out.bootDigest=std::move(digest);
            }
        }
        if(actor==PEN_GPU_SUPERVISOR)out.requestedAuto=r.requested==PEN_GPU_MODE_AUTO;
        if(!first)out.json+=",";
        first=false;
        out.json+="{\"source\":"+bracket(actors[actor])+",\"generation\":"+std::to_string(r.generation)+
            ",\"requested\":"+bracket(modes[r.requested])+",\"profile\":"+bracket(profiles[r.result])+
            ",\"route\":"+bracket(routes[r.route])+",\"connector\":"+bracket(connectors[r.connector])+",\"events\":[";
        for(unsigned i=0;i<r.count;++i){
            const auto e=r.events[i];
            if(i)out.json+=",";
            out.json+="{\"stage\":"+bracket(stages[e.stage])+",\"result\":"+bracket(statuses[e.status])+
                ",\"since_actor_start_ms\":"+std::to_string(e.ms)+",\"code_type\":"+
                (e.code_type?bracket(e.code_type==PEN_GPU_ERRNO?"errno":e.code_type==PEN_GPU_EGL?"egl":"exit"):S("null"))+
                ",\"code\":"+(e.code_type?std::to_string(e.code):S("null"))+"}";
            if(actor==PEN_GPU_SUPERVISOR){
                out.generation=r.generation;out.latestStage=stages[e.stage];
                out.retry|=e.stage==PEN_GPU_RETRY_CPU || e.stage==PEN_GPU_RETRY_FIRMWARE;
                out.terminal|=e.stage==PEN_GPU_RETRY_CPU || e.stage==PEN_GPU_RETRY_FIRMWARE || e.stage==PEN_GPU_GENERATION_END;
            }
        }
        out.json+="]}";
    }
    out.json+="]";
    out.reason=gpuOwnerReason(work,session,out.generation);
    if(ownerGeneration!=out.generation || out.reason!="stock-boot-mismatch")out.bootDigest.clear();
    out.ready=readSmall(work+"/browser-ready",32,true)==session;
    const S raw=readSmall(work+"/browser-renderer",PEN_RENDERER_WIRE_SIZE,true);
    pen_renderer_state state{};
    if(pen_renderer_decode(raw.data(),raw.size(),&state) && !memcmp(state.session,session.data(),32) &&
        (!out.generation || state.generation==out.generation)){
        out.renderer=pen_renderer_name(state.kind);
        out.presentation=state.presentation_epoch;
        out.lost=state.flags & PEN_RENDERER_CONTEXT_LOST;
        out.presentedUs=state.observed_us;
        out.browserPid=state.browser_pid;
    }
    out.terminal|=out.ready && !out.renderer.empty() && out.renderer!="busy";
    // For a rejected/probe-failed GPU, the driver outcome is already actionable;
    // Weston and actual CPU/GPU presentation can arrive in the supplement.
    if(!out.reason.empty())out.terminal=true;
    return out;
}

unsigned activeBootSlot(const S& commandLine){
    std::istringstream words(commandLine);S word;
    const S key="androidboot.slot_suffix=";
    unsigned result=0;
    while(words>>word)if(word.compare(0,key.size(),key)==0){
        if(result)return 0;
        if(word==key+"_a")result=1;
        else if(word==key+"_b")result=2;
        else return 0;
    }
    return result;
}
bool bootReadbackEligible(const GpuEvidence& gpu){
    return gpu.requestedAuto && gpu.ready && gpu.renderer=="cpu-unavailable" &&
        gpu.generation && gpu.bootSlot && gpu.bootDevice && !gpu.bootDigest.empty();
}
bool bootReadbackHeadroom(){
    std::istringstream lines(readSmall("/proc/meminfo",8192));S line;
    while(std::getline(lines,line)){
        unsigned long kib=0;
        if(sscanf(line.c_str(),"MemAvailable: %lu kB",&kib)==1)return kib>=192*1024;
    }
    return false;
}
template<class Current>
S bootAbiMarkers(Current current){
    // At most 4 MiB / 250ms, only after CPU presentation. Keep the current
    // working line in memory and never serialize a symbol address.
    int fd=open("/proc/kallsyms",O_RDONLY|O_CLOEXEC|O_NONBLOCK);
    uint32_t exports=0,versions=0;
    bool finished=false;
    if(fd>=0){
        char buf[16384];S line;
        bool oversized=false;
        const auto end=nowNS()+250000000ULL;
        for(int count=0;count<256 && nowNS()<end;++count){
            if(count%16==0 && !current())break;
            auto n=read(fd,buf,sizeof(buf));
            if(n<0 && errno==EINTR)continue;
            if(n<=0){finished=!n;break;}
            for(ssize_t i=0;i<n;++i){
                if(buf[i]=='\n'){
                    if(!oversized)pen_boot::observeSymbol(line,exports,versions);
                    line.clear();oversized=false;
                }else if(line.size()<256)line+=buf[i];
                else oversized=true;
            }
        }
        close(fd);
    }
    S names="[";
    for(size_t i=0;i<std::size(pen_boot::kRequiredSymbols);++i){
        auto bit=1u<<i;
        if(!((exports|versions)&bit))continue;
        if(names.size()>1)names+=",";
        names+="{\"name\":"+bracket(pen_boot::kRequiredSymbols[i])+
            ",\"export_marker\":"+((exports&bit)?"true":"false")+
            ",\"version_marker\":"+((versions&bit)?"true":"false")+"}";
    }
    return S("{\"complete_scan\":")+(finished?"true":"false")+
        ",\"observed\":"+names+"],\"abi_verified\":false}";
}
struct AutoPolicy {
    const S path;
    int fd=inotify_init1(IN_NONBLOCK|IN_CLOEXEC);
    std::atomic<bool> ended{false};
    explicit AutoPolicy(const S& work):path(work+"/auto-network.v1"){
        if(fd<0 || inotify_add_watch(fd,path.c_str(),
            IN_DONT_FOLLOW|IN_MODIFY|IN_ATTRIB|IN_MOVE_SELF|IN_DELETE_SELF)<0)ended=true;
    }
    ~AutoPolicy(){if(fd>=0)close(fd);}
    bool allowed(){
        // Never drain events: even a brief revocation ends this worker for good.
        pollfd change{fd,POLLIN,0};
        if(ended || readSmall(path,5,true)!="allow" || poll(&change,1,0)!=0)ended=true;
        return !ended;
    }
};

S bootReadback(const GpuEvidence& gpu,const S& work,const S& session,
               const S& consent,const S& epoch,uint64_t deadline,AutoPolicy& policy){
    auto current=[&] {
        return policy.allowed() && nowNS()<deadline && readSmall(consent,37,true)==epoch && persistent(work) &&
            readSmall(work+"/browser-session",32,true)==session &&
            readSmall(work+"/browser-ready",32,true)==session &&
            readSmall(work+"/browser-stop.request",32,true)!=session;
    };
    if(!bootReadbackEligible(gpu) || !current())return {};
    const char* suffix=gpu.bootSlot==1?"a":"b";
    S state="unknown-format";
    pen_boot::FitKernel kernel;
    if(!bootReadbackHeadroom())state="low-memory";
    else if(activeBootSlot(readSmall("/proc/cmdline",65536))!=gpu.bootSlot)state="slot-changed";
    else {
        // Only reopen the actual selected A/B block device whose hash was
        // measured by the owner. Never scan partitions or read payload bytes.
        const auto path=S("/dev/block/by-name/boot_")+suffix;
        int fd=open(path.c_str(),O_RDONLY|O_CLOEXEC|O_NONBLOCK);
        struct stat st{};
        uint64_t size=0;
        if(fd<0)state="open-failed";
        else if(fstat(fd,&st) || !S_ISBLK(st.st_mode) || uint64_t(st.st_rdev)!=gpu.bootDevice)
            state="device-changed";
        else if(ioctl(fd,BLKGETSIZE64,&size) || size<40 || size>pen_boot::kMaxBoot)state="size-unavailable";
        else {
            char header[40];
            if(pread(fd,header,sizeof(header),0)!=ssize_t(sizeof(header)))state="read-failed";
            else if(pen_boot::be32(header)==0xd00dfeed){
                const size_t n=pen_boot::be32(header+4);
                if(n>=sizeof(header) && n<=pen_boot::kMaxFitDirectory && n<=size){
                    S directory(n,'\0');
                    if(pread(fd,directory.data(),n,0)!=ssize_t(n))state="read-failed";
                    else {
                        kernel=pen_boot::fitKernel(directory,size);
                        state=kernel.size?"fit-metadata":"unsupported-fit";
                    }
                }else state="unsupported-fit";
            }
        }
        if(fd>=0)close(fd);
    }
    if(!current())return {};
    const auto abi=state=="low-memory" || state=="slot-changed" ? S("null") : bootAbiMarkers(current);
    if(!current())return {};
    S platform=readSmall("/sys/firmware/devicetree/base/gpu@ff320000/status",16);
    S dt=platform==S("okay\0",5) || platform==S("ok\0",3)?"okay":
         platform==S("disabled\0",9)?"disabled":"unknown";
    return "\"boot\":{\"slot\":"+bracket(suffix)+",\"sha256\":"+bracket(gpu.bootDigest)+
        ",\"gpu_dt_status\":"+bracket(dt)+",\"readback\":"+bracket(state)+
        ",\"fit_default_kernel_declared_sha256\":"+
        (kernel.size?bracket(kernel.declared_sha256):S("null"))+
        ",\"fit_default_kernel_size\":"+(kernel.size?std::to_string(kernel.size):S("null"))+
        ",\"fit_default_kernel_compressed\":"+(kernel.size?(kernel.compressed?"true":"false"):"null")+
        ",\"abi_markers\":"+abi+
        ",\"fragment\":\"no-reviewed-code-range\"}";
}
S endpoints(){
    S audio="[",cameras="[";
    std::istringstream pcm(readSmall("/proc/asound/pcm",8192));S line;
    while(std::getline(pcm,line) && audio.size()<2048){
        unsigned card,dev;
        if(sscanf(line.c_str(),"%u-%u:",&card,&dev)!=2 || card>31 || dev>127)continue;
        if(audio.size()>1)audio+=",";
        audio+="["+std::to_string(card)+","+std::to_string(dev)+","+
            (line.find("playback ")!=S::npos?"1":"0")+","+(line.find("capture ")!=S::npos?"1":"0")+"]";
    }
    // Enumerate only selfpath capture nodes identified by sysfs. No format
    // changes, buffer allocation, capture, input grabs or module loading.
    DIR* list=opendir("/sys/class/video4linux");
    if(list){
        while(auto* e=readdir(list)){
            S n=e->d_name;
            if(n.size()<6||n.size()>8||n.compare(0,5,"video")||n.find_first_not_of("0123456789",5)!=S::npos||
                cameras.size()>2048||readSmall("/sys/class/video4linux/"+n+"/name",128)!="rkisp_selfpath\n")continue;
            int fd=open(("/dev/"+n).c_str(),O_RDONLY|O_CLOEXEC|O_NONBLOCK|O_NOFOLLOW);
            v4l2_capability cap{};if(fd<0)continue;
            if(!ioctl(fd,VIDIOC_QUERYCAP,&cap)){
                if(cameras.size()>1)cameras+=",";
                cameras+="{\"node\":"+bracket(n)+",\"device_caps\":"+std::to_string(cap.device_caps)+",\"nv12\":";
                bool nv12=false;
                for(unsigned i=0;i<32;++i){
                    v4l2_fmtdesc f{};f.type=(cap.device_caps&V4L2_CAP_VIDEO_CAPTURE_MPLANE)?
                        V4L2_BUF_TYPE_VIDEO_CAPTURE_MPLANE:V4L2_BUF_TYPE_VIDEO_CAPTURE;f.index=i;
                    if(ioctl(fd,VIDIOC_ENUM_FMT,&f))break;
                    nv12|=f.pixelformat==V4L2_PIX_FMT_NV12;
                }
                cameras+=nv12?"true}":"false}";
            }
            close(fd);
        }
        closedir(list);
    }
    return "\"audio_pcm\":"+audio+"],\"capture_nodes\":"+cameras+"]";
}
S snapshot(DB& db,const S& assets,const S& work) {
    auto cfg=readSmall("/etc/miniapp/resources/cfg.json",256*1024);
    S screen=db.field("select json_group_object(key,value) from json_each(?1,'$.screen') "
        "where type='integer' and abs(value)<=8192 and key in "
        "('width','height','direction','tp_direction','video_direction','tp_xoffset','tp_yoffset','xoffset','yoffset','fps_max')",{cfg});
    S device=db.field("select json_extract(?1,'$.device.tp')",{cfg});
    S ver=db.field("select json_extract(?1,'$.version')",{readSmall(assets+"/browser-app.json",4096)});
    if(ver.empty()||ver.size()>24||ver.find_first_not_of("0123456789.")!=S::npos)ver="unknown";
    S name="unknown",axes="null",node="null";
    int touchError=0;
    const S prefix="/dev/input/event";
    char resolved[PATH_MAX];
    S path=device.compare(0,11,"/dev/input/")==0 && device.find("..")==S::npos &&
        realpath(device.c_str(),resolved)?resolved:"";
    if(path.compare(0,prefix.size(),prefix)==0 && path.size()>prefix.size() &&
       path.size()<=prefix.size()+3 && path.find_first_not_of("0123456789",prefix.size())==S::npos){
        node=bracket(path.substr(11));
        int fd=open(path.c_str(),O_RDONLY|O_CLOEXEC|O_NONBLOCK|O_NOFOLLOW);
        struct input_absinfo x{},y{},slots{};char buf[128]={};
        if(fd>=0){
            if(ioctl(fd,EVIOCGNAME(sizeof(buf)-1),buf)>=0)name=hardwareLabel(buf);
            if(!ioctl(fd,EVIOCGABS(ABS_MT_POSITION_X),&x) && !ioctl(fd,EVIOCGABS(ABS_MT_POSITION_Y),&y) &&
                !ioctl(fd,EVIOCGABS(ABS_MT_SLOT),&slots))
                axes="["+std::to_string(x.minimum)+","+std::to_string(x.maximum)+","+std::to_string(y.minimum)+","+
                    std::to_string(y.maximum)+","+std::to_string(int64_t(slots.maximum)-slots.minimum+1)+"]";
            else touchError=errno;
            close(fd);
        }else touchError=errno;
    }
    S model=hardwareLabel(readSmall("/sys/firmware/devicetree/base/model",256));
    struct utsname u{};S kernel=uname(&u)?"":u.release;
    auto suffix=kernel.find_first_not_of("0123456789.");if(suffix!=S::npos)kernel.resize(suffix);
    if(kernel.empty()||kernel.size()>20)kernel="unknown";
    S libc=gnu_get_libc_version();
    if(libc.empty()||libc.size()>20||libc.find_first_not_of("0123456789.")!=S::npos)libc="unknown";
    return "\"app_version\":"+bracket(ver)+",\"configured_screen\":"+(screen.empty()?"null":screen)+
        ",\"configured_node\":"+node+",\"observed_board\":"+bracket(model)+",\"observed_controller\":"+bracket(name)+
        ",\"observed_xy_slots\":"+axes+",\"mali_node\":"+std::to_string(exists("/dev/mali0"))+
        ",\"heap_node\":"+std::to_string(exists("/dev/dma_heap/system"))+",\"mpp_node\":"+
        std::to_string(exists("/dev/mpp_service"))+",\"kernel\":"+bracket(kernel)+
        ",\"libc\":"+bracket(libc)+",\"page_size\":"+std::to_string(sysconf(_SC_PAGESIZE))+
        ",\"memory_kib\":"+memory()+",\"storage_available_mib\":"+storageMiB(work)+
        ",\"touch_open_errno\":"+std::to_string(touchError)+
        ",\"pcba\":null,\"renderer\":\"pending\","+endpoints();
}
bool gzip(const S& input,S& output){
    z_stream z{};
    if(deflateInit2(&z,6,Z_DEFLATED,MAX_WBITS+16,8,Z_DEFAULT_STRATEGY)!=Z_OK)return false;
    output.resize(compressBound(input.size())+32);
    z.next_in=(Bytef*)input.data();z.avail_in=input.size();
    z.next_out=(Bytef*)output.data();z.avail_out=output.size();
    bool ok=deflate(&z,Z_FINISH)==Z_STREAM_END;
    output.resize(z.total_out);deflateEnd(&z);return ok;
}
struct Http {
    // Use firmware TLS in this isolated process only. No libcurl dependency
    // is introduced into the long-lived framework or the browser.
    void* lib=dlopen("libcurl.so.4",RTLD_NOW|RTLD_LOCAL);
#define RESOLVE(n) decltype(&curl_##n) n=lib?reinterpret_cast<decltype(n)>(dlsym(lib,"curl_" #n)):nullptr
    RESOLVE(easy_init);RESOLVE(easy_setopt);RESOLVE(easy_perform);RESOLVE(easy_cleanup);
    RESOLVE(easy_getinfo);RESOLVE(slist_append);RESOLVE(slist_free_all);
    RESOLVE(getdate);
#undef RESOLVE
    ~Http(){if(lib)dlclose(lib);}
    static size_t receive(char* p,size_t n,size_t m,void* data){
        S& out=*static_cast<S*>(data);
        if(n*m>4096-out.size())return 0;
        out.append(p,n*m);return n*m;
    }
    struct RetryHeader {S value;};
    static size_t header(char* p,size_t n,size_t m,void* data){
        size_t len=n*m;
        if(len>12 && len<=100 && !strncasecmp(p,"Retry-After:",12)){
            S value(p+12,len-12);
            auto first=value.find_first_not_of(" \t"),last=value.find_last_not_of(" \t\r\n");
            if(first!=S::npos && last!=S::npos && last>=first)
                static_cast<RetryHeader*>(data)->value=value.substr(first,last-first+1);
        }
        return len;
    }
    struct Cancel {
        int fd; S path,epoch; std::atomic<bool>* ended; AutoPolicy* policy=nullptr;
        const pen::run_log::Journal* manualJournal=nullptr;
        S clearEpoch{};
    };
    static int progress(void* ptr,curl_off_t,curl_off_t,curl_off_t,curl_off_t){
        auto& c=*static_cast<Cancel*>(ptr);
        pollfd p{c.fd,0,0};
        return c.ended->load() || (c.policy && !c.policy->allowed()) ||
            (c.manualJournal && c.manualJournal->ClearEpoch()!=c.clearEpoch) ||
            poll(&p,1,0)<0 || p.revents || readSmall(c.path,37,true)!=c.epoch;
    }
    long post(const S& url,const S& ca,const S& token,const S& body,Cancel& cancel,S& reply,long& after,bool manual=false){
        if(!easy_init||!easy_setopt||!easy_perform||!easy_cleanup||!easy_getinfo||!slist_append||!slist_free_all)return 0;
        CURL* c=easy_init();if(!c)return 0;
        curl_slist* headers=nullptr;
        bool ok=true;
        RetryHeader retry;
        for(const S& h:std::vector<S>{"Authorization: Bearer "+token,"Content-Type: application/gzip","Expect:"}){
            auto* next=slist_append(headers,h.c_str());if(!next){ok=false;break;}headers=next;
        }
#define OPT(k,v) ok &= easy_setopt(c,CURLOPT_##k,v)==CURLE_OK
        OPT(URL,url.c_str());OPT(PROTOCOLS,long(CURLPROTO_HTTPS));OPT(FOLLOWLOCATION,0L);
        OPT(SSL_VERIFYPEER,1L);OPT(SSL_VERIFYHOST,2L);OPT(CAINFO,ca.c_str());OPT(NOSIGNAL,1L);
        OPT(CONNECTTIMEOUT_MS,manual?5000L:1800L);OPT(TIMEOUT_MS,manual?60000L:4500L);OPT(HTTPHEADER,headers);
        OPT(POSTFIELDS,body.data());OPT(POSTFIELDSIZE,long(body.size()));
        OPT(WRITEFUNCTION,&receive);OPT(WRITEDATA,&reply);OPT(NOPROGRESS,0L);
        OPT(HEADERFUNCTION,&header);OPT(HEADERDATA,&retry);
        OPT(XFERINFOFUNCTION,&progress);OPT(XFERINFODATA,&cancel);
#undef OPT
        long status=0;curl_off_t delay=0;
        auto transferred=ok?easy_perform(c):CURLE_FAILED_INIT;
#ifdef PEN_LAUNCH_TEST
        if(transferred!=CURLE_OK)fprintf(stderr,"fixture transfer error %d\n",int(transferred));
#endif
        if(transferred==CURLE_OK){
            easy_getinfo(c,CURLINFO_RESPONSE_CODE,&status);
            if(easy_getinfo(c,CURLINFO_RETRY_AFTER,&delay)==CURLE_OK && delay>0)
                after=long(std::min<curl_off_t>(delay,7*86400));
            if(!retry.value.empty()){
                long seconds=0;
                if(retry.value.size()<=10 && retry.value.find_first_not_of("0123456789")==S::npos)
                    seconds=std::strtol(retry.value.c_str(),nullptr,10);
                else if(getdate){time_t date=getdate(retry.value.c_str(),nullptr);if(date>0)seconds=date-time(nullptr);}
                after=std::max(after,std::min(7L*86400,seconds));
            }
        }
        easy_cleanup(c);slist_free_all(headers);return status;
    }
};

struct Lock {
    int fd;
    explicit Lock(int dir):fd(openat(dir,"lock",O_CREAT|O_RDWR|O_NOFOLLOW|O_CLOEXEC,0600)){
        if(fd>=0 && flock(fd,LOCK_EX)){close(fd);fd=-1;}
    }
    ~Lock(){if(fd>=0)close(fd);}
};
struct Packet {S group,body;int segment=0,attempts=0,priority=0;};
struct Spool {
    S path;
    int dir=-1;
    explicit Spool(const S& work):path(work+"/diagnostics"){
        if(mkdir(path.c_str(),0700) && errno!=EEXIST)return;
        dir=open(path.c_str(),O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
        struct stat st{};
        if(dir>=0 && (fstat(dir,&st)||st.st_uid!=geteuid()||(st.st_mode&0777)!=0700)){close(dir);dir=-1;}
    }
    ~Spool(){if(dir>=0)close(dir);}
    bool oldestLegacy(S& name,time_t& created){
        int fd=openat(dir,".",O_RDONLY|O_DIRECTORY|O_CLOEXEC);
        DIR* list=fd<0?nullptr:fdopendir(fd);if(!list){if(fd>=0)close(fd);return false;}
        size_t count=0;bool ok=true;name.clear();created=0;
        for(;;){
            errno=0;auto* item=readdir(list);if(!item){ok=!errno;break;}
            if(++count>256){ok=false;break;}
            const S n=item->d_name;
            if(n.size()!=44 || n.substr(36)!=".json.gz")continue;
            bool valid=true;
            for(size_t i=0;i<36;++i)valid&=(i==8 || i==13 || i==18 || i==23)?n[i]=='-':S(hex).find(n[i])!=S::npos;
            struct stat st{};
            if(!valid || fstatat(dir,n.c_str(),&st,AT_SYMLINK_NOFOLLOW) || !S_ISREG(st.st_mode) ||
                st.st_uid!=geteuid() || st.st_nlink!=1 || (st.st_mode&07777)!=0600){ok=false;break;}
            if(name.empty() || st.st_mtime<created){name=n;created=st.st_mtime;}
        }
        closedir(list);return ok;
    }
    bool inventory(std::vector<S>& names,size_t& legacy){
        if(!pen_launch::groups(dir,names,legacy))return false;
        std::vector<std::pair<time_t,S>> times;
        for(const auto& n:names){
            struct stat st{};
            if(fstatat(dir,n.c_str(),&st,AT_SYMLINK_NOFOLLOW) || !S_ISREG(st.st_mode) ||
                (st.st_mode&0777)!=0600 || st.st_uid!=geteuid() || st.st_nlink!=1)return false;
            // The creation timestamp inside the DB is not renewed by retries.
            DB d;if(!d.open(path+"/"+n,SQLITE_OPEN_READONLY))return false;
            auto t=d.field("select min(created) from segments");auto created=atoll(t.c_str());
            const auto guest=d.field("select count(*) from segments where json_valid(body) and json_extract(body,'$.guest')=1");
            if(!created || time(nullptr)-created>=7*86400 || (!guest.empty() && guest!="0")){
                if(!pen_launch::removeGroup(dir,n))return false;
            }else times.emplace_back(created,n);
        }
        std::sort(times.begin(),times.end());names.clear();
        for(const auto& t:times)names.push_back(t.second);
        return true;
    }
    bool add(const S& group,int seq,const S& epoch,const S& body,bool manual=false){
        Lock guard(dir);std::vector<S> names;size_t legacy;
        if(guard.fd<0 || !id(group) || seq<0 || seq>5 || body.size()>(manual?4*1024*1024:64*1024) ||
            (manual && seq!=0) || !inventory(names,legacy) ||
            readSmall(path+(manual?"/manual-upload":"/launch-consent"),37,true)!=epoch ||
            (!manual && !pen::device_consent::Permitted(dir,epoch)))return false;
        const S n="launch-"+group;
        if(std::find(names.begin(),names.end(),n)==names.end()){
            while(names.size()+legacy>=3){
                S old;time_t at=0;if(!oldestLegacy(old,at))return false;
                DB first;
                time_t groupTime=0;
                if(!names.empty()){
                    if(!first.open(path+"/"+names.front(),SQLITE_OPEN_READONLY))return false;
                    groupTime=atoll(first.field("select min(created) from segments").c_str());
                }
                if(!old.empty() && (names.empty() || at<=groupTime)){
                    if(unlinkat(dir,old.c_str(),0) || fsync(dir))return false;
                    --legacy;
                }else{
                    if(names.empty() || !pen_launch::removeGroup(dir,names.front()))return false;
                    names.erase(names.begin());
                }
            }
        }
        DB db;
        return db.open(path+"/"+n,SQLITE_OPEN_READWRITE|SQLITE_OPEN_CREATE) &&
            db.query(manual?"pragma max_page_count=1024":"pragma max_page_count=128") &&
            db.query("create table if not exists segments(seq integer primary key,epoch text,body text,created integer,retry integer, attempts integer)") &&
            db.query("insert into segments values(?1,?2,?3,strftime('%s','now'),0,0)",
                {std::to_string(seq),epoch,body});
    }
    bool next(const S& current,const S& epoch,Packet& p){
        Lock guard(dir);std::vector<S> names;size_t legacy;
        if(guard.fd<0 || !inventory(names,legacy))return false;
        auto active=std::find(names.begin(),names.end(),"launch-"+current);
        if(active!=names.end())std::rotate(names.begin(),active,active+1);
        bool found=false;
        for(auto& n:names){
            DB db;std::vector<S> row;
            if(!db.open(path+"/"+n,SQLITE_OPEN_READONLY))continue;
            if(db.query("select seq,body,attempts,case when json_valid(body) then "
                "case json_extract(body,'$.report') when 'gpu-startup' then 3 when 'gpu-followup' then 3 "
                "when 'audio-interfaces' then 2 when 'touch-summary' then 0 else 1 end else 1 end as priority "
                "from segments where epoch=?1 and retry<=cast(strftime('%s','now') as integer) "
                "order by priority desc,seq limit 1",{epoch},&row) && row.size()==4){
                int priority=atoi(row[3].c_str());
                if(priority==3 && n=="launch-"+current)++priority;
                if(!found || priority>p.priority){
                    p={n,row[1],atoi(row[0].c_str()),atoi(row[2].c_str()),priority};found=true;
                }
            }
        }
        return found;
    }
    void result(const Packet& p,bool ok,time_t retry){
        Lock guard(dir);DB db;
        if(guard.fd<0 || !db.open(path+"/"+p.group,SQLITE_OPEN_READWRITE))return;
        if(ok)db.query("delete from segments where seq=?1",{std::to_string(p.segment)});
        else db.query("update segments set retry=?1,attempts=attempts+1 where seq=?2",{std::to_string(retry),std::to_string(p.segment)});
        if(db.field("select count(*) from segments")=="0")pen_launch::removeGroup(dir,p.group);
    }
};

struct Meter {
    S path;
    pen_launch_input* data=nullptr;
    std::array<uint32_t,PEN_COUNTERS> last{};
    void prepare(const S& work,bool preallocated){
        path=work+"/launch-input.v1";
        if(preallocated){
            data=pen_launch_map(path.c_str());
            // The host owns this path and may have already replaced it.
            path.clear();
            return;
        }
        unlink(path.c_str());
        int fd=open(path.c_str(),O_RDWR|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0600);
        if(fd<0)return;
        if(!ftruncate(fd,sizeof(pen_launch_input)))data=pen_launch_map(path.c_str());
        close(fd);
    }
    void start(uint64_t deadline){
        if(data){data->deadline_ns=deadline;__atomic_store_n(&data->active,1,__ATOMIC_RELEASE);}
    }
    ~Meter(){
        if(data){__atomic_store_n(&data->active,0,__ATOMIC_RELEASE);munmap(data,sizeof(*data));}
        if(!path.empty())unlink(path.c_str());
    }
    S delta(std::array<uint32_t,PEN_COUNTERS>& sample,bool reduced=false){
        if(!data)return "null";
        static const char* keys[]={"seat_ready","disconnect","raw_down","raw_up","raw_gap",
            "weston_down","weston_up","weston_cancel","edge_contact","hole_start","hole_end","hole_cancel"};
        static_assert(sizeof(keys)/sizeof(*keys)==PEN_COUNTERS);
        S s="{";
        for(int i=0;i<PEN_COUNTERS;++i){
            sample[i]=__atomic_load_n(&data->counts[i],__ATOMIC_RELAXED);
            if(reduced && i!=PEN_SEAT_READY && i!=PEN_DISCONNECT && i!=PEN_RAW_DOWN &&
                i!=PEN_NOTIFY_DOWN && i!=PEN_NOTIFY_CANCEL)continue;
            s+=bracket(keys[i])+":"+std::to_string(sample[i]-last[i])+",";
        }
        if(reduced)return s+"\"first_blocked_down\":"+std::to_string(
            __atomic_load_n(&data->first_blocked_down,__ATOMIC_RELAXED))+"}";
        if(__atomic_load_n(&data->counts[PEN_SEAT_READY],__ATOMIC_ACQUIRE)){
            for(auto item:{std::make_pair("panel_width",&data->panel_width),{"panel_height",&data->panel_height},
                {"drm_width",&data->drm_width},{"drm_height",&data->drm_height},{"output_rotation",&data->output_rotation},
                {"touch_rotation",&data->touch_rotation},{"output_x",&data->output_x},{"output_y",&data->output_y}})
                s+=bracket(item.first)+":"+std::to_string(__atomic_load_n(item.second,__ATOMIC_RELAXED))+",";
        }
        return s+"\"host_reason\":"+std::to_string(__atomic_load_n(&data->host_reason,__ATOMIC_RELAXED))+
            ",\"first_blocked_down\":"+std::to_string(__atomic_load_n(&data->first_blocked_down,__ATOMIC_RELAXED))+
            ",\"first_denial\":"+std::to_string(__atomic_load_n(&data->first_denial,__ATOMIC_RELAXED))+
            ",\"last_denial\":"+std::to_string(__atomic_load_n(&data->last_denial,__ATOMIC_RELAXED))+"}";
    }
};
bool atomicText(int dir,const char* key,const S& value){
    S stage=".launch-"+std::to_string(getpid())+".new";
    int fd=openat(dir,stage.c_str(),O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0600);
    if(fd<0)return false;
    bool ok=write(fd,value.data(),value.size())==(ssize_t)value.size() && !fsync(fd);
    close(fd);
    ok=ok && !renameat(dir,stage.c_str(),dir,key) && !fsync(dir);
    unlinkat(dir,stage.c_str(),0);return ok;
}
struct Rate {
    DB db;
    bool open(const S& path){
        return db.open(path,SQLITE_OPEN_READWRITE|SQLITE_OPEN_CREATE) &&
            db.query("create table if not exists request(t integer)") &&
            db.query("create table if not exists pause(t integer)");
    }
    bool take(time_t t){
        auto s=std::to_string(t);
        return db.query("delete from request where t<=cast(?1 as integer)-60",{s}) &&
            db.field("select count(*)<6 from request")=="1" &&
            db.field("select coalesce(max(t),0)<=cast(?1 as integer) from pause",{s})=="1" &&
            db.query("insert into request values(?1)",{s});
    }
    void pause(time_t t){db.query("delete from pause");db.query("insert into pause values(?1)",{std::to_string(t)});}
};
int run(const S& work,const S& assets,const S& code,const S& epoch
#ifdef PEN_LAUNCH_TEST
        ,const S& testEndpoint
#endif
){
    umask(0077);
    if(!id(code)||!id(epoch)||work.empty()||assets.empty()||work[0]!='/'||assets[0]!='/')return 2;
    AutoPolicy policy(work);
    if(!policy.allowed())return 2;
    Spool spool(work);DB json;Rate rate;
    if(spool.dir<0 || !json.open(":memory:",SQLITE_OPEN_READWRITE|SQLITE_OPEN_CREATE))return 2;
    // Only one host worker may own a meter or allocate a network slot.
    int owner=openat(spool.dir,"launch-worker.lock",O_RDWR|O_CREAT|O_NOFOLLOW|O_CLOEXEC,0600);
    if(owner<0 || flock(owner,LOCK_EX))return 2;
    S consent=spool.path+"/launch-consent";
    auto permitted=[&]{return policy.allowed() && pen::device_consent::Permitted(spool.dir,epoch) &&
        readSmall(consent,37,true)==epoch && persistent(work);};
    pollfd lifetime{STDIN_FILENO,0,0};
    if(poll(&lifetime,1,0)<0 || lifetime.revents || !permitted()||!rate.open(spool.path+"/launch-rate.sqlite"))return 2;
    S config=readSmall(assets+"/browser-log-upload.json",8192,true);
    S token=json.field("select json_extract(?1,'$.token') where json_extract(?1,'$.endpoint')=?2",{config,endpoint});
    if(token.size()<32 || token.size()>4096 ||
        token.find_first_not_of("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._~+/-=")!=S::npos)token.clear();
    auto initial=readSmall(work+"/browser-session",32,true);
    const auto binding=readSmall(work+"/launch-bind.v1",64,true);
    if(!binding.empty() && (!id(initial) || binding!=code+initial))return 2;
    Meter meter;meter.prepare(work,!binding.empty());uint64_t start=0;
    uint64_t nextSample=0,nextAudio=0;
    unsigned produced=0, queued=0, confirmed=0;
    const auto identity=gpuIdentity(json,assets);
    S capabilities, observedSession;
    char browserExecutable[PATH_MAX];
    const bool haveAudioExecutable=realpath((assets+"/browser-runtime/pen_browser").c_str(),browserExecutable);
    GpuEvidence latest, reported;
    unsigned audio=0, maxPresentation=0, gpuLosses=0, observedGeneration=0;
    AudioReadback playback;
    bool captureDone=false, bootScheduled=false;
    std::future<S> bootJob;
    S bootSession;
    unsigned bootGeneration=0;
    uint64_t cpuReadySince=0;
    auto publish=[&]{
        if(!permitted())return;
        atomicText(spool.dir,"launch-status",code.substr(0,8)+":"+std::to_string(__builtin_popcount(produced))+":"+
            std::to_string(__builtin_popcount(queued))+":"+std::to_string(confirmed)+
            (token.empty()?":unconfigured":(produced&~queued)?":storage":":active"));
    };
    auto emitPacket=[&](unsigned seq,const char* name,const S& fields){
        const S eid=uuid();
        if(eid.empty() || !permitted())return false;
        produced|=1u<<seq;
        const S body="{\"kind\":\"launch_diagnostics_v1\",\"event_id\":"+bracket(eid)+
            ",\"time\":"+std::to_string(time(nullptr))+",\"feedback_code\":"+bracket(code)+
            ",\"segment\":"+std::to_string(seq)+",\"report\":"+bracket(name)+","+identity+","+fields+"}";
        const bool saved=spool.add(code,seq,epoch,body);
        if(saved)queued|=1u<<seq;
        publish();
        return saved;
    };
    auto pollStartup=[&](uint64_t now){
        const S session=readSmall(work+"/browser-session",32,true);
        if(!id(session) || (binding.empty()? session==initial : session!=initial))return;
        auto gpu=gpuEvidence(work,session);
        const auto receipt=readSmall(work+"/browser-exit.json",4096,true);
        if(json.field("select json_extract(?1,'$.session')",{receipt})==session){
            const S code=json.field("select json_extract(?1,'$.code') where json_type(?1,'$.code')='integer' "
                "and abs(json_extract(?1,'$.code'))<=255",{receipt});
            if(!code.empty())gpu.exitCode=code;
            gpu.exitPhase=choice(json.field("select json_extract(?1,'$.phase')",{receipt}),
                {"preflight","runtime_capabilities","display_or_timeout_configuration","parent_death_guard",
                 "capture_configuration","audio_or_gpu_configuration","launch_url_scheme",
                 "runtime_directories_or_shared_memory","restore_configuration"});
            gpu.terminal=true;
        }
        if(readSmall(work+"/browser-session",32,true)!=session)return;
        latest=gpu;
        if(observedSession!=session || observedGeneration!=latest.generation ||
            !bootReadbackEligible(latest))cpuReadySince=0;
        if(!bootScheduled && bootReadbackEligible(latest)){
            if(!cpuReadySince)cpuReadySince=now;
            else if(now>=cpuReadySince+1500000000ULL && now<start+60000000000ULL){
                bootScheduled=true;bootSession=session;bootGeneration=latest.generation;
                try{
                    bootJob=std::async(std::launch::async,bootReadback,latest,work,session,consent,epoch,
                        start+60000000000ULL,std::ref(policy));
                }catch(const std::system_error&){ /* Diagnostics must not affect browser usability. */ }
            }
        }
        if(observedSession!=session || observedGeneration!=latest.generation)playback={};
        if(now>=nextAudio){
            audio|=audioFindings(work);nextAudio=now+2000000000ULL;
            if(haveAudioExecutable && latest.ready && (audio & (1u<<FirmwareAlsa))){
                const auto current=audioPlayback(latest.browserPid,browserExecutable);
                if(current.path.card>=0 || current.ambiguous)playback=current;
                else playback.service|=current.service;
            }
        }
        if(observedSession!=session || observedGeneration!=latest.generation){
            maxPresentation=0;observedGeneration=latest.generation;observedSession=session;
        }
        // A quickly recovered renderer may only leave an advanced presentation
        // epoch. Do not claim the GPU process PID or a cause for missed events.
        const unsigned epochLosses=latest.presentation>1?latest.presentation-1:0;
        if(epochLosses>maxPresentation)gpuLosses+=epochLosses-maxPresentation;
        maxPresentation=std::max(maxPresentation,epochLosses);
    };
    auto gpuFields=[&](const GpuEvidence& evidence,uint64_t now){
        const bool measured=evidence.presentedUs>=start/1000 && evidence.presentedUs<=now/1000;
        return "\"elapsed_ms\":"+std::to_string((now-start)/1000000)+
            ",\"first_frame\":"+(evidence.ready?"true":"false")+
            ",\"renderer\":"+bracket(evidence.renderer.empty()?"pending":evidence.renderer)+
            ",\"renderer_observed_ms\":"+(measured?std::to_string((evidence.presentedUs-start/1000)/1000):S("null"))+
            ",\"gpu_failure\":"+(evidence.reason.empty()?S("null"):bracket(evidence.reason))+
            ",\"exit_code\":"+evidence.exitCode+",\"exit_phase\":"+evidence.exitPhase+
            ",\"startup_state\":"+bracket(evidence.terminal?"outcome-recorded":"startup-incomplete")+
            ",\"last_supervisor_stage\":"+bracket(evidence.latestStage)+",\"gpu_trace\":"+
            (evidence.json.empty()?"[]":evidence.json);
    };
    auto emitStartup=[&](uint64_t now){
        reported=latest;
        emitPacket(1,"gpu-startup",gpuFields(latest,now)+","+capabilities);
    };
    auto finishCapture=[&](uint64_t now,bool early){
        if(captureDone)return;
        if(!(produced&(1u<<1)))emitStartup(now);
        const bool changed=latest.json!=reported.json || latest.renderer!=reported.renderer ||
            latest.reason!=reported.reason || latest.ready!=reported.ready ||
            latest.exitCode!=reported.exitCode || latest.exitPhase!=reported.exitPhase || gpuLosses;
        const S audioReport="\"audio\":"+audioInterfaces(audio)+",\"playback_readback\":"+audioRoute(playback)+
            ",\"early_exit\":"+(early?"true":"false");
        if(changed)emitPacket(2,"gpu-followup",gpuFields(latest,now)+","+
            "\"gpu_loss_observations\":"+std::to_string(gpuLosses)+","+audioReport);
        else emitPacket(2,"audio-interfaces",audioReport);
        auto sample=meter.last;
        if(emitPacket(3,"touch-summary","\"input\":"+meter.delta(sample,true)+",\"early_exit\":"+
            (early?"true":"false")))meter.last=sample;
        if(meter.data)__atomic_store_n(&meter.data->active,0,__ATOMIC_RELEASE);
        captureDone=true;
    };
    {
        const S previous=readSmall(work+"/browser-exit.json",4096,true);
        const S previousSession=json.field("select json_extract(?1,'$.session')",{previous});
        const S reason=choice(json.field("select json_extract(?1,'$.reason')",{previous}),
            {"start_failed","crash"});
        const S previousCode=json.field("select json_extract(?1,'$.code') where json_type(?1,'$.code')='integer' "
            "and json_extract(?1,'$.code') between 0 and 255 and json_extract(?1,'$.code') not between 71 and 75 "
            "and json_extract(?1,'$.code') not in (124,143)",{previous});
        const S key=previousSession+":"+reason;
        struct stat previousInfo{};const auto now=time(nullptr);
        const bool recent=!lstat((work+"/browser-exit.json").c_str(),&previousInfo) &&
            S_ISREG(previousInfo.st_mode) && previousInfo.st_mtime<=now && now-previousInfo.st_mtime<7*86400;
        if(recent && id(previousSession) && reason!="null" && !previousCode.empty() &&
            (previousCode!="0" || (reason=="\"start_failed\"" && json.field("select json_extract(?1,'$.everReady')",{previous})=="0")) &&
            readSmall(spool.path+"/last-auto-failure",128,true)!=key &&
            emitPacket(5,"previous-failure","\"previous_reason\":"+reason+",\"previous_code\":"+previousCode+","+snapshot(json,assets,work)))
            atomicText(spool.dir,"last-auto-failure",key);
    }
    struct Reply {long status=0, delay=0; S text;};
    Http::Cancel stop{STDIN_FILENO,consent,epoch,&policy.ended,&policy};
    std::future<Reply> pending;
    Packet packet;uint64_t nextUpload=0,nextAuth=0;
    for(;;){
        pollfd events[]={{STDIN_FILENO,POLLIN,0},{policy.fd,POLLIN,0}};
        auto& p=events[0];
        int n=poll(events,2,200);
        if(n<0 && errno==EINTR)continue;
        uint64_t ns=nowNS();
        if(n<0 || !ns || events[1].revents || !policy.allowed())break;
        if(ns>=nextAuth || p.revents){
            if(!permitted())break;
            nextAuth=ns+1000000000;
        }
        uint64_t click=0;
        if(p.revents){
            auto got=recv(0,&click,sizeof(click),MSG_DONTWAIT);
            if(got!=sizeof(click)){
                if(start){if(!captureDone)pollStartup(ns);finishCapture(ns,true);}
                break;
            }
            if(!start && click && click<=ns && ns-click<60000000000ULL){
                start=click;meter.start(click+60000000000ULL);
                capabilities=gpuCapabilities(assets);
                emitPacket(0,"launch-context",capabilities);
                nextUpload=0;
            }
        }
        if(!policy.allowed())break;
        if(start && !captureDone && ns>=nextSample){
            pollStartup(ns);nextSample=ns+400000000ULL;
            if(!(produced&(1u<<1)) && latest.terminal){
                emitStartup(ns);nextUpload=0;
            }
        }
        if(start && !captureDone && ns>=start+60000000000ULL){
            finishCapture(ns,false);nextUpload=0;
        }
        if(bootJob.valid() && bootJob.wait_for(std::chrono::seconds(0))==std::future_status::ready){
            const S evidence=bootJob.get();
            if(!evidence.empty() && bootSession==readSmall(work+"/browser-session",32,true) &&
                readSmall(work+"/browser-stop.request",32,true)!=bootSession){
                const auto current=gpuEvidence(work,bootSession);
                if(current.generation==bootGeneration && bootReadbackEligible(current)){
                    emitPacket(4,"boot-evidence","\"generation\":"+std::to_string(bootGeneration)+","+evidence);
                    nextUpload=0;
                }
            }
        }
        if(pending.valid() && pending.wait_for(std::chrono::seconds(0))==std::future_status::ready){
            auto r=pending.get();
            bool ok=r.status==201 && json.field("select json_type(?1,'$.ok')",{r.text})=="true";
            time_t retry=time(nullptr)+std::max<long>(r.delay,15L<<std::min(packet.attempts,8));
            if(r.status==429)rate.pause(retry);
            if(r.status==401||r.status==403||r.status==404||r.status==413)retry=time(nullptr)+7*86400;
            spool.result(packet,ok,retry);
            if(ok && packet.group=="launch-"+code && packet.segment>=0 && packet.segment<=5){
                confirmed|=1u<<packet.segment;
                publish();
            }
        }
        if(start && ns>=start+120000000000ULL)break;
        if(!token.empty() && !pending.valid() && ns>=nextUpload){
            nextUpload=ns+1000000000;
            if(spool.next(code,epoch,packet) && permitted() && rate.take(time(nullptr))){
                pending=std::async(std::launch::async,[&]{
                    Http http;S gz;Reply r;
                    if(gzip(packet.body,gz) && permitted())r.status=http.post(
#ifdef PEN_LAUNCH_TEST
                        testEndpoint,
#else
                        endpoint,
#endif
                        assets+"/browser-runtime/etc/ssl/certs/ca-certificates.crt",token,gz,stop,r.text,r.delay);
                    return r;
                });
            }
        }
        if(captureDone && !(queued&~confirmed) && !pending.valid() && !bootJob.valid())break;
    }
    policy.ended=true;
    if(meter.data)__atomic_store_n(&meter.data->active,0,__ATOMIC_RELEASE);
    // Keep ownership until the meter has been unlinked, including on Home.
    if(!meter.path.empty()){unlink(meter.path.c_str());meter.path.clear();}
    if(pending.valid())pending.wait();
    if(bootJob.valid())bootJob.wait();
    close(owner);return 0;
}
int record(const S& work) {
    umask(0077);
    pen::run_log::Journal journal(work);
    const int dir=pen::private_state::Directory(work);
    auto status=[&](bool ok){if(dir>=0)pen::private_state::Atomic(dir,"run-log-status",ok?"ok":"storage");};
    bool healthy=journal.valid(),dirty=false;status(healthy);
    S line,epoch;bool oversized=false,discard=false;size_t omitted=0;uint64_t nextSync=0;
    std::array<char,8192> buffer{};
    for(;;){
        pollfd p{STDIN_FILENO,POLLIN,0};int rc=poll(&p,1,1000);
        if(rc<0 && errno==EINTR)continue;
        if(rc<0)break;
        if(p.revents){
            const auto current=journal.RecordingEpoch();
            if(current!=epoch){
                discard=discard || !line.empty() || oversized;
                line.clear();oversized=false;omitted=0;dirty=false;epoch=current;
            }
            auto n=read(STDIN_FILENO,buffer.data(),buffer.size());
            if(n<0 && (errno==EINTR || errno==EAGAIN))continue;
            if(n<=0)break;
            for(ssize_t i=0;i<n;++i){
                const char c=buffer[static_cast<size_t>(i)];
                if(epoch.empty() || discard){discard=c!='\n';continue;}
                if(c=='\n'){
                    auto safe=oversized?S():pen::run_log::Sanitize(line);
                    if(safe.empty())++omitted;
                    else {healthy=journal.Append(safe,safe.find("failed")!=S::npos,&epoch) && healthy;dirty=true;}
                    line.clear();oversized=false;
                }else if(line.size()<pen::run_log::kLine)line+=c;
                else oversized=true;
            }
        }
        auto now=nowNS();
        if(dirty && now>=nextSync){healthy=journal.Sync() && healthy;status(healthy);nextSync=now+1000000000ULL;dirty=false;}
    }
    if(!line.empty() || oversized)++omitted;
    if(omitted)healthy=journal.Append("Pen local: omitted_records="+std::to_string(omitted),true,&epoch) && healthy;
    healthy=journal.Sync() && healthy;status(healthy);if(dir>=0)close(dir);
    return healthy?0:2;
}

int manual(const S& work,const S& assets,const S& code,const S& epoch,const S& target=endpoint) {
    umask(0077);
    if(!id(code) || !id(epoch))return 2;
    Spool spool(work);DB json;Rate rate;
    if(spool.dir<0 || !json.open(":memory:",SQLITE_OPEN_READWRITE|SQLITE_OPEN_CREATE) ||
        !rate.open(spool.path+"/launch-rate.sqlite"))return 2;
    pen::private_state::Lock live(spool.dir,"manual-live.lock",true);
    if(!live)return 2;
    int owner=openat(spool.dir,"launch-worker.lock",O_RDWR|O_CREAT|O_NOFOLLOW|O_CLOEXEC,0600);
    if(!pen::private_state::Regular(owner)){if(owner>=0)close(owner);return 2;}
    bool acquired=false;
    for(unsigned attempt=0;attempt<60;++attempt){
        if(!flock(owner,LOCK_EX|LOCK_NB)){acquired=true;break;}
        pollfd life{STDIN_FILENO,0,0};
        if(errno!=EWOULDBLOCK || poll(&life,1,100)<0 || life.revents ||
            readSmall(spool.path+"/manual-upload",37,true)!=epoch)break;
    }
    if(!acquired){atomicText(spool.dir,"manual-status",code.substr(0,8)+":busy:0:0");close(owner);return 2;}
    size_t bytes=0;const bool guest=!persistent(work);
    auto status=[&](const char* phase,long http=0){
        if(readSmall(spool.path+"/manual-job",37,true)!=code)return;
        atomicText(spool.dir,"manual-status",code.substr(0,8)+":"+
            phase+":"+std::to_string(bytes)+":"+std::to_string(http));
    };
    pen::run_log::Journal journal(work);
    const S clearEpoch=journal.ClearEpoch();
    auto permitted=[&]{pollfd p{STDIN_FILENO,0,0};return poll(&p,1,0)>=0 && !p.revents &&
        readSmall(spool.path+"/manual-upload",37,true)==epoch &&
        !clearEpoch.empty() && journal.ClearEpoch()==clearEpoch;};
    auto finish=[&](int rc){
        if(guest){Lock guard(spool.dir);if(guard.fd>=0)pen_launch::removeGroup(spool.dir,"launch-"+code);}
        close(owner);return rc;
    };
    if(!permitted())return finish(2);
    const S config=readSmall(assets+"/browser-log-upload.json",8192,true);
    const S token=json.field("select json_extract(?1,'$.token') where json_extract(?1,'$.endpoint')=?2",{config,endpoint});
    if(token.size()<32 || token.size()>4096 || token.find_first_not_of("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._~+/-=")!=S::npos){
        status("unconfigured");return finish(2);
    }
    S logs=journal.Snapshot();
    if(guest){
        const S session=readSmall(work+"/browser-session",32,true);
        const S marker="Pen local: browser-session="+session+"\n";
        const auto at=id(session)?logs.rfind(marker):S::npos;
        logs=at==S::npos?S():logs.substr(at);
    }
    // Re-project every stored line, including locally modified/corrupt segments.
    S safe;std::istringstream lines(logs);
    for(S line;std::getline(lines,line);){
        auto split=line.find(' ');
        if(split!=S::npos && split<=20 && line.substr(0,split).find_first_not_of("0123456789")==S::npos)line.erase(0,split+1);
        auto clean=pen::run_log::Sanitize(line);if(!clean.empty())safe+=clean+"\n";
    }
    bytes=safe.size();
    if(!bytes){status("empty");return finish(2);}
    const S eid=uuid();
    const S session=readSmall(work+"/browser-session",32,true);
    const auto gpu=id(session)?gpuEvidence(work,session):GpuEvidence{};
    S build=json.field("select json_extract(?1,'$.runtime_manifest_sha256')",{
        readSmall(assets+"/browser-launch-contract.json",256*1024)});
    build=build.size()==64 && build.find_first_not_of(hex)==S::npos?build.substr(0,16):"unknown";
    const S body="{\"kind\":\"runtime_log_v1\",\"event_id\":"+bracket(eid)+",\"time\":"+
        std::to_string(time(nullptr))+",\"feedback_code\":"+bracket(code)+",\"trigger\":\"manual\","+
        "\"diagnostic_schema\":1,\"build\":"+bracket(build)+","+
        "\"guest\":"+(guest?"true":"false")+","+
        snapshot(json,assets,work)+",\"gpu_context\":"+(gpu.json.empty()?"[]":gpu.json)+
        ",\"log_bytes\":"+std::to_string(bytes)+",\"log\":"+
        json.field("select json_quote(?1)",{safe})+"}";
    if(!permitted()){status("cancelled");return finish(2);}
    if(eid.empty() || body.size()>4*1024*1024 || !spool.add(code,0,epoch,body,true)){
        status("storage");return finish(2);
    }
    std::atomic<bool> ended{false};
    Http::Cancel stop{STDIN_FILENO,spool.path+"/manual-upload",epoch,&ended,nullptr,&journal,clearEpoch};
    const uint64_t deadline=nowNS()+120000000000ULL;
    Packet packet{"launch-"+code,body,0,0,0};
    long lastHttp=0;
    time_t notBefore=atoll(rate.db.field("select coalesce(max(t),0) from pause").c_str());
    status("waiting");
    while(permitted() && nowNS()<deadline){
        if(time(nullptr)<notBefore || !rate.take(time(nullptr))){
            pollfd p{STDIN_FILENO,0,0};poll(&p,1,250);continue;
        }
        status("uploading");Http http;S gz,reply;long after=0;
        long rc=gzip(packet.body,gz)?http.post(target,assets+"/browser-runtime/etc/ssl/certs/ca-certificates.crt",
            token,gz,stop,reply,after,true):0;
        lastHttp=rc;
        if(!permitted())break;
        const bool ok=rc==201 && json.field("select json_type(?1,'$.ok')",{reply})=="true";
        const auto retry=time(nullptr)+std::max<long>(after,15L<<std::min(packet.attempts,3));
        spool.result(packet,ok,retry);
        if(ok){status("success",rc);return finish(0);}
        if(rc==429)rate.pause(retry);
        if(rc==401 || rc==403 || rc==404 || rc==413 || packet.attempts>=2){status("failed",rc);return finish(2);}
        ++packet.attempts;notBefore=retry;
        status("waiting",rc);
    }
    if(!permitted()){
        Lock lock(spool.dir);if(lock.fd>=0)pen_launch::removeGroup(spool.dir,"launch-"+code);
        status("cancelled",lastHttp);
    }else status("failed",lastHttp);
    return finish(2);
}
} // namespace launch
#ifndef PEN_LAUNCH_TEST
int main(int argc,char** argv){
    if(argc!=5 && !(argc==6 && !strcmp(argv[5],"--manual")) &&
        !(argc==3 && !strcmp(argv[1],"--record")))return 2;
    pid_t worker=fork();
    if(worker!=0)return worker>0?0:2;
    // A new, single-threaded executable. Never retain framework DRM, socket
    // or input descriptors. EOF on stdin remains the host lifetime signal.
    if(setsid()<0)return 2;
    bool closed=false;
#ifdef SYS_close_range
    closed=syscall(SYS_close_range,3u,~0u,0u)==0;
#endif
    if(!closed){
        rlimit limit{};
        if(getrlimit(RLIMIT_NOFILE,&limit) || limit.rlim_max==RLIM_INFINITY)return 2;
        for(rlim_t fd=3;fd<limit.rlim_max;++fd)close(static_cast<int>(fd));
    }
    if(argc==3)return launch::record(argv[2]);
    if(argc==6)return launch::manual(argv[1],argv[2],argv[3],argv[4]);
    return launch::run(argv[1],argv[2],argv[3],argv[4]);
}
#endif
