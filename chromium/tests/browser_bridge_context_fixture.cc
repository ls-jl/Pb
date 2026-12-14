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
// Actual export factory and SDK attachment bodies. VM/template/ref boundaries
// are explicit host seams; this is not a whole-Falcon lifecycle test.
#include <cassert>
#include <cstdint>
#include <functional>
#include <memory>
#include <string>
#include <vector>
struct alignas(8) JSContext {unsigned freed=0;};
class JSBrowserPlayer;
using JSValue=JSBrowserPlayer*;
using JSValueConst=JSValue;
#define JS_VALUE_GET_PTR(value) static_cast<void*>(value)
void JS_FreeContext(JSContext* ctx){++ctx->freed;}
struct JQBaseObject {
    JSContext* _ctx=nullptr;void* _valuePtr=nullptr;
    void OnInit(){}
    SDK_CONTEXT_METHODS
    void _on_js_attach(JSContext*,JSValue);
};
SDK_ATTACH
static unsigned live_players;
class JSBrowserPlayer:public JQBaseObject {
public:
    JSBrowserPlayer(){++live_players;}
    ~JSBrowserPlayer(){--live_players;}
    unsigned pins=0;
    void REF(){++pins;}
    BRIDGE_METHODS
};
struct JQModuleEnv {
    JSContext context;
    std::vector<std::unique_ptr<JSBrowserPlayer>> owned;
};
struct Template {
    JQModuleEnv* env;
    std::function<JSBrowserPlayer*()> creator;
    Template* InstanceTemplate(){return this;}
    void setObjectCreator(std::function<JSBrowserPlayer*()> fn){creator=std::move(fn);}
    template<class Method>void SetProtoMethod(const char*,Method){}
    template<class Method>void SetProtoMethodPromise(const char*,Method){}
    JSValue CallConstructor(){
        auto* instance=creator();
        // The SDK normally establishes ownership in NewObject/JQRefCppSimple.
        // Avoid a double owner in the intentionally failing old-factory control.
        if(!instance->_ctx)env->owned.emplace_back(instance);
        instance->_on_js_attach(&env->context,instance);
        return instance;
    }
};
using JQFunctionTemplateRef=std::unique_ptr<Template>;
struct JQFunctionTemplate {
    static JQFunctionTemplateRef New(JQModuleEnv* env,const char*){
        return std::make_unique<Template>(Template{env,{}});
    }
};
PRODUCTION_FACTORY
int main(){
    {
        JQModuleEnv old;
        auto* first=createBrowserPlayer(&old);
        assert(!first->isJSCallDisabled() && first->getContext()==&old.context);
        first->disableJSCall();
        assert(first->isJSCallDisabled());
        JQModuleEnv next;
        auto* second=createBrowserPlayer(&next);
        assert(first!=second); // No native-object resurrection across contexts.
        assert(!second->isJSCallDisabled() && second->getContext()==&next.context);
        assert(first->isJSCallDisabled() && first->getContext()==&old.context);
        assert(!old.context.freed && !next.context.freed);
        assert(!first->pins && !second->pins);
    }
    assert(live_players==0);
    for(unsigned round=0;round<1000;++round){
        JQModuleEnv current;
        auto* bridge=createBrowserPlayer(&current);
        assert(!bridge->isJSCallDisabled() && bridge->getContext()==&current.context && !bridge->pins);
        bridge->disableJSCall();
        // Framework revocation is still authoritative, not silently cleared.
        assert(bridge->isJSCallDisabled());
    }
    assert(live_players==0);
}
