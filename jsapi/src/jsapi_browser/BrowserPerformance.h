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
#include "BrowserFirmwareDigest.h"
#include "BrowserOcrQueue.h"
#include "BrowserOcrLease.h"
#include "../../../chromium/shared/pen-performance-policy.h"
#include <atomic>
#include <chrono>
#include <fcntl.h>
#include <functional>
#include <thread>

namespace browser { namespace performance {
namespace {
inline std::string ReadPolicy(const std::string& path) {
    int fd=open(path.c_str(),O_RDONLY|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK);
    if(fd<0)return {};
    struct stat st{};char bytes[256];std::string result;
    if(!fstat(fd,&st) && S_ISREG(st.st_mode) && st.st_uid==geteuid() &&
       (st.st_mode&0777)==0600 && st.st_size>0 && st.st_size<256) {
        const auto count=read(fd,bytes,sizeof(bytes));
        if(count==st.st_size)result.assign(bytes,count);
    }
    close(fd);return result;
}
inline std::mutex& LeaseOwner(){static std::mutex value;return value;}
inline std::atomic<unsigned>& RecoveryEpoch(){static std::atomic<unsigned> value{0};return value;}
inline void ModuleAnchor(){}

// This worker, not a Vue page or a renderer, owns the firmware queue lock.
// It survives page disposal long enough to restore the models after teardown.
class Session : public std::enable_shared_from_this<Session> {
public:
    using Publish=std::function<void(const std::string&)>;
    using Alive=std::function<bool()>;
    static std::shared_ptr<Session> Start(std::string work,std::string app,std::string session,
                                         Publish publish,Alive alive) {
        auto entry=std::shared_ptr<Session>(new Session(std::move(work),std::move(app),
            std::move(session),std::move(publish),std::move(alive)));
        ++RecoveryEpoch();
        Dl_info library{};
        if(!dladdr(reinterpret_cast<void*>(&ModuleAnchor),&library) ||
           !dlopen(library.dli_fname,RTLD_NOW|RTLD_NODELETE))return {};
        std::thread([entry]{try{entry->Run();}catch(...){}}).detach();return entry;
    }
    void Cancel(){cancelled_=true;}
    void Foreground(bool active) {
        std::lock_guard<std::mutex> lock(mutex_);
        active_=active;observed_=std::chrono::steady_clock::now();
    }
    std::string Background() const {
        std::lock_guard<std::mutex> lock(mutex_);return pen::BackgroundName(policy_.background);
    }
private:
    Session(std::string work,std::string app,std::string session,Publish publish,Alive alive)
        :work_(std::move(work)),app_(std::move(app)),session_(std::move(session)),
         publish_(std::move(publish)),alive_(std::move(alive)){}
    bool Active()const {
        std::lock_guard<std::mutex> lock(mutex_);
        return active_ && observed_!=std::chrono::steady_clock::time_point{} &&
            std::chrono::steady_clock::now()-observed_<std::chrono::seconds(1);
    }
    void PublishState(const char* phase,bool supported) {
        std::string text="performance-state-v1\n"+session_+"\n"+Background()+"\n"+
            (Active()?"active\n":"hidden\n")+(supported?"1\n":"0\n")+phase+"\n";
        if(text!=published_){publish_(text);published_=std::move(text);}
    }
    void Run() {
        std::unique_lock<std::mutex> owner(LeaseOwner(),std::defer_lock);
        while(!owner.try_lock()) {
            if(cancelled_ || !alive_())return;
            PublishState("waiting",false);std::this_thread::sleep_for(std::chrono::milliseconds(100));
        }
        ocr::QueueBinding binding;
        const bool supported=binding.Bind(ocr::VerifyFirmwareDigest);
        const std::string request="pb-npu-"+session_;
        ocr::Lease<ocr::QueueBinding> lease(binding,app_,request);
        bool attempted=false,recovering=false;
        auto restore=[&]() {
            PublishState("restoring",supported);
            if(!lease.Restore()){PublishState("restore-failed",supported);return false;}
            recovering=false;
            PublishState("idle",supported);return true;
        };
        unsigned restore_attempts=0;
        std::string failed_policy;
        bool failed_alive=true;
        unsigned recovery_epoch=RecoveryEpoch();
        try {for(;;) {
            pen::PerformancePolicy next;
            pen::ParsePerformancePolicy(ReadPolicy(work_+"/performance-preferences.v1"),next);
            {std::lock_guard<std::mutex> lock(mutex_);policy_=next;}
            const bool alive=alive_();
            if(recovery_epoch!=RecoveryEpoch() || failed_alive!=alive ||
               failed_policy!=ReadPolicy(work_+"/performance-preferences.v1")) {
                restore_attempts=0;recovery_epoch=RecoveryEpoch();
            }
            const bool stop=cancelled_ || !alive;
            const bool wanted=!stop && !recovering && next.release_npu && Active() && lease.owns_gate();
            if(!wanted) {
                // Do not allocate the replacement models while a closing
                // renderer still holds its peak working set.
                if(stop && alive && lease.released()){PublishState("stopping",supported);}
                else if(lease.held() && restore_attempts>=3 &&
                        ReadPolicy(work_+"/performance-preferences.v1")==failed_policy && alive==failed_alive) {
                    PublishState("restore-failed",supported);
                } else if(lease.held() && !restore()) {
                    // Retain the dispatch lease on reload failure. Never enable
                    // scanning against absent models; retry only on user change.
                    recovering=true;
                    ++restore_attempts;failed_policy=ReadPolicy(work_+"/performance-preferences.v1");failed_alive=alive;
                    std::this_thread::sleep_for(std::chrono::seconds(1));
                    continue;
                } else {
                    restore_attempts=0;attempted=false;PublishState(supported?"idle":"unsupported",supported);
                    if(stop)break;
                }
            } else if(supported && !lease.released() && !attempted) {
                attempted=true;PublishState("draining",true);
                const bool disabled=lease.Disable();
                bool drained=false;
                const auto deadline=std::chrono::steady_clock::now()+std::chrono::seconds(3);
                while(disabled && !cancelled_ && Active() && std::chrono::steady_clock::now()<deadline) {
                    if(lease.TryDrain()){drained=true;break;}
                    std::this_thread::sleep_for(std::chrono::milliseconds(10));
                }
                if(disabled && !cancelled_ && Active() && drained && lease.owns_gate()) {
                    if(!lease.Release()){recovering=true;restore();PublishState("release-failed",true);}
                } else {
                    recovering=true;
                    restore();PublishState("busy",true);
                }
            } else PublishState(lease.released()?"released":supported?"busy":"unsupported",supported);
            std::this_thread::sleep_for(std::chrono::milliseconds(100));
        }} catch(...) {
            // Preserve the original exception boundary of the shared host.
            // The dispatch lock is never released with absent models.
            unsigned epoch=RecoveryEpoch();
            while(lease.held()) {
                for(unsigned retry=0;retry<3 && lease.held();++retry) {
                    try {if(lease.Restore())break;}catch(...){}
                    std::this_thread::sleep_for(std::chrono::seconds(1));
                }
                if(!lease.held())break;
                try {PublishState("restore-failed",supported);}catch(...){}
                while(epoch==RecoveryEpoch())std::this_thread::sleep_for(std::chrono::milliseconds(500));
                epoch=RecoveryEpoch();
            }
        }
    }
    std::string work_,app_,session_,published_;Publish publish_;Alive alive_;
    std::atomic<bool> cancelled_{false};mutable std::mutex mutex_;
    bool active_=false;std::chrono::steady_clock::time_point observed_{};
    pen::PerformancePolicy policy_;
};
}  // namespace
}}  // namespace browser::performance
