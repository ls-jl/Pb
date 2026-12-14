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
#include "../src/jsapi_browser/BrowserFocusRequest.h"
#include <cassert>
#include <vector>
using namespace browser::hostinput;
using Tasks=std::vector<FocusRequestQueue::Task>;
static void run(Tasks& tasks){auto task=std::move(tasks.front());tasks.erase(tasks.begin());task();}
int main() {
    Tasks ui,caller;unsigned reads=0,delivered=0;FocusRequest last;
    auto post=[&](FocusRequestQueue::Task task){ui.push_back(std::move(task));return true;};
    auto back=[&](FocusRequestQueue::Task task){caller.push_back(std::move(task));return true;};
    auto read=[&](const FocusElement&){++reads;FocusFacts facts;facts.focus=1;facts.panel=0;facts.observedNs=100;return facts;};
    auto deliver=[&](const FocusRequest& request,const FocusFacts&){++delivered;last=request;};
    FocusElement element;element.owner=std::make_shared<int>(1);element.identity=element.owner.get();
    FocusRequest request;request.session=std::string(32,'a');request.page=1;request.sequence=1;request.generation=1;
    request.visible=true;request.displayVisible=true;
    FocusRequestQueue queue;
    assert(queue.request(request,element,post,back,read,deliver));
    ++request.sequence;assert(queue.request(request,element,post,back,read,deliver));
    assert(ui.size()==1);run(ui);assert(caller.size()==1 && reads==1);
    run(caller);assert(delivered==1 && last.sequence==1);
    ++request.sequence;assert(queue.request(request,element,post,back,read,deliver));
    run(ui);queue.cancel();run(caller);assert(delivered==1);
    ++request.sequence;assert(queue.request(request,element,post,back,read,deliver));
    ++request.page;request.sequence=1;
    assert(queue.request(request,element,post,back,read,deliver));
    run(ui);assert(caller.empty() && delivered==1);
    ++request.sequence;assert(queue.request(request,element,post,back,read,deliver));
    run(ui);++request.generation;++request.sequence;
    assert(queue.request(request,element,post,back,read,deliver));
    run(caller);assert(delivered==1);
    ++request.sequence;assert(queue.request(request,element,post,back,read,deliver));
    run(ui);request.ime=true;++request.sequence;
    assert(queue.request(request,element,post,back,read,deliver));run(caller);assert(delivered==1);
    request.ime=false;++request.sequence;
    assert(queue.request(request,element,post,back,read,deliver));
    FocusElement other;other.owner=std::make_shared<int>(2);other.identity=other.owner.get();
    ++request.sequence;assert(queue.request(request,other,post,back,read,deliver));run(ui);
    assert(caller.empty());
    ++request.sequence;assert(queue.request(request,other,post,back,read,deliver));run(ui);run(caller);
    assert(delivered==2);
    assert(!queue.request(request,other,post,back,read,deliver));
    queue.cancel();++request.sequence;
    auto fail=[](FocusRequestQueue::Task){return false;};
    assert(!queue.request(request,other,fail,back,read,deliver));
    ++request.sequence;assert(queue.request(request,other,post,fail,read,deliver));run(ui);assert(caller.empty());
    std::weak_ptr<void> weak=other.owner;
    ++request.sequence;assert(queue.request(request,other,post,back,read,deliver));
    other.owner.reset();queue.cancel();run(ui);assert(weak.expired());
    auto doomed=std::unique_ptr<FocusRequestQueue>(new FocusRequestQueue);
    ++request.sequence;assert(doomed->request(request,element,post,back,read,deliver));
    const auto before=reads;doomed.reset();run(ui);assert(reads==before && caller.empty());
}
