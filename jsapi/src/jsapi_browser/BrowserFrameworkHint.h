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
#include <cxxabi.h>

namespace browser {
namespace framework {

struct Hint { bool valid = false; int x = 0, y = 0, width = 0, height = 0; };

// A deliberately narrow adapter, not a FloatingWindow whitelist. The verified
// three-node non-interactive hint is the only supported opaque host decoration.
// All other scenes retain strict whole-hole transparency checks.
inline Hint readHint(const Scene& scene)
{
    Hint result;
    using Instance = void*(*)();
    using Windows = void(*)(const void*, std::vector<void*>&, int, int);
    using Scalar = int(*)(const void*);
    using Boolean = bool(*)(const void*);
    using Alpha = float(*)(const void*);
    using Pointer = void*(*)(const void*);
    using Color = uint32_t(*)(const void*);
    using Child = void*(*)(const void*, int);
    using Type = const __cxxabiv1::__class_type_info*;
    unsigned hints = 0, target = 0;
    for (unsigned i = 0; i < scene.windows.size(); ++i) {
        const auto& window = scene.windows[i];
        if (role(window.type) == Role::Floating) { ++hints; target = i; }
    }
    if (!hints) { result.valid = true; return result; }
    if (hints != 1 || !scene.complete) return result;
    const auto& window = scene.windows[target];
    if (window.layer != 100 || window.flags != 3 || window.left || window.top ||
        window.width < 64 || window.height < 64) return result;
    std::string rejected;
    auto manager = checked<Instance>("_ZN7greenui13WindowManager8instanceEv", 0x6664e0, rejected);
    auto windows = checked<Windows>("_ZNK7greenui13WindowManager20getRenderableWindowsERSt6vectorIPNS_6WindowESaIS3_EEii", 0x667b50, rejected);
    auto showing = checked<Boolean>("_ZNK7greenui7NWindow9isShowingEv", 0x46f6f0, rejected);
    auto decorGetter = checked<Pointer>("_ZN7greenui7NWindow12getDecorViewEv", 0x46f830, rejected);
    auto left = checked<Scalar>("_ZNK7greenui4View7getLeftEv", 0x489a60, rejected);
    auto top = checked<Scalar>("_ZNK7greenui4View6getTopEv", 0x489a80, rejected);
    auto width = checked<Scalar>("_ZNK7greenui4View8getWidthEv", 0x489b70, rejected);
    auto height = checked<Scalar>("_ZNK7greenui4View9getHeightEv", 0x489b80, rejected);
    auto visible = checked<Boolean>("_ZNK7greenui4View9isVisibleEv", 0x489d00, rejected);
    auto clickable = checked<Boolean>("_ZNK7greenui4View11isClickableEv", 0x48a020, rejected);
    auto longClickable = checked<Boolean>("_ZNK7greenui4View15isLongClickableEv", 0x48a1b0, rejected);
    auto alpha = checked<Alpha>("_ZNK7greenui4View8getAlphaEv", 0x48a6b0, rejected);
    auto color = checked<Color>("_ZNK7greenui4View18getBackgroundColorEv", 0x48a690, rejected);
    auto background = checked<Pointer>("_ZNK7greenui4View13getBackgroundEv", 0x48a6a0, rejected);
    auto count = checked<Scalar>("_ZNK7greenui9ViewGroup13getChildCountEv", 0x48ed10, rejected);
    auto child = checked<Child>("_ZNK7greenui9ViewGroup10getChildAtEi", 0x48fc50, rejected);
    auto viewType = checked<Type>("_ZTIN7greenui4ViewE", 0x9fe3d0, rejected);
    auto groupType = checked<Type>("_ZTIN7greenui9ViewGroupE", 0x9fe678, rejected);
    if (!manager || !windows || !showing || !decorGetter || !left || !top || !width || !height ||
        !visible || !clickable || !longClickable || !alpha || !color || !background || !count || !child ||
        !viewType || !groupType) return result;
    // Authenticate the actual lazy getter's read offset and non-null return
    // path before peeking. Do not call it: the null path installs new decor.
    static const uint8_t prefix[] = {0x01,0x14,0x40,0xf9,0x61,0x00,0x00,0xb4,
                                    0xe0,0x03,0x01,0xaa,0xc0,0x03,0x5f,0xd6};
    if (std::memcmp(reinterpret_cast<const void*>(decorGetter), prefix, sizeof(prefix))) return result;
    void* instance = manager();
    if (!instance) return result;
    std::vector<void*> current;
    windows(instance, current, INT_MIN, INT_MAX);
    if (current.size() != scene.windows.size() || target >= current.size()) return result;
    void* nativeWindow = current[target];
    if (!nativeWindow || windowType(nativeWindow) != window.type || !showing(nativeWindow)) return result;
    void* nodes[3] = {};
    std::memcpy(&nodes[0], static_cast<const char*>(nativeWindow) + 0x28, sizeof(void*));
    const char* types[] = {"_ZTVN7greenui9DecorViewE", "_ZTVN6JQuick13ModalRootViewE", "_ZTVN7greenui9ViewGroupE"};
    int x[3], y[3], w[3], h[3];
    for (unsigned i = 0; i < 3; ++i) {
        void* node = nodes[i];
        if (!node || windowType(node) != types[i] || !visible(node) || alpha(node) != 1.f ||
            clickable(node) || longClickable(node) || color(node) ||
            (background(node) != nullptr) != (i == 2)) return result;
        void* group = __cxxabiv1::__dynamic_cast(node, viewType, groupType, -1);
        if (!group || count(group) != (i == 2 ? 0 : 1)) return result;
        x[i] = left(node); y[i] = top(node); w[i] = width(node); h[i] = height(node);
        if (i != 2) nodes[i + 1] = child(group, 0);
    }
    if (x[0] || y[0] || w[0] != window.width || h[0] != window.height ||
        x[1] || y[1] <= 0 || w[1] != w[0] || h[1] <= 0 || h[1] > h[0] / 4 ||
        y[1] != h[0] - h[1] || x[2] < 0 || y[2] < 0 || w[2] <= 0 || h[2] <= 0 ||
        w[2] >= w[1] || h[2] >= h[1] || x[2] > w[1] - w[2] || y[2] > h[1] - h[2] ||
        std::abs(2 * x[2] + w[2] - w[1]) > 1) return result;
    result.valid = true;
    result.x = x[1] + x[2]; result.y = y[1] + y[2];
    result.width = w[2]; result.height = h[2];
    return result;
}
} // namespace framework
} // namespace browser
