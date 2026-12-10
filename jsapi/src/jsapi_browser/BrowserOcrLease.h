// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#pragma once
#include <mutex>
#include <string>

namespace browser { namespace ocr {
// Keep dispatch excluded across partial release and recovery failures. The
// session worker retries restoration; no UI object owns this lifetime.
template<class Binding> class Lease {
public:
    Lease(Binding& binding,const std::string& app,const std::string& request)
        :binding_(binding),app_(app),request_(request){}
    bool Disable() {disabled_=binding_.Disable(app_,request_);return disabled_;}
    bool TryDrain() {
        if(!disabled_)return false;
        queue_=binding_.TryQueue();
        if(queue_.owns_lock() && binding_.Sample().drained())return true;
        if(queue_.owns_lock())queue_.unlock();
        return false;
    }
    bool Release() {
        if(!disabled_ || !queue_.owns_lock() || !binding_.Sample().drained())return false;
        // Even a failed release may have destroyed part of the model state.
        released_=true;return binding_.Release();
    }
    bool Restore() {
        if(released_) {
            if(!binding_.Reload())return false;
            released_=false;
        }
        if(disabled_) {
            if(!binding_.RestoreGate(app_,request_))return false;
            disabled_=false;
        }
        if(queue_.owns_lock())queue_.unlock();
        return true;
    }
    bool released()const{return released_;}
    bool held()const{return disabled_ || released_ || queue_.owns_lock();}
    bool owns_gate()const{return !disabled_ || binding_.OwnsGate();}
private:
    Binding& binding_;std::string app_,request_;
    std::unique_lock<std::mutex> queue_;bool disabled_=false,released_=false;
};
}}  // namespace browser::ocr
