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
#include <cstdlib>
#include <cstring>
#include <dlfcn.h>
#include <memory>
#include <typeinfo>
#include <vector>
#include "framework_stat_fixture.h"
void* probe_dlsym(void*, const char*);
int probe_dladdr(const void*, Dl_info*);
char* probe_realpath(const char*, char*);
#define dlsym probe_dlsym
#define dladdr probe_dladdr
#define realpath probe_realpath
#define stat(path, info) firmwareFixtureStat(path, info)
#include "framework_view_geometry.h"
#include "../../jsapi/src/jsapi_browser/BrowserFrameworkHint.h"
#undef dlsym
#undef dladdr
#undef realpath
#undef stat

namespace {
struct View {
    virtual ~View() {}
    int x = 0, y = 0, w = 568, h = 1210;
    bool click = false, longClick = false, bg = false;
    uint32_t color = 0;
};
struct Group : View { std::vector<View*> children; };
struct Decor : Group {} root;
struct Modal : Group {} modal;
struct HintGroup : Group {} hint;
Group plain;
struct Leaf : View {} leaf;
struct Window { virtual ~Window() {} char padding[32]{}; View* decor = &root; } window;
unsigned reads;
bool missing, wrongOffset, showing = true;
uint8_t decorCode[] = {0x01,0x14,0x40,0xf9,0x61,0x00,0x00,0xb4,
    0xe0,0x03,0x01,0xaa,0xc0,0x03,0x5f,0xd6};
int managerToken;
void* manager() { ++reads; return &managerToken; }
void windows(const void* owner, std::vector<void*>& result, int low, int high)
{
    assert(owner == &managerToken && low == INT_MIN && high == INT_MAX);
    ++reads; result.push_back(&window);
}
bool isShowing(const void* owner) { assert(owner == &window); ++reads; return showing; }
int left(const void* owner) { ++reads; return static_cast<const View*>(owner)->x; }
int top(const void* owner) { ++reads; return static_cast<const View*>(owner)->y; }
int width(const void* owner) { ++reads; return static_cast<const View*>(owner)->w; }
int height(const void* owner) { ++reads; return static_cast<const View*>(owner)->h; }
bool yes(const void*) { ++reads; return true; }
bool click(const void* owner) { ++reads; return static_cast<const View*>(owner)->click; }
bool longClick(const void* owner) { ++reads; return static_cast<const View*>(owner)->longClick; }
float alpha(const void*) { ++reads; return 1.f; }
uint32_t color(const void* owner) { ++reads; return static_cast<const View*>(owner)->color; }
void* background(const void* owner) { ++reads; return static_cast<const View*>(owner)->bg ? &managerToken : nullptr; }
int count(const void* owner) { ++reads; return static_cast<const Group*>(owner)->children.size(); }
void* child(const void* owner, int index)
{
    ++reads; return static_cast<const Group*>(owner)->children.at(index);
}
struct Binding { const char* name; void* pointer; uintptr_t offset; };
Binding bindings[] = {
    {"_ZN7greenui13WindowManager8instanceEv", (void*)manager, 0x6664e0},
    {"_ZNK7greenui13WindowManager20getRenderableWindowsERSt6vectorIPNS_6WindowESaIS3_EEii", (void*)windows, 0x667b50},
    {"_ZNK7greenui7NWindow9isShowingEv", (void*)isShowing, 0x46f6f0},
    {"_ZN7greenui7NWindow12getDecorViewEv", (void*)decorCode, 0x46f830},
    {"_ZNK7greenui4View7getLeftEv", (void*)left, 0x489a60},
    {"_ZNK7greenui4View6getTopEv", (void*)top, 0x489a80},
    {"_ZNK7greenui4View8getWidthEv", (void*)width, 0x489b70},
    {"_ZNK7greenui4View9getHeightEv", (void*)height, 0x489b80},
    {"_ZNK7greenui4View9isVisibleEv", (void*)yes, 0x489d00},
    {"_ZNK7greenui4View11isClickableEv", (void*)click, 0x48a020},
    {"_ZNK7greenui4View15isLongClickableEv", (void*)longClick, 0x48a1b0},
    {"_ZNK7greenui4View8getAlphaEv", (void*)alpha, 0x48a6b0},
    {"_ZNK7greenui4View18getBackgroundColorEv", (void*)color, 0x48a690},
    {"_ZNK7greenui4View13getBackgroundEv", (void*)background, 0x48a6a0},
    {"_ZNK7greenui9ViewGroup13getChildCountEv", (void*)count, 0x48ed10},
    {"_ZNK7greenui9ViewGroup10getChildAtEi", (void*)child, 0x48fc50},
    {"_ZTIN7greenui4ViewE", (void*)&typeid(View), 0x9fe3d0},
    {"_ZTIN7greenui9ViewGroupE", (void*)&typeid(Group), 0x9fe678},
};
Binding* current;
}

void* probe_dlsym(void*, const char* name)
{
    for (auto& binding : bindings) if (!std::strcmp(name, binding.name)) {
        current = &binding;
        return missing ? nullptr : binding.pointer;
    }
    assert(false); return nullptr;
}
int probe_dladdr(const void* pointer, Dl_info* result)
{
    result->dli_fname = "/usr/lib/libfalcon.so";
    if (current && pointer == current->pointer) {
        result->dli_fbase = (void*)(uintptr_t(pointer) - current->offset + (wrongOffset ? 1 : 0));
        return 1;
    }
    const std::pair<const void*, const char*> objects[] = {
        {&window, "_ZTVN6JQuick14FloatingWindowE"},
        {&root, "_ZTVN7greenui9DecorViewE"},
        {&modal, "_ZTVN6JQuick13ModalRootViewE"},
        {&hint, "_ZTVN7greenui9ViewGroupE"},
        {&plain, "_ZTVN7greenui9ViewGroupE"},
        {&leaf, "_ZTVN7greenui4ViewE"},
    };
    for (const auto& object : objects) {
        void* vptr = nullptr; std::memcpy(&vptr, object.first, sizeof(vptr));
        if (vptr == pointer) { result->dli_sname = object.second; return 1; }
    }
    return 0;
}
char* probe_realpath(const char* path, char* output) { std::strcpy(output, path); return output; }

int main()
{
    assert(reinterpret_cast<char*>(&window.decor) - reinterpret_cast<char*>(&window) == 0x28);
    for (int fault = 0; fault != 2; ++fault) {
        missing = fault == 0; wrongOffset = fault == 1; reads = 0;
        const auto result = geometry_probe::read();
        assert(!result.supported && !result.complete && !reads);
    }
    missing = wrongOffset = false;
    root.children = {&leaf}; leaf.w = 120; leaf.h = 8; leaf.color = 0xffffffff;
    auto result = geometry_probe::read();
    assert(result.supported && result.complete && result.nodes.size() == 2);
    assert(result.nodes[1].parent == 0 && result.nodes[1].width == 120 && result.nodes[1].height == 8);
    assert(result.nodes[1].color == 0xffffffff && !result.nodes[1].clickable);
    root.children = {&root};
    assert(!geometry_probe::read().complete);
    root.children = {nullptr};
    assert(!geometry_probe::read().complete);
    window.decor = nullptr;
    assert(!geometry_probe::read().complete);
    window.decor = &root; showing = false;
    assert(!geometry_probe::read().complete);
    showing = true; root.children = {&leaf}; leaf.w = -1;
    assert(!geometry_probe::read().complete);
    leaf.w = 120;
    std::vector<std::unique_ptr<Group>> chain;
    for (int i = 0; i < 14; ++i) chain.emplace_back(new Group);
    root.children = {chain[0].get()};
    for (size_t i = 1; i < chain.size(); ++i) chain[i-1]->children = {chain[i].get()};
    result = geometry_probe::read();
    assert(!result.complete && result.nodes.size() == 13);
    root.children = {&modal}; modal.children = {&hint};
    modal.y = 1162; modal.h = 48;
    hint.x = 194; hint.y = 28; hint.w = 180; hint.h = 8; hint.bg = true;
    browser::framework::Scene scene;
    scene.complete = true;
    scene.windows.push_back({"_ZTVN6JQuick14FloatingWindowE", 0, 0, 100, 3, 568, 1210});
    const auto region = browser::framework::readHint(scene);
    assert(region.valid && region.x == 194 && region.y == 1190 && region.width == 180 && region.height == 8);
    for (int fault = 0; fault != 6; ++fault) {
        if (fault == 0) decorCode[0] ^= 1;
        if (fault == 1) modal.click = true;
        if (fault == 2) hint.children = {&leaf};
        if (fault == 3) hint.x = 0;
        if (fault == 4) scene.windows[0].flags = 1;
        if (fault == 5) scene.windows.push_back(scene.windows[0]);
        assert(!browser::framework::readHint(scene).valid);
        decorCode[0] = 0x01; modal.click = false; hint.children.clear(); hint.x = 194;
        scene.windows.resize(1); scene.windows[0].flags = 3;
    }
    scene.windows.clear();
    assert(browser::framework::readHint(scene).valid && !browser::framework::readHint(scene).width);
    puts("Pinned floating-view diagnostic: bounded traversal, actual RTTI leaf/group dispatch and unsupported ABI passed");
}
