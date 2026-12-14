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
#include <cstdlib>
#include <cstring>
#include <dlfcn.h>
#include <cassert>
#include <cstdio>
#include <string>
#include <vector>
#include "framework_stat_fixture.h"
void* probe_dlsym(void*, const char*);
int probe_dladdr(const void*, Dl_info*);
char* probe_realpath(const char*, char*);
int probe_stat(const char*, struct stat*);
#define dlsym probe_dlsym
#define dladdr probe_dladdr
#define realpath probe_realpath
#define stat(path, info) probe_stat(path, info)
#include "framework_state_probe.cc"
#include "../../jsapi/src/jsapi_browser/BrowserFrameworkGestures.h"
#undef dlsym
#undef dladdr
#undef realpath
#undef stat

namespace {
unsigned native_reads;
bool keyboard, control_center, missing, wrong_path, wrong_offset;
struct TestWindow { virtual ~TestWindow() {} };
struct PageWindow : TestWindow {} page_window;
struct KeyboardWindow : TestWindow {} keyboard_window;
struct PanelWindow : TestWindow {} panel_window;
int manager_token, ime_token;
int wm_width = 568, wm_height = 1210;
char code_token[4096];
void* manager_instance() { ++native_reads; return &manager_token; }
void* method_instance() { ++native_reads; return &ime_token; }
void* focus_window(const void* manager)
{
    assert(manager == &manager_token); ++native_reads;
    if (keyboard) return &keyboard_window;
    if (control_center) return &panel_window;
    return &page_window;
}
void list_windows(const void* manager, std::vector<void*>& result, int low, int high)
{
    assert(manager == &manager_token && low == INT_MIN && high == INT_MAX);
    ++native_reads;
    result.push_back(&page_window);
    if (keyboard) result.push_back(&keyboard_window);
    if (control_center) result.push_back(&panel_window);
}
int zero(const void*) { ++native_reads; return 0; }
int height(const void* method) { assert(method == &ime_token); ++native_reads; return 590; }
int width(const void*) { ++native_reads; return 568; }
int window_height(const void*) { ++native_reads; return 1210; }
int device_width(void* manager) { assert(manager == &manager_token); ++native_reads; return wm_width; }
int device_height(void* manager) { assert(manager == &manager_token); ++native_reads; return wm_height; }
bool back_disabled(void* manager) { assert(manager == &manager_token); ++native_reads; return true; }
struct Binding { const char* name; void* function; uintptr_t offset; };
Binding bindings[] = {
    {"_ZN7greenui13WindowManager8instanceEv", (void*)manager_instance, 0x6664e0},
    {"_ZNK7greenui13WindowManager16getFocusedWindowEv", (void*)focus_window, 0x666580},
    {"_ZNK7greenui13WindowManager20getRenderableWindowsERSt6vectorIPNS_6WindowESaIS3_EEii", (void*)list_windows, 0x667b50},
    {"_ZNK7greenui6Window7getLeftEv", (void*)zero, 0x665dd0},
    {"_ZNK7greenui6Window6getTopEv", (void*)zero, 0x665de0},
    {"_ZNK7greenui6Window8getLayerEv", (void*)zero, 0x665df0},
    {"_ZNK7greenui6Window8getFlagsEv", (void*)zero, 0x665e20},
    {"_ZNK7greenui7NWindow8getWidthEv", (void*)width, 0x46f6d0},
    {"_ZNK7greenui7NWindow9getHeightEv", (void*)window_height, 0x46f6e0},
    {"_ZN7greenui16InputMethodProxy8instanceEv", (void*)method_instance, 0x46ebc0},
    {"_ZN7greenui16InputMethodProxy18getSoftInputHeightEv", (void*)height, 0x46e710},
    {"_ZN7greenui13WindowManager14getDeviceWidthEv", (void*)device_width, 0x666900},
    {"_ZN7greenui13WindowManager15getDeviceHeightEv", (void*)device_height, 0x666920},
    {"_ZN7greenui13WindowManager20disableLeftSwipeBackEv", (void*)back_disabled, 0x667400},
    {"_ZN7greenui15TopSwipeGesture12onTouchEventERNS_11MotionEventE", code_token, 0x66b2d0},
    {"_ZN7greenui18BottomSwipeGesture12onTouchEventERNS_11MotionEventE", code_token, 0x6682b0},
    {"_ZN7greenui18BottomSwipeGestureC1Eff", code_token, 0x6687f0},
    {"_ZN7greenui20LeftSwipeBackGesture12onTouchEventERNS_11MotionEventE", code_token, 0x66ad50},
    {"_ZN6falcon22TopSettingPanelGestureC1EPNS_12SettingPanelE", code_token, 0x2fb0f0},
    {"_ZN6falcon25BottomSettingPanelGestureC1Ev", code_token, 0x2fb130},
    {"_ZN7greenui13WindowManager18dispatchTouchEventENS_11MotionEventE", code_token, 0x666aa0},
    {"falcon_entry", code_token, 0x2c6700},
};
Binding* current;
}

void* probe_dlsym(void*, const char* name)
{
    for (auto& item : bindings) if (!std::strcmp(item.name, name)) {
        current = &item;
        return missing ? nullptr : item.function;
    }
    assert(false); return nullptr;
}

int probe_dladdr(const void* pointer, Dl_info* result)
{
    result->dli_fname = "/verified/libfalcon.so";
    if (current && pointer == current->function) {
        result->dli_fbase = (void*)(uintptr_t(pointer) - current->offset + (wrong_offset ? 1 : 0));
        return 1;
    }
    const std::pair<TestWindow*, const char*> windows[] = {
        {&page_window, "_ZTVN6falcon13FalconVWindowE"},
        {&keyboard_window, "_ZTVN2im13FalconIMPanelE"},
        {&panel_window, "_ZTVN6falcon12SettingPanelE"},
    };
    for (const auto& window : windows) {
        void* vtable;
        std::memcpy(&vtable, window.first, sizeof(vtable));
        if (pointer == vtable) { result->dli_sname = window.second; return 1; }
    }
    return 0;
}

char* probe_realpath(const char* path, char* result)
{
    std::strcpy(result, wrong_path && !std::strcmp(path, "/verified/libfalcon.so")
        ? "/foreign.so" : "/usr/lib/libfalcon.so");
    return result;
}

int probe_stat(const char* path, struct stat* out) { return firmwareFixtureStat(path,out,wrong_path); }
int main()
{
    for (int fault = 0; fault != 3; ++fault) {
        missing = fault == 0; wrong_path = fault == 1; wrong_offset = fault == 2;
        native_reads = 0; pending = true;
        sample_ui(generation.load());
        assert(!pending && !native_reads && latest.find("unsupported_abi\":true") != std::string::npos);
    }
    missing = wrong_path = wrong_offset = false;
    for (int mode = 0; mode != 3; ++mode) {
        keyboard = mode == 1; control_center = mode == 2;
        sample_ui(generation.load());
        assert(latest.find("\"ready\":true") != std::string::npos);
        assert(latest.find("\"ime_height\":590") != std::string::npos);
        assert(latest.find("\"width\":568,\"height\":1210") != std::string::npos);
        assert(latest.find("\"windows\":[") != std::string::npos);
        const char* roles[] = {"_ZTVN6falcon13FalconVWindowE", "_ZTVN2im13FalconIMPanelE", "_ZTVN6falcon12SettingPanelE"};
        assert(latest.find(std::string("\"focus\":\"") + roles[mode] + '"') != std::string::npos);
    }
    native_reads = 0;
    latest = "current owner";
    sample_ui(generation.load() - 1);
    assert(!native_reads && latest == "current owner");
    stop(nullptr, JS_UNDEFINED, 0, nullptr);
    assert(latest == "{\"ready\":false}");
    // The real SDK MessageQueue reclaims its Message/Task before returning
    // false on shutdown. The caller must not delete that Task again.
    pending = true;
    enqueue_sample(generation.load(), [](JQuick::Task* task) {
        task->tryCleanup();
        return false;
    });
    assert(!pending);
    using namespace browser::framework;
    const auto* meb = mebSymbol("_ZN7greenui13WindowManager8instanceEv",0x6664e0);
    assert(meb && meb->offset==0x664ee0 && meb->size==0x90 && meb->digest==UINT64_C(0xb3cfc188cd5122f1));
    assert(!mebSymbol("unknown",0x6664e0));
    assert(!mebSymbol("_ZN7greenui13WindowManager8instanceEv",0x664ee0));
    assert(gestureCodeHash("hello", 5) == UINT64_C(0xa430d84680aabd0b));
    auto hashes = [](const void* code, size_t size) -> uint64_t {
        assert(code == code_token);
        switch (size) {
        case 0x334: return UINT64_C(0x6c919adac4333949);
        case 0x538: return UINT64_C(0x51ac858c254f4c6e);
        case 0x4e4: return UINT64_C(0x689fc54aeb3a4607);
        case 0x4f8: return UINT64_C(0xc3786c0327828617);
        case 0x40: return UINT64_C(0x510fcae08e1af463);
        case 0x38: return UINT64_C(0xbd12887edb4cb85f);
        case 0x300: return UINT64_C(0x15a0dfb632dc3557);
        case 0xbd8: return UINT64_C(0xbe50e95d1d0d392d);
        default: assert(false); return 0;
        }
    };
    assert(gestureRulesMatch(hashes));
    assert(!gestureRulesMatch([](const void*, size_t) { return uint64_t(0); }));
    wrong_offset = true; assert(!gestureRulesMatch(hashes)); wrong_offset = false;
    int width = 0, height = 0;
    bool leftBackDisabled = false;
    native_reads = 0;
    assert(!readGestureDimensions(width, height, leftBackDisabled, [] { return false; }) && !native_reads);
    assert(readGestureDimensions(width, height, leftBackDisabled, [] { return true; }) &&
        width == 568 && height == 1210 && leftBackDisabled);
    wm_width = 0;
    assert(!readGestureDimensions(width, height, leftBackDisabled, [] { return true; }));
    puts("Verified-ABI UI reader: unsupported symbols/path/offset, real read dispatch and stale-owner rejection passed");
}
