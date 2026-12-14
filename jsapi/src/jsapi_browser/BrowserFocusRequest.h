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
#include <cstdint>
#include <functional>
#include <memory>
#include <mutex>
#include <string>

namespace browser { namespace hostinput {
struct FocusElement {
    std::shared_ptr<void> owner;
    const void* identity=nullptr;
};
struct FocusRequest {
    std::string session;
    uint32_t page=0,sequence=0,generation=0;
    bool visible=false,displayVisible=false,ime=false;
    int legacy=-1;
};
struct FocusFacts {
    int focus=-1,panel=-1;
    uint64_t observedNs=0;
    const char* phase="unavailable";
};

// One UI task per publisher, with no retained callback into a JS object.
class FocusRequestQueue {
public:
    using Task=std::function<void()>;
    using Post=std::function<bool(Task)>;
    using Read=std::function<FocusFacts(const FocusElement&)>;
    using Deliver=std::function<void(const FocusRequest&,const FocusFacts&)>;
    FocusRequestQueue():state_(std::make_shared<State>()){}
    ~FocusRequestQueue(){std::lock_guard<std::mutex> lock(state_->mutex);state_->alive=false;state_->element={};++state_->epoch;}
    void cancel() {
        std::lock_guard<std::mutex> lock(state_->mutex);
        state_->request={};state_->element={};++state_->epoch;
    }
    bool request(const FocusRequest& request,const FocusElement& element,
                 Post ui,Post caller,Read read,Deliver deliver) {
        const auto state=state_;uint64_t epoch=0;
        {
            std::lock_guard<std::mutex> lock(state->mutex);
            if(!state->alive || (!state->request.session.empty() && request.session==state->request.session &&
                (request.page<state->request.page || (request.page==state->request.page && request.sequence<=state->request.sequence))))return false;
            const auto& old=state->request;
            if(old.session!=request.session || old.page!=request.page || old.generation!=request.generation || element.identity!=state->element.identity ||
                old.visible!=request.visible || old.displayVisible!=request.displayVisible || old.ime!=request.ime)++state->epoch;
            state->request=request;state->element=element;
            if(state->pending)return true;
            state->pending=true;epoch=state->epoch;
        }
        auto finished=[state]{std::lock_guard<std::mutex> lock(state->mutex);state->pending=false;};
        if(ui([=]{
            {
                std::lock_guard<std::mutex> lock(state->mutex);
                if(!state->alive || state->epoch!=epoch){state->pending=false;return;}
            }
            const auto facts=read(element);
            if(!caller([=]{
                bool current=false;
                {
                    std::lock_guard<std::mutex> lock(state->mutex);
                    current=state->alive && state->epoch==epoch;
                    state->pending=false;
                }
                if(current)deliver(request,facts);
            }))finished();
        }))return true;
        finished();return false;
    }
private:
    struct State {
        std::mutex mutex;
        bool alive=true,pending=false;
        uint64_t epoch=0;
        FocusRequest request;
        FocusElement element;
    };
    std::shared_ptr<State> state_;
};
} }
