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
#include "BrowserFrameworkScene.h"

namespace browser {
namespace framework {

inline uint64_t gestureCodeHash(const void* address, size_t size)
{
    return frameworkCodeHash(address, size);
}

// These are implementation fingerprints, not a security/authentication hash.
// Fingerprinting never patches code or executes copied vendor instructions.
// They pin the constructor
// minima, adaptive origin tests and dispatcher coordinate convention used by
// the mathematical protected regions in BrowserHostScene.h.
template<class Hash> inline bool gestureRulesMatch(Hash hash)
{
    struct Rule { const char* symbol; uintptr_t offset; size_t size; uint64_t digest; };
    static const Rule rules[] = {
        {"_ZN7greenui15TopSwipeGesture12onTouchEventERNS_11MotionEventE", 0x66b2d0, 0x334, UINT64_C(0x6c919adac4333949)},
        {"_ZN7greenui18BottomSwipeGesture12onTouchEventERNS_11MotionEventE", 0x6682b0, 0x538, UINT64_C(0x51ac858c254f4c6e)},
        {"_ZN7greenui18BottomSwipeGestureC1Eff", 0x6687f0, 0x4e4, UINT64_C(0x689fc54aeb3a4607)},
        {"_ZN7greenui20LeftSwipeBackGesture12onTouchEventERNS_11MotionEventE", 0x66ad50, 0x4f8, UINT64_C(0xc3786c0327828617)},
        {"_ZN6falcon22TopSettingPanelGestureC1EPNS_12SettingPanelE", 0x2fb0f0, 0x40, UINT64_C(0x510fcae08e1af463)},
        {"_ZN6falcon25BottomSettingPanelGestureC1Ev", 0x2fb130, 0x38, UINT64_C(0xbd12887edb4cb85f)},
        {"_ZN7greenui13WindowManager18dispatchTouchEventENS_11MotionEventE", 0x666aa0, 0x300, UINT64_C(0x15a0dfb632dc3557)},
        {"falcon_entry", 0x2c6700, 0xbd8, UINT64_C(0xbe50e95d1d0d392d)},
    };
    std::string rejected;
    for (const auto& rule : rules) {
        void* code = checked<void*>(rule.symbol, rule.offset, rejected, hash);
        if (!code) return false;
        Dl_info library{};
        bool meb = dladdr(code, &library) && mebModule(library, hash);
        const auto* expected = meb ? relocatedSymbol(rule.symbol, rule.offset, library, hash) : nullptr;
        if (meb && (!expected || expected->size != rule.size)) return false;
        if (hash(code, rule.size) != (expected ? expected->digest : rule.digest)) return false;
    }
    return true;
}

template<class Verify> inline bool readGestureDimensions(int& width, int& height, bool& leftBackDisabled, Verify verify)
{
    if (!verify()) return false;
    using Instance = void*(*)();
    using Scalar = int(*)(void*);
    using Boolean = bool(*)(void*);
    std::string rejected;
    auto manager = checked<Instance>("_ZN7greenui13WindowManager8instanceEv", 0x6664e0, rejected);
    auto getWidth = checked<Scalar>("_ZN7greenui13WindowManager14getDeviceWidthEv", 0x666900, rejected);
    auto getHeight = checked<Scalar>("_ZN7greenui13WindowManager15getDeviceHeightEv", 0x666920, rejected);
    // Despite the name this method is a getter, used by the native detector
    // itself before every contact. It delegates to the focused Page's flag.
    auto getBackDisabled = checked<Boolean>("_ZN7greenui13WindowManager20disableLeftSwipeBackEv", 0x667400, rejected);
    if (!manager || !getWidth || !getHeight || !getBackDisabled) return false;
    void* instance = manager();
    if (!instance) return false;
    width = getWidth(instance); height = getHeight(instance);
    leftBackDisabled = getBackDisabled(instance);
    return width >= 64 && height >= 64 && width <= 4096 && height <= 4096;
}

inline bool readGestureDimensions(int& width, int& height, bool& leftBackDisabled)
{
    // Framework code remains resident for the host lifetime. Resolve this once
    // on the UI looper; a different firmware never inherits guessed margins.
    static const bool verified = gestureRulesMatch(gestureCodeHash);
    return readGestureDimensions(width, height, leftBackDisabled, [] { return verified; });
}
} // namespace framework
} // namespace browser
