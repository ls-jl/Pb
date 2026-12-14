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

#include <climits>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <dlfcn.h>
#include <sstream>
#include <string>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <time.h>
#include <unistd.h>
#include <vector>
#include "BrowserFrameworkMeb.h"
#include "BrowserFrameworkY02.h"

namespace browser {
namespace framework {

enum class Role { Unknown, Page, Floating, Keyboard, ControlCenter };
inline Role role(const std::string& name)
{
    if (name == "_ZTVN6falcon13FalconVWindowE") return Role::Page;
    if (name == "_ZTVN6JQuick14FloatingWindowE") return Role::Floating;
    if (name == "_ZTVN2im13FalconIMPanelE") return Role::Keyboard;
    if (name == "_ZTVN6falcon12SettingPanelE") return Role::ControlCenter;
    return Role::Unknown;
}

struct Window {
    std::string type;
    int left, top, layer, flags, width, height;
};

struct Scene {
    bool supported = false;
    bool complete = false;
    bool focusRendered = false;
    uint64_t observedUs = 0;
    long uiTid = 0;
    int imeHeight = 0;
    std::string focus, rejected;
    std::vector<Window> windows;
};

template<class Hash> inline bool mebModule(const Dl_info& module, Hash hash) {
    void* anchor = dlsym(RTLD_DEFAULT, "_ZN7greenui13WindowManager8instanceEv");
    Dl_info info{};
    return anchor && dladdr(anchor, &info) && info.dli_fbase == module.dli_fbase &&
        uintptr_t(anchor) - uintptr_t(info.dli_fbase) == 0x664ee0 &&
        hash(anchor, 0x90) == UINT64_C(0xb3cfc188cd5122f1);
}

template<class Hash> inline const MebSymbol* relocatedSymbol(const char* name, uintptr_t original,
                                                            const Dl_info& module, Hash hash)
{
    const auto* symbol = mebSymbol(name, original);
    if (!symbol || !mebModule(module, hash)) return nullptr;
    void* dispatch = dlsym(RTLD_DEFAULT, "_ZN7greenui13WindowManager18dispatchTouchEventENS_11MotionEventE");
    Dl_info info{};
    if (!dispatch || !dladdr(dispatch, &info) || info.dli_fbase != module.dli_fbase ||
        uintptr_t(dispatch) - uintptr_t(info.dli_fbase) != 0x6654a0) return nullptr;
    const uint64_t digest = hash(dispatch, 0x300);
    if (digest == UINT64_C(0x38533ed47128c33d)) return symbol;
    if (digest == UINT64_C(0x494859b5e3162288)) return y02Symbol(name, original);
    return nullptr;
}

template<class Function, class Hash> inline Function checked(const char* name, uintptr_t offset,
                                                            std::string& rejected, Hash hash)
{
    void* symbol = dlsym(RTLD_DEFAULT, name);
    Dl_info library{};
    bool found = symbol && dladdr(symbol, &library) && library.dli_fname;
    struct stat actual{}, expected{};
    const bool path = found && !stat(library.dli_fname, &actual) && !stat("/usr/lib/libfalcon.so", &expected) &&
        S_ISREG(actual.st_mode) && actual.st_dev == expected.st_dev && actual.st_ino == expected.st_ino;
    const uintptr_t observed = found ? uintptr_t(symbol) - uintptr_t(library.dli_fbase) : 0;
    const auto* meb = path && observed != offset ? relocatedSymbol(name, offset, library, hash) : nullptr;
    bool matched = path && (observed == offset || (meb && observed == meb->offset &&
        (!meb->size || hash(symbol, meb->size) == meb->digest)));
    if (!matched) {
        if (!rejected.empty()) rejected += ',';
        std::ostringstream reason;
        reason << name << ':' << (found ? uintptr_t(symbol) - uintptr_t(library.dli_fbase) : 0) << ':' << path;
        rejected += reason.str();
        return nullptr;
    }
    return reinterpret_cast<Function>(symbol);
}

template<class Function> inline Function checked(const char* name, uintptr_t offset, std::string& rejected)
{
    return checked<Function>(name, offset, rejected, frameworkCodeHash);
}

inline std::string windowType(void* window)
{
    if (!window) return "none";
    Dl_info symbol{};
    void* vtable = nullptr;
    std::memcpy(&vtable, window, sizeof(vtable));
    if (!dladdr(vtable, &symbol) || !symbol.dli_sname) return "unidentified";
    std::string name(symbol.dli_sname);
    if (name.size() > 160 || name.find_first_not_of(
        "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_") != std::string::npos)
        return "unidentified";
    return name;
}

// Call only on the framework's UI looper. This verified ABI adapter never
// mutates Window/IME state and is not a license to bypass scene/input checks.
inline Scene readScene()
{
    Scene scene;
    using Instance = void*(*)();
    using Focus = void*(*)(const void*);
    using Scalar = int(*)(const void*);
    using Windows = void(*)(const void*, std::vector<void*>&, int, int);
    auto manager = checked<Instance>("_ZN7greenui13WindowManager8instanceEv", 0x6664e0, scene.rejected);
    auto focused = checked<Focus>("_ZNK7greenui13WindowManager16getFocusedWindowEv", 0x666580, scene.rejected);
    auto windows = checked<Windows>("_ZNK7greenui13WindowManager20getRenderableWindowsERSt6vectorIPNS_6WindowESaIS3_EEii", 0x667b50, scene.rejected);
    auto left = checked<Scalar>("_ZNK7greenui6Window7getLeftEv", 0x665dd0, scene.rejected);
    auto top = checked<Scalar>("_ZNK7greenui6Window6getTopEv", 0x665de0, scene.rejected);
    auto layer = checked<Scalar>("_ZNK7greenui6Window8getLayerEv", 0x665df0, scene.rejected);
    auto flags = checked<Scalar>("_ZNK7greenui6Window8getFlagsEv", 0x665e20, scene.rejected);
    // This pinned ABI's Window has one public NWindow base at offset zero
    // (verified RTTI); these scalar getters do not install/create decor views.
    auto width = checked<Scalar>("_ZNK7greenui7NWindow8getWidthEv", 0x46f6d0, scene.rejected);
    auto windowHeight = checked<Scalar>("_ZNK7greenui7NWindow9getHeightEv", 0x46f6e0, scene.rejected);
    auto method = checked<Instance>("_ZN7greenui16InputMethodProxy8instanceEv", 0x46ebc0, scene.rejected);
    auto height = checked<Scalar>("_ZN7greenui16InputMethodProxy18getSoftInputHeightEv", 0x46e710, scene.rejected);
    if (!manager || !focused || !windows || !left || !top || !layer || !flags ||
        !width || !windowHeight || !method || !height) return scene;
    scene.supported = true;
    void* instance = manager();
    void* ime = method();
    if (!instance || !ime) return scene;
    std::vector<void*> visible;
    windows(instance, visible, INT_MIN, INT_MAX);
    if (visible.size() > 32) return scene;
    void* focus = focused(instance);
    scene.focus = windowType(focus);
    for (void* window : visible) {
        if (!window) return scene;
        scene.focusRendered |= window == focus;
        scene.windows.push_back({windowType(window), left(window), top(window), layer(window), flags(window),
            width(window), windowHeight(window)});
    }
    struct timespec now{};
    if (clock_gettime(CLOCK_MONOTONIC, &now)) return scene;
    scene.observedUs = uint64_t(now.tv_sec) * 1000000 + now.tv_nsec / 1000;
    scene.uiTid = syscall(SYS_gettid);
    scene.imeHeight = height(ime);
    scene.complete = true;
    return scene;
}

} // namespace framework
} // namespace browser
