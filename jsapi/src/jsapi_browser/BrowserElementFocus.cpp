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
#include "BrowserElementFocus.h"
#include "JQuickContext.h"
#include <cxxabi.h>
#include <dlfcn.h>
#include <time.h>

namespace browser { namespace hostinput {
using Type=__cxxabiv1::__class_type_info;
static long publicBase(const Type* type,const Type* target,long offset=0,unsigned depth=0) {
    if(!type || !target || depth>12)return -1;
    if(*type==*target)return offset;
    if(auto single=dynamic_cast<const __cxxabiv1::__si_class_type_info*>(type))
        return publicBase(single->__base_type,target,offset,depth+1);
    auto multiple=dynamic_cast<const __cxxabiv1::__vmi_class_type_info*>(type);
    if(!multiple || multiple->__base_count>16)return -1;
    long found=-1;
    for(unsigned i=0;i<multiple->__base_count;++i) {
        const auto& base=multiple->__base_info[i];
        if(!base.__is_public_p() || base.__is_virtual_p())continue;
        const long next=offset+base.__offset();if(next<0 || next>4096)continue;
        const long value=publicBase(base.__base_type,target,next,depth+1);
        if(value>=0){if(found>=0)return -1;found=value;}
    }
    return found;
}
struct ElementFocus::Api {
    using Pointer=void*(*)(const void*);
    using Boolean=bool(*)(const void*);
    using Instance=void*(*)();
    using Unwrap=void*(*)(JSValueConst);
    using Hold=JQuick::sp<JQuick::REF_BASE>(*)(const void*);
    void* module=nullptr;void* base=nullptr;bool valid=false;
    const Type *source=nullptr,*element=nullptr,*component=nullptr,*ref=nullptr,*window=nullptr;
    Unwrap unwrap=nullptr;Hold hold=nullptr;
    Pointer host=nullptr,root=nullptr,focus=nullptr,decor=nullptr;
    Boolean attached=nullptr,showing=nullptr;
    Instance instance=nullptr;void** panel=nullptr;
    template<class T>T symbol(const char* name,bool same=true) {
        void* value=dlsym(module,name);Dl_info info{};
        return value && dladdr(value,&info) && (!same || info.dli_fbase==base)?reinterpret_cast<T>(value):nullptr;
    }
    Api() {
        module=dlopen("libfalcon.so",RTLD_NOLOAD|RTLD_LAZY);
        if(!module)return;
        Dl_info info{};void* anchor=dlsym(module,"_ZN7greenui13WindowManager8instanceEv");
        if(!anchor || !dladdr(anchor,&info))return;base=info.dli_fbase;
        unwrap=symbol<Unwrap>("_ZN12JQBaseObject12FromJSObjectE7JSValue",false);
        source=symbol<const Type*>("_ZTI12JQBaseObject",false);
        element=symbol<const Type*>("_ZTI10BaseElmApi");
        component=symbol<const Type*>("_ZTIN6JQuick9ComponentE");
        ref=symbol<const Type*>("_ZTIN6JQuick8REF_BASEE");
        window=symbol<const Type*>("_ZTIN7greenui7NWindowE");
        hold=symbol<Hold>("_ZNK10BaseElmApi6getElmEv");
        host=symbol<Pointer>("_ZN6JQuick9Component11getHostViewEv");
        root=symbol<Pointer>("_ZN7greenui4View11getRootViewEv");
        attached=symbol<Boolean>("_ZN7greenui4View18isAttachedToWindowEv");
        instance=symbol<Instance>("_ZN7greenui13WindowManager8instanceEv");
        focus=symbol<Pointer>("_ZNK7greenui13WindowManager16getFocusedWindowEv");
        decor=symbol<Pointer>("_ZN7greenui7NWindow12getDecorViewEv");
        showing=symbol<Boolean>("_ZNK7greenui7NWindow9isShowingEv");
        panel=symbol<void**>("_ZN6falcon14_setting_panelE");
        valid=unwrap && source && element && hold && host && root && attached && instance && focus &&
            decor && showing && window && publicBase(component,ref)==0;
    }
    ~Api(){if(module)dlclose(module);}
    void* asWindow(void* object) const {
        if(!object)return nullptr;
        auto table=*reinterpret_cast<void***>(object);
        const auto type=reinterpret_cast<const Type*>(table[-1]);
        const auto delta=reinterpret_cast<const ptrdiff_t*>(table)[-2];
        const long offset=publicBase(type,window);
        return offset>=0 && delta<=0 && delta>=-4096?static_cast<char*>(object)+delta+offset:nullptr;
    }
};
ElementFocus::ElementFocus():api_(new Api){}
ElementFocus::~ElementFocus()=default;
bool ElementFocus::available()const{return api_->valid;}
FocusElement ElementFocus::bind(JSValueConst value)const {
    FocusElement result;if(!available())return result;
    void* raw=api_->unwrap(value);
    void* element=raw?__cxxabiv1::__dynamic_cast(raw,api_->source,api_->element,-1):nullptr;
    if(!element)return result;
    auto held=api_->hold(element);if(!held.get())return result;
    result.identity=held.get();result.owner=std::make_shared<JQuick::sp<JQuick::REF_BASE>>(held);
    return result;
}
FocusFacts ElementFocus::observe(const FocusElement& element,const std::string& app)const {
    FocusFacts result;timespec now{};
    auto finish=[&](){if(!clock_gettime(CLOCK_MONOTONIC,&now))result.observedNs=uint64_t(now.tv_sec)*1000000000+now.tv_nsec;return result;};
    if(!available())return finish();
    if(api_->panel) {
        auto panel=api_->asWindow(*api_->panel);
        result.panel=*api_->panel?(panel?int(api_->showing(panel)):-1):0;
    }
    if(!element.owner){result.phase="element-unbound";return finish();}
    if(JQuick::getTopApp()!=app){result.focus=0;result.phase="other-app";return finish();}
    const auto held=static_cast<JQuick::sp<JQuick::REF_BASE>*>(element.owner.get());
    void* view=api_->host(held->get());
    if(!view || !api_->attached(view)){result.phase="element-detached";return finish();}
    void* ownRoot=api_->root(view);void* manager=api_->instance();
    void* selected=manager?api_->focus(manager):nullptr;void* window=api_->asWindow(selected);
    if(!window){result.phase="window-unknown";return finish();}
    result.focus=ownRoot && api_->showing(window) && ownRoot==api_->decor(window)?1:0;
    if(JQuick::getTopApp()!=app || api_->focus(manager)!=selected)result.focus=0;
    result.phase=result.focus==1?"focused":"unfocused";
    return finish();
}
} }
