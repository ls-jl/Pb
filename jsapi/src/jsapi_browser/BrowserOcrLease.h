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
