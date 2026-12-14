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
#include <cassert>
#include <cstdio>
#include <cstring>
#include <dlfcn.h>
#include <string>
#include <vector>
#include "framework_stat_fixture.h"
void* profile_dlsym(void*, const char*);
int profile_dladdr(const void*, Dl_info*);
char* profile_realpath(const char*, char*);
int profile_stat(const char*, struct stat*);
#define dlsym profile_dlsym
#define dladdr profile_dladdr
#define realpath profile_realpath
#define stat(path, info) profile_stat(path, info)
#include "../../jsapi/src/jsapi_browser/BrowserFrameworkGestures.h"
#undef dlsym
#undef dladdr
#undef realpath
#undef stat

namespace {
const char* anchor = "_ZN7greenui13WindowManager8instanceEv";
const char* dispatch = "_ZN7greenui13WindowManager18dispatchTouchEventENS_11MotionEventE";
struct Binding { const char* name; uintptr_t original; };
const Binding bindings[] = {
    {"_ZN7greenui15TopSwipeGesture12onTouchEventERNS_11MotionEventE",0x66b2d0},
    {"_ZN7greenui18BottomSwipeGesture12onTouchEventERNS_11MotionEventE",0x6682b0},
    {"_ZN7greenui18BottomSwipeGestureC1Eff",0x6687f0},
    {"_ZN7greenui20LeftSwipeBackGesture12onTouchEventERNS_11MotionEventE",0x66ad50},
    {"_ZN6falcon22TopSettingPanelGestureC1EPNS_12SettingPanelE",0x2fb0f0},
    {"_ZN6falcon25BottomSettingPanelGestureC1Ev",0x2fb130},
    {dispatch,0x666aa0}, {"falcon_entry",0x2c6700}, {anchor,0x6664e0},
};
std::vector<unsigned char> image(0x700000);
bool y02, wrong_path, foreign_dispatch, bad_offset, missing;
std::string corrupt;
const browser::framework::MebSymbol* metadata(const Binding& b) {
    return y02 ? browser::framework::y02Symbol(b.name,b.original) : browser::framework::mebSymbol(b.name,b.original);
}
uint64_t fingerprint(const void* code,size_t size) {
    for(const auto& b:bindings) {
        const auto* symbol=metadata(b);assert(symbol);
        if(code==image.data()+symbol->offset) {
            assert(size==symbol->size);
            return symbol->digest ^ (corrupt==b.name ? 1 : 0);
        }
    }
    assert(false);return 0;
}
}

void* profile_dlsym(void*,const char* name) {
    for(const auto& b:bindings)if(!std::strcmp(name,b.name))
        return missing ? nullptr : image.data()+metadata(b)->offset+(bad_offset ? 4 : 0);
    assert(false);return nullptr;
}
int profile_dladdr(const void* pointer,Dl_info* out) {
    out->dli_fname="/verified/libfalcon.so";
    out->dli_fbase=image.data();
    if(foreign_dispatch && pointer==image.data()+0x6654a0)out->dli_fbase=image.data()+4;
    return 1;
}
char* profile_realpath(const char* path,char* result) {
    std::strcpy(result,wrong_path && !std::strcmp(path,"/verified/libfalcon.so") ? "/foreign.so" : "/usr/lib/libfalcon.so");
    return result;
}
int profile_stat(const char* path, struct stat* out) { return firmwareFixtureStat(path,out,wrong_path); }
int main() {
    using namespace browser::framework;
    for(bool variant:{false,true}) {
        y02=variant;
        for(const auto& b:bindings) {
            std::string rejected;
            assert(checked<void*>(b.name,b.original,rejected,fingerprint)==image.data()+metadata(b)->offset);
            assert(rejected.empty());
        }
        assert(gestureRulesMatch(fingerprint));
        // Every full function, plus the module anchor, is independently pinned.
        for(const auto& b:bindings) {
            corrupt=b.name;
            assert(!gestureRulesMatch(fingerprint));
        }
        corrupt.clear();
        wrong_path=true;assert(!gestureRulesMatch(fingerprint));wrong_path=false;
        foreign_dispatch=true;assert(!gestureRulesMatch(fingerprint));foreign_dispatch=false;
        bad_offset=true;assert(!gestureRulesMatch(fingerprint));bad_offset=false;
        missing=true;assert(!gestureRulesMatch(fingerprint));missing=false;
    }
    // Y02 differs in exactly the four audited functions; constructors and
    // remaining metadata retain the original MEB profile, not a copied table.
    unsigned changed=0;
    for(const auto& b:bindings) {
        const auto* a=mebSymbol(b.name,b.original);const auto* b2=y02Symbol(b.name,b.original);
        assert(a && b2 && a->offset==b2->offset && a->size==b2->size);
        changed+=a->digest!=b2->digest;
    }
    assert(changed==4 && !y02Symbol("unknown",0x6664e0));
    puts("Actual firmware resolver: pinned Orange/Y02 rules, every corrupted function, wrong path/offset/module and missing symbols rejected");
}
