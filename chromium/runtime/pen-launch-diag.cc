// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// Host-owned launch diagnostics. No Chromium, Weston or Falcon UI dependency.
#include "../shared/pen-launch-input.h"
#include "../shared/pen-launch-budget.h"
#include "../shared/pen-renderer-state.h"
#include <curl/curl.h>
#include <dlfcn.h>
#include <linux/input.h>
#include <linux/videodev2.h>
#include <poll.h>
#include <sqlite3.h>
#include <sys/file.h>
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
S cpuTicks(){
    auto stat=readSmall("/proc/stat",16*1024);
    std::istringstream input(stat.substr(0,stat.find('\n')));
    S label;
    std::array<uint64_t,8> values{};
    if(!(input>>label) || label!="cpu")return "null";
    S result="[";
    for(auto& value:values){
        if(!(input>>value))return "null";
        if(result.size()>1)result+=",";
        result+=std::to_string(value);
    }
    return result+"]";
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
S launchOutcome(DB& json,const S& work,const S& session){
    const auto logs=logTail(work+"/chromium.log");
    auto has=[&](const S& text){return logs.find(text)!=S::npos;};
    auto exit=readSmall(work+"/browser-exit.json",4096,true);
    auto matches=[&]{return json.field("select json_extract(?1,'$.session')",{exit})==session;};
    if(!matches()){
        // The host can consume the receipt before the next diagnostic sample.
        const S prefix="Pen exit receipt: ";
        auto pos=logs.rfind(prefix);
        if(pos!=S::npos){
            pos+=prefix.size();
            exit=logs.substr(pos,logs.find('\n',pos)-pos);
        }
    }
    S result="{\"gpu_profile\":"+choice(readSmall(work+"/gpu-profile",32,true),
        {"gpu","cpu-off","cpu-fallback","cpu-unavailable"});
    auto code=matches()?json.field("select json_extract(?1,'$.code') where json_type(?1,'$.code')='integer'",{exit}):S();
    result+=",\"exit_code\":"+(code.empty()?S("null"):code)+",\"exit_reason\":"+
        choice(matches()?json.field("select json_extract(?1,'$.reason')",{exit}):S(),
            {"start_failed","crash","host_stop","user_shutdown","rotation_change","diagnostic_timeout"});
    result+=",\"failure_phase\":"+choice(matches()?json.field("select json_extract(?1,'$.phase')",{exit}):S(),
        {"preflight","runtime_capabilities","display_or_timeout_configuration","parent_death_guard","capture_configuration",
         "audio_or_gpu_configuration","launch_url_scheme","runtime_directories_or_shared_memory","restore_configuration"});
    S gpuReason;
    for(auto reason:{"existing-node-only","matching-source-manifest","kernel-or-privilege","ambiguous-board",
            "unmeasured-board","ambiguous-boot-slot","missing-boot-slot","stock-boot-mismatch","kernel-taint-present",
            "foreign-module-present","foreign-binding","stock-platform-shape","module-payload-mismatch",
            "heap-unmeasured-board","native-heap-unavailable-or-retained"}){
        if(has(S("Pen GPU unavailable: reason=")+reason+"\n")){gpuReason=reason;break;}
    }
    if(gpuReason.empty()){
        if(has("Pen GPU admission: page compatibility failed"))gpuReason="page-incompatible";
        else if(has("Pen supervisor: GPU probe timed out"))gpuReason="probe-timeout";
        else if(has("retrying CPU once"))gpuReason="gpu-startup-failed";
    }
    result+=",\"gpu_failure\":"+(gpuReason.empty()?S("null"):bracket(gpuReason));
    result+=has("Pen MPP native decoder initialization failed")?",\"mpp_init_failed\":true":",\"mpp_init_failed\":false";
    return result+"}";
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
    struct Cancel {int fd; S path,epoch; std::atomic<bool>* ended;};
    static int progress(void* ptr,curl_off_t,curl_off_t,curl_off_t,curl_off_t){
        auto& c=*static_cast<Cancel*>(ptr);
        pollfd p{c.fd,0,0};
        return c.ended->load() || poll(&p,1,0)<0 || p.revents || readSmall(c.path,37,true)!=c.epoch;
    }
    long post(const S& url,const S& ca,const S& token,const S& body,Cancel& cancel,S& reply,long& after){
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
        OPT(CONNECTTIMEOUT_MS,1800L);OPT(TIMEOUT_MS,4500L);OPT(HTTPHEADER,headers);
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
struct Packet {S group,body;int segment=0,attempts=0;};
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
            if(!created || time(nullptr)-created>=7*86400){
                if(!pen_launch::removeGroup(dir,n))return false;
            }else times.emplace_back(created,n);
        }
        std::sort(times.begin(),times.end());names.clear();
        for(const auto& t:times)names.push_back(t.second);
        return true;
    }
    bool add(const S& group,int seq,const S& epoch,const S& body){
        Lock guard(dir);std::vector<S> names;size_t legacy;
        if(guard.fd<0 || !id(group) || seq<0 || seq>5 || body.size()>64*1024 ||
            !inventory(names,legacy) || readSmall(path+"/launch-consent",37,true)!=epoch)return false;
        const S n="launch-"+group;
        if(std::find(names.begin(),names.end(),n)==names.end()){
            while(names.size()+legacy>=3){
                if(names.empty()||!pen_launch::removeGroup(dir,names.front()))return false;
                names.erase(names.begin());
            }
        }
        DB db;
        return db.open(path+"/"+n,SQLITE_OPEN_READWRITE|SQLITE_OPEN_CREATE) &&
            db.query("pragma max_page_count=128") &&
            db.query("create table if not exists segments(seq integer primary key,epoch text,body text,created integer,retry integer, attempts integer)") &&
            db.query("insert into segments values(?1,?2,?3,strftime('%s','now'),0,0)",
                {std::to_string(seq),epoch,body});
    }
    bool next(const S& current,const S& epoch,Packet& p){
        Lock guard(dir);std::vector<S> names;size_t legacy;
        if(guard.fd<0 || !inventory(names,legacy))return false;
        auto active=std::find(names.begin(),names.end(),"launch-"+current);
        if(active!=names.end())std::rotate(names.begin(),active,active+1);
        for(auto& n:names){
            DB db;std::vector<S> row;
            if(!db.open(path+"/"+n,SQLITE_OPEN_READONLY))continue;
            if(db.query("select seq,body,attempts from segments where epoch=?1 and retry<=cast(strftime('%s','now') as integer) order by seq limit 1",{epoch},&row) && row.size()==3){
                p={n,row[1],atoi(row[0].c_str()),atoi(row[2].c_str())};return true;
            }
        }
        return false;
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
    void prepare(const S& work){
        path=work+"/launch-input.v1";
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
    S delta(std::array<uint32_t,PEN_COUNTERS>& sample){
        if(!data)return "null";
        static const char* keys[]={"seat_ready","disconnect","raw_down","raw_up","raw_gap",
            "weston_down","weston_up","weston_cancel","edge_contact","hole_start","hole_end","hole_cancel"};
        static_assert(sizeof(keys)/sizeof(*keys)==PEN_COUNTERS);
        S s="{";
        for(int i=0;i<PEN_COUNTERS;++i){
            sample[i]=__atomic_load_n(&data->counts[i],__ATOMIC_RELAXED);
            s+=bracket(keys[i])+":"+std::to_string(sample[i]-last[i])+",";
        }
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
    const bool betaEpoch=epoch.compare(0,5,"beta-")==0 && id(epoch.substr(5));
    if(!id(code)||(!id(epoch)&&!betaEpoch)||work.empty()||assets.empty()||work[0]!='/'||assets[0]!='/')return 2;
    Spool spool(work);DB json;Rate rate;
    if(spool.dir<0 || !json.open(":memory:",SQLITE_OPEN_READWRITE|SQLITE_OPEN_CREATE))return 2;
    // Only one host worker may own a meter or allocate a network slot.
    int owner=openat(spool.dir,"launch-worker.lock",O_RDWR|O_CREAT|O_NOFOLLOW|O_CLOEXEC,0600);
    if(owner<0 || flock(owner,LOCK_EX))return 2;
    S consent=spool.path+"/launch-consent";
    auto permitted=[&]{return readSmall(consent,37,true)==epoch && persistent(work);};
    pollfd lifetime{STDIN_FILENO,0,0};
    if(poll(&lifetime,1,0)<0 || lifetime.revents || !permitted()||!rate.open(spool.path+"/launch-rate.sqlite"))return 2;
    S config=readSmall(assets+"/browser-log-upload.json",8192,true);
    S token=json.field("select json_extract(?1,'$.token') where json_extract(?1,'$.endpoint')=?2",{config,endpoint});
    if(token.size()<32 || token.size()>4096 ||
        token.find_first_not_of("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._~+/-=")!=S::npos)token.clear();
    const bool beta=!token.empty() &&
        json.field("select json_extract(?1,'$.startup_policy')",{config})=="beta-auto-v1";
    if(betaEpoch && !beta)return 2;
    auto initial=readSmall(work+"/browser-session",32,true);
    Meter meter;meter.prepare(work);uint64_t start=0;
    uint64_t nextSample=0;
    std::vector<S> samples;
    int produced=0, queued=0;
    unsigned confirmed=0;
    auto publish=[&]{
        if(!permitted())return;
        atomicText(spool.dir,"launch-status",code.substr(0,8)+":"+std::to_string(produced)+":"+
            std::to_string(queued)+":"+std::to_string(confirmed)+
            (token.empty()?":unconfigured":produced>queued?":storage":":active"));
    };
    auto sampleStartup=[&](uint64_t ns){
        S session=readSmall(work+"/browser-session",32,true);
        const bool bound=id(session)&&session!=initial;
        const bool ready=bound && readSmall(work+"/browser-ready",32,true)==session;
        S item="{\"elapsed_ms\":"+std::to_string((ns-start)/1000000)+
            ",\"session_started\":"+(bound?"true":"false")+
            ",\"first_frame\":"+(ready?"true":"false")+",\"memory_kib\":"+memory()+
            ",\"cpu_ticks\":"+cpuTicks();
        if(bound)item+=",\"outcome\":"+launchOutcome(json,work,session);
        if(meter.data){
            item+=",\"seat_ready\":"+std::to_string(__atomic_load_n(&meter.data->counts[PEN_SEAT_READY],__ATOMIC_ACQUIRE))+
                ",\"raw_down\":"+std::to_string(__atomic_load_n(&meter.data->counts[PEN_RAW_DOWN],__ATOMIC_RELAXED))+
                ",\"weston_down\":"+std::to_string(__atomic_load_n(&meter.data->counts[PEN_NOTIFY_DOWN],__ATOMIC_RELAXED))+
                ",\"last_denial\":"+std::to_string(__atomic_load_n(&meter.data->last_denial,__ATOMIC_RELAXED));
        }
        if(samples.size()<64)samples.push_back(item+"}");
    };
    auto segment=[&](int seq,bool early){
        S eid=uuid();if(eid.empty()||!permitted())return;
        produced=seq+1;
        S fields;
        auto sample=meter.last;
        if(!seq)fields=snapshot(json,assets,work);
        else{
            S session=readSmall(work+"/browser-session",32,true);
            bool bound=id(session)&&session!=initial;
            bool ready=bound && readSmall(work+"/browser-ready",32,true)==session;
            S render="pending";
            auto bytes=readSmall(work+"/browser-renderer",PEN_RENDERER_WIRE_SIZE,true);
            pen_renderer_state state{};
            if(bound && pen_renderer_decode(bytes.data(),bytes.size(),&state) && !memcmp(state.session,session.data(),32))
                render=pen_renderer_name(state.kind);
            fields="\"elapsed_ms\":"+std::to_string((nowNS()-start)/1000000)+",\"early_exit\":"+(early?"true":"false")+
                ",\"first_frame\":"+(ready?"true":"false")+",\"renderer\":"+bracket(render)+",\"input\":"+meter.delta(sample);
            if(beta){
                fields+=",\"samples\":[";
                for(size_t i=0;i<samples.size();++i){if(i)fields+=",";fields+=samples[i];}
                fields+="]";
            }
        }
        S body="{\"kind\":\"launch_diagnostics_v1\",\"event_id\":"+bracket(eid)+",\"time\":"+std::to_string(time(nullptr))+
            ",\"feedback_code\":"+bracket(code)+",\"segment\":"+std::to_string(seq)+","+fields+"}";
        if(spool.add(code,seq,epoch,body)){
            meter.last=sample;
            samples.clear();
            queued=seq+1;
        }
        publish();
    };
    segment(0,false);
    struct Reply {long status=0, delay=0; S text;};
    std::atomic<bool> ended{false};
    Http::Cancel stop{STDIN_FILENO,consent,epoch,&ended};
    std::future<Reply> pending;
    Packet packet;int seq=0;uint64_t nextUpload=0,nextAuth=0;
    for(;;){
        pollfd p{STDIN_FILENO,POLLIN,0};
        int n=poll(&p,1,200);
        if(n<0 && errno==EINTR)continue;
        uint64_t ns=nowNS();
        if(n<0 || !ns)break;
        if(ns>=nextAuth || p.revents){
            if(!permitted())break;
            nextAuth=ns+1000000000;
        }
        uint64_t click=0;
        if(p.revents){
            auto got=recv(0,&click,sizeof(click),MSG_DONTWAIT);
            if(got!=sizeof(click)){
                if(start && seq<5){
                    if(beta)sampleStartup(ns);
                    segment(seq+1,true);
                }
                break;
            }
            if(!start && click && click<=ns && ns-click<60000000000ULL){
                start=click;meter.start(click+60000000000ULL);
                if(beta){sampleStartup(ns);nextSample=ns+1000000000ULL;}
                segment(++seq,false);nextUpload=0;
            }
        }
        if(start && beta && seq<5 && ns>=nextSample){
            sampleStartup(ns);nextSample=ns+1000000000ULL;
        }
        constexpr uint64_t betaSeconds[]={0,5,15,30,60};
        if(start && seq<5 && ns-start>=(beta?betaSeconds[seq]:uint64_t(seq)*15)*1000000000ULL){
            segment(++seq,false);nextUpload=0;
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
        if(!token.empty() && !pending.valid() && ns>=nextUpload){
            nextUpload=ns+1000000000;
            if(spool.next(code,epoch,packet) && permitted() && rate.take(time(nullptr))){
                pending=std::async(std::launch::async,[&]{
                    Http http;S gz;Reply r;
                    if(gzip(packet.body,gz))r.status=http.post(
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
        if(seq==5 && !pending.valid())break;
    }
    ended=true;
    if(pending.valid())pending.wait();
    if(meter.data)__atomic_store_n(&meter.data->active,0,__ATOMIC_RELEASE);
    // Keep ownership until the meter has been unlinked, including on Home.
    if(!meter.path.empty()){unlink(meter.path.c_str());meter.path.clear();}
    close(owner);return 0;
}
} // namespace launch
#ifndef PEN_LAUNCH_TEST
int main(int argc,char** argv){
    if(argc!=5)return 2;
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
    return launch::run(argv[1],argv[2],argv[3],argv[4]);
}
#endif
