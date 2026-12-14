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
// Read-only focus experiment. It never issues a browser input/display lease.
#include "jqutil_v2/jqutil.h"
#include "jsmodules/JSCModuleExtension.h"
#include "JQuickContext.h"
#include "jquick_config.h"
#include "looper/FunctionalTask.h"
#include <cxxabi.h>
#include <dlfcn.h>
#include <memory>
#include <atomic>
#include <mutex>
#include <sstream>
#include <fcntl.h>
#include <unistd.h>
#include <time.h>
using namespace JQUTIL_NS;
using Type=__cxxabiv1::__class_type_info;
static long base_offset(const Type* type,const Type* target,long offset=0,unsigned depth=0) {
    if(!type || !target || depth>12)return -1;
    if(*type==*target)return offset;
    if(auto single=dynamic_cast<const __cxxabiv1::__si_class_type_info*>(type))
        return base_offset(single->__base_type,target,offset,depth+1);
    auto multiple=dynamic_cast<const __cxxabiv1::__vmi_class_type_info*>(type);
    if(!multiple || multiple->__base_count>16)return -1;
    long found=-1;
    for(unsigned i=0;i<multiple->__base_count;++i) {
        const auto& base=multiple->__base_info[i];
        if(!base.__is_public_p() || base.__is_virtual_p())continue;
        long next=offset+base.__offset();if(next<0 || next>4096)continue;
        long value=base_offset(base.__base_type,target,next,depth+1);
        if(value>=0){if(found>=0)return -1;found=value;}
    }
    return found;
}
struct Api {
    void* module=nullptr;void* base=nullptr;std::string error;
    template<class T>T symbol(const char* name,bool same=true) {
        void* p=dlsym(module,name);Dl_info info{};
        if(!p || !dladdr(p,&info) || (same && info.dli_fbase!=base)) {
            if(error.empty())error=name;return nullptr;
        }
        return reinterpret_cast<T>(p);
    }
    Api(){
        module=dlopen("libfalcon.so",RTLD_NOLOAD|RTLD_LAZY);
        if(!module){error="falcon-not-loaded";return;}
        Dl_info info{};void* anchor=dlsym(module,"_ZN7greenui13WindowManager8instanceEv");
        if(!anchor || !dladdr(anchor,&info)){error="manager-symbol";return;}base=info.dli_fbase;
    }
};
static std::atomic<unsigned> nextInstance{0},activeInstance{0};
struct State {std::mutex mutex;void* target=nullptr;bool pending=false;unsigned page=0,serial=0,lastBits=~0u;std::string value="{\"phase\":\"unobserved\"}";};
class Probe:public JQBaseObject {
    std::shared_ptr<State> state_=std::make_shared<State>();
    const unsigned identity_=++nextInstance;
public:
    Probe(){activeInstance=identity_;}
    void sample(JQFunctionInfo& info) {
        int page=0;
        if(info.Length()<2 || JS_ToInt32(info.GetContext(),&page,info[1]) || page<=0)return;
        auto state=state_;{
            std::lock_guard<std::mutex> lock(state->mutex);
            info.GetReturnValue().Set(state->value);
            if(static_cast<unsigned>(page)<state->page || activeInstance!=identity_)return;
            if(static_cast<unsigned>(page)>state->page){state->page=page;++state->serial;state->pending=false;state->target=nullptr;}
        }
        Api api;
        using Raw=void*(*)(JSValueConst);
        using Elm=JQuick::sp<JQuick::REF_BASE>(*)(const void*);
        using Pointer=void*(*)(const void*);
        using Instance=void*(*)();
        using Boolean=bool(*)(const void*);
        auto unwrap=api.symbol<Raw>("_ZN12JQBaseObject12FromJSObjectE7JSValue",false);
        auto source=api.symbol<const Type*>("_ZTI12JQBaseObject",false);
        auto element=api.symbol<const Type*>("_ZTI10BaseElmApi");
        auto component=api.symbol<const Type*>("_ZTIN6JQuick9ComponentE");
        auto ref=api.symbol<const Type*>("_ZTIN6JQuick8REF_BASEE");
        auto nwindow=api.symbol<const Type*>("_ZTIN7greenui7NWindowE");
        auto get=api.symbol<Elm>("_ZNK10BaseElmApi6getElmEv");
        auto host=api.symbol<Pointer>("_ZN6JQuick9Component11getHostViewEv");
        auto root=api.symbol<Pointer>("_ZN7greenui4View11getRootViewEv");
        auto attached=api.symbol<Boolean>("_ZN7greenui4View18isAttachedToWindowEv");
        auto instance=api.symbol<Instance>("_ZN7greenui13WindowManager8instanceEv");
        auto focus=api.symbol<Pointer>("_ZNK7greenui13WindowManager16getFocusedWindowEv");
        auto decor=api.symbol<Pointer>("_ZN7greenui7NWindow12getDecorViewEv");
        auto showing=api.symbol<Boolean>("_ZNK7greenui7NWindow9isShowingEv");
        auto panel=api.symbol<void**>("_ZN6falcon14_setting_panelE");
        if(!api.error.empty() || base_offset(component,ref)!=0) {
            std::lock_guard<std::mutex> lock(state->mutex);
            state->value="{\"phase\":\"api-unavailable\",\"reason\":\""+api.error+"\"}";return;
        }
        void* raw=unwrap(info[0]);
        void* elm=raw?__cxxabiv1::__dynamic_cast(raw,source,element,-1):nullptr;
        if(!elm) {
            std::lock_guard<std::mutex> lock(state->mutex);state->value="{\"phase\":\"element-unavailable\"}";return;
        }
        auto held=get(elm);
        auto looper=JQuick::Looper::getMainLooper();
        if(!held.get() || !looper.get())return;
        const auto app=JQuick::getAppid(info.GetContext());
        const auto directory=JQuick::getDataDir(info.GetContext());
        unsigned epoch=0;const unsigned identity=identity_;
        {
            std::lock_guard<std::mutex> lock(state->mutex);
            if(state->pending && state->target==held.get())return;
            epoch=++state->serial;state->target=held.get();state->pending=true;
        }
        JQuick::sp<JQuick::Handler> handler=new JQuick::Handler(looper);
        auto observe=std::make_shared<std::function<void()>>();
        std::weak_ptr<std::function<void()>> weak=observe;
        auto rounds=std::make_shared<unsigned>(0);
        *observe=[=]{
            {std::lock_guard<std::mutex> lock(state->mutex);if(state->serial!=epoch || activeInstance!=identity)return;}
            bool top=JQuick::getTopApp()==app;
            void* manager=instance();void* selected=manager?focus(manager):nullptr;
            void* view=host(held.get());bool isAttached=view && attached(view);
            void* ownRoot=isAttached?root(view):nullptr;
            void* selectedRoot=nullptr;bool isShowing=false;
            if(selected) {
                // Itanium RTTI supplies the complete object and public base
                // adjustments; no firmware field offsets or function hashes.
                auto table=*reinterpret_cast<void***>(selected);
                auto type=reinterpret_cast<const Type*>(table[-1]);
                auto delta=reinterpret_cast<const ptrdiff_t*>(table)[-2];
                long adjustment=base_offset(type,nwindow);
                if(adjustment>=0 && delta<=0 && delta>=-4096) {
                    auto window=static_cast<char*>(selected)+delta+adjustment;
                    isShowing=showing(window);if(isShowing)selectedRoot=decor(window);
                }
            }
            bool matched=ownRoot && ownRoot==selectedRoot;
            int panelState=panel?(*panel?int(showing(*panel)):0):-1;
            top=top && JQuick::getTopApp()==app && manager && focus(manager)==selected;
            std::ostringstream out;timespec now{};clock_gettime(CLOCK_MONOTONIC,&now);
            out<<"{\"phase\":\"observed\",\"top\":"<<top<<",\"attached\":"<<isAttached
                <<",\"focused_showing\":"<<isShowing<<",\"root_match\":"<<matched<<",\"panel\":"<<panelState
                <<",\"candidate_focus\":"<<(top&&isAttached&&isShowing&&matched)<<",\"page\":"<<page
                <<",\"monotonic_ms\":"<<(uint64_t(now.tv_sec)*1000+now.tv_nsec/1000000)<<"}";
            bool changed=false;
            unsigned bits=top|(isAttached<<1)|(isShowing<<2)|(matched<<3)|((panelState+1)<<4);
            std::string value=out.str();{
                std::lock_guard<std::mutex> lock(state->mutex);
                if(state->serial!=epoch || activeInstance!=identity)return;
                state->value=value;
                changed=state->lastBits!=bits;state->lastBits=bits;
            const auto path=directory+"/focus-observation.json";
            int fd=open(path.c_str(),O_WRONLY|O_CREAT|O_TRUNC|O_CLOEXEC|O_NOFOLLOW,0600);
            if(fd>=0){const auto size=write(fd,value.data(),value.size());(void)size;close(fd);}
            if(changed) {
                fd=open((directory+"/focus-transitions.jsonl").c_str(),O_WRONLY|O_CREAT|O_APPEND|O_CLOEXEC|O_NOFOLLOW,0600);
                const auto line=value+"\n";if(fd>=0){const auto size=write(fd,line.data(),line.size());(void)size;close(fd);}
            }
            }
            auto again=weak.lock();
            if(++*rounds<20 && again && handler->postDelayed(new JQuick::std::FunctionalTask([again]{(*again)();}),100))return;
            std::lock_guard<std::mutex> lock(state->mutex);if(state->serial==epoch)state->pending=false;
        };
        if(!handler->post(new JQuick::std::FunctionalTask([observe]{(*observe)();}))) {
            std::lock_guard<std::mutex> lock(state->mutex);state->pending=false;
        }
    }
};
static std::vector<std::string> exports={"focusProbe"};
static int init(JSContext* ctx,JSModuleDef* module) {
    auto env=JQModuleEnv::CreateModule(ctx,module,"focusprobe");
    auto tpl=JQFunctionTemplate::New(env.get(),"FocusProbe");
    tpl->InstanceTemplate()->setObjectCreator([]{return new Probe();});
    tpl->SetProtoMethod("sample",&Probe::sample);
    env->setModuleExport("focusProbe",tpl->CallConstructor());env->setModuleExportDone(JS_UNDEFINED,exports);return 0;
}
DEF_MODULE_LOAD_FUNC_EXPORT(focusprobe,init,exports)
extern "C" JQUICK_EXPORT void custom_init_jsapis(){registerCModuleLoader("focusprobe",&focusprobe_module_load);}
