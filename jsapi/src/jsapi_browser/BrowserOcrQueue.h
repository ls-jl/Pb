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
#include <dlfcn.h>
#include <cstdio>
#include <cstring>
#include <cstdint>
#include <fstream>
#include <functional>
#include <memory>
#include <malloc.h>
#include <mutex>
#include <string>
#include <utility>

namespace browser { namespace ocr {
struct QueueSample {
    int capture=-1, active=-1, recognizing=-1, produced=-1, processed=-1;
    bool drained() const {
        return capture==0 && active==0 && recognizing==0 && produced>=0 && produced==processed;
    }
};

// This is an ABI adapter, not a model/board permission. Unknown binaries must
// never be accessed using this layout. Verification is mandatory at binding.
class QueueBinding {
public:
    using OwnerInfo=std::pair<std::string,std::pair<std::string,bool>>;
    static_assert(sizeof(OwnerInfo)==72,"Unexpected firmware string/pair ABI");
    using Verify=std::function<bool(const char*,const char*)>;
    QueueBinding()=default;
    QueueBinding(const QueueBinding&)=delete;
    QueueBinding& operator=(const QueueBinding&)=delete;
    ~QueueBinding() { if(model_)dlclose(model_);if(core_)dlclose(core_); }
    bool Bind(const Verify& verify) {
        error_="firmware-identity";
        if(!verify || !verify(corePath(),"b5c68900409a881af7a6ccdaa2297e52469ed9000d53f4129df8eecf16180e3e") ||
           !verify(stitchPath(),"04e8917ba6b28445c8493df83e3d10a3d968b4a19c8b0a7e642b837085f4ea6f") ||
           !verify(yocrPath(),"8aa3cac221f04d7ad6315e419ac4241a9dc8b95f0acb3f40761739b862d43786") ||
           !verify("/oem/YoudaoDictPen/output/libs/librknnrt.so",
                   "59f7b1a6f8acd952331954165f9a6f6e64d075914739885957c2b8e6d4849a3f"))return false;
        core_=dlopen(corePath(),RTLD_NOW|RTLD_NOLOAD);
        model_=dlopen(stitchPath(),RTLD_NOW|RTLD_NOLOAD);
        error_="module-unavailable";
        if(!core_ || !model_)return false;
        auto instance=reinterpret_cast<void*(*)()>(dlsym(core_,"_ZN7YDALAPI11YOCRManager8InstanceEv"));
        Dl_info info{};
        if(!instance || !dladdr(reinterpret_cast<void*>(instance),&info))return false;
        base_=reinterpret_cast<uintptr_t>(info.dli_fbase);
        error_="abi-symbol-mismatch";
        if(!Check(instance,0x149d80))return false;
        frames_=Function<int(*)(void*)>("_ZN7YDALAPI8YCapture15getCameraCapCntEv",0x13e218);
        done_=Function<int(*)(void*)>("_ZN7YDALAPI8YCapture13getOCRDealCntEv",0x13e284);
        disable_=Function<void(*)(void*,const std::string&,const std::string&,const bool&)>(
            "_ZN7YDALAPI11YOCRManager19setCapAndOcrDisableERKNSt7__cxx1112basic_stringIcSt11char_traitsIcESaIcEEES8_RKb",0x147d88);
        owner_=Function<OwnerInfo(*)(void*)>(
            "_ZN7YDALAPI11YOCRManager18YOCRManagerPrivate23getChangeDisableAppInfoB5cxx11Ev",0x14d840);
        release_=reinterpret_cast<int(*)()>(dlsym(model_,"ydstitch_release_ocr"));
        restore_=Function<void(*)(void*)>("_ZN7YDALAPI8YCapture16initNotLowMemoryEv",0x134354);
        engine_=reinterpret_cast<void**>(dlsym(core_,"yocr_engine"));
        lite_=reinterpret_cast<void**>(dlsym(core_,"yocr_lite_engine"));
        if(!frames_ || !done_ || !disable_ || !owner_ || !release_ ||
            !restore_ || !engine_ || !lite_ || !Readable(engine_,sizeof(void*)) ||
            !Readable(lite_,sizeof(void*)) || !*engine_ || !*lite_)return false;
        manager_=instance();
        if(!Readable(manager_,0x5d0))return false;
        capture_=Pointer(manager_,0x3e0);private_=Pointer(manager_,0x38);
        error_="owner-shape-mismatch";
        const bool valid=Readable(capture_,0xc40) && Readable(private_,0x100);
        if(valid)error_.clear();
        return valid;
    }
    const std::string& error()const{return error_;}
    std::unique_lock<std::mutex> TryQueue() {
        return std::unique_lock<std::mutex>(*Mutex(manager_,0x4e8),std::try_to_lock);
    }
    QueueSample Sample() {
        QueueSample result;
        result.capture=Flag(0x80,0x78);result.active=Flag(0xb8,0xb0);result.recognizing=Flag(0xf0,0xe8);
        result.produced=frames_(capture_);result.processed=done_(capture_);return result;
    }
    bool Disable(const std::string& app,const std::string& request) {
        if(Flag(0x48,0x40)!=1)return false;
        previousOwner_=owner_(private_);
        if(previousOwner_.second.second)return false;
        const bool blocked=true;disable_(manager_,app,request,blocked);
        ownerStamp_=owner_(private_);
        owned_=ownerStamp_==OwnerInfo{app,{request,true}};
        return owned_;
    }
    bool OwnsGate()const {return owned_ && owner_(private_)==ownerStamp_;}
    bool RestoreGate(const std::string&,const std::string&) {
        if(!owned_)return true;
        // Another firmware client may take the gate during our lease. Its
        // decision wins; restoring our models must not re-enable its capture.
        if(owner_(private_)!=ownerStamp_){owned_=false;return true;}
        disable_(manager_,previousOwner_.first,previousOwner_.second.first,previousOwner_.second.second);
        ownerStamp_=previousOwner_;
        if(owner_(private_)!=ownerStamp_){owned_=false;return true;}
        if(Flag(0x48,0x40)!=1)return false;
        owned_=false;return true;
    }
    bool Release() {
        // Keep the drained worker threads parked. The firmware's uninit only
        // wakes outer task semaphores, so it can join forever after a scan has
        // left a worker at an inner image/OCR wait. Model release does not
        // require destroying those threads while dispatch remains excluded.
        const bool ok=release_()==1 && !*engine_ && !*lite_;
        if(ok)malloc_trim(0);
        return ok;
    }
    bool Reload() {
        // Reapply the owner's own board/config/language setup, not merely the
        // isolated fixture's model name. The dispatch lease is still held.
        // The verified pair occupies about 208 MiB before temporary buffers.
        // Keep the lease rather than forcing this allocation under pressure.
        std::ifstream memory("/proc/meminfo");std::string line;long available=-1;
        while(std::getline(memory,line))
            if(std::sscanf(line.c_str(),"MemAvailable: %ld kB",&available)==1)break;
        if(available<256*1024)return false;
        restore_(capture_);
        const bool ok=*engine_ && *lite_;
        if(ok)malloc_trim(0);
        return ok;
    }
    static const char* corePath(){return "/oem/YoudaoDictPen/output/libs/libyddal_business_core.so";}
    static const char* stitchPath(){return "/oem/YoudaoDictPen/output/libs/libYoudaoStitch.so";}
    static const char* yocrPath(){return "/oem/YoudaoDictPen/output/libs/libyocr.so";}
private:
    static bool Readable(const void* p,size_t size) {
        const auto value=reinterpret_cast<uintptr_t>(p);if(!value || value+size<value)return false;
        std::ifstream file("/proc/self/maps");std::string line;
        while(std::getline(file,line)) {
            unsigned long begin=0,end=0;char permission[5]{};
            if(std::sscanf(line.c_str(),"%lx-%lx %4s",&begin,&end,permission)==3 &&
               permission[0]=='r' && begin<=value && value+size<=end)return true;
        }
        return false;
    }
    template<class T> bool Check(T value,uintptr_t offset)const {
        return reinterpret_cast<uintptr_t>(value)==base_+offset;
    }
    template<class T> T Function(const char* name,uintptr_t offset)const {
        auto value=reinterpret_cast<T>(dlsym(core_,name));return Check(value,offset)?value:nullptr;
    }
    static void* Pointer(void* object,size_t offset) {
        void* value=nullptr;std::memcpy(&value,static_cast<char*>(object)+offset,sizeof(value));return value;
    }
    static std::mutex* Mutex(void* object,size_t offset){return reinterpret_cast<std::mutex*>(static_cast<char*>(object)+offset);}
    int Flag(size_t mutex,size_t offset)const {
        std::unique_lock<std::mutex> guard(*Mutex(manager_,mutex),std::try_to_lock);
        if(!guard.owns_lock())return -1;
        unsigned char value=0;std::memcpy(&value,static_cast<char*>(manager_)+offset,1);
        return value<=1?value:-1;
    }
    void *core_=nullptr,*model_=nullptr,*manager_=nullptr,*capture_=nullptr,*private_=nullptr;
    uintptr_t base_=0;OwnerInfo ownerStamp_,previousOwner_;std::string error_;bool owned_=false;
    int(*frames_)(void*)=nullptr;int(*done_)(void*)=nullptr;
    void(*disable_)(void*,const std::string&,const std::string&,const bool&)=nullptr;
    OwnerInfo(*owner_)(void*)=nullptr;
    int(*release_)()=nullptr;
    void(*restore_)(void*)=nullptr;void **engine_=nullptr,**lite_=nullptr;
};
}}  // namespace browser::ocr
