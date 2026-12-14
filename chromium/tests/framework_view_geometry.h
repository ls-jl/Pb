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
/*
 * Diagnostic only, pinned Y07 firmware. No content text, hooks or mutation.
 * Never use this raw ABI inspection as production touch admission.
 */
#pragma once
#include "../../jsapi/src/jsapi_browser/BrowserFrameworkScene.h"
#include <algorithm>
#include <cmath>
#include <cxxabi.h>
#include <functional>

namespace geometry_probe {
struct Node {
    unsigned window, index;
    int parent, depth, left, top, width, height;
    uint32_t color;
    float alpha;
    bool visible, clickable, longClickable, background;
    std::string type;
};
struct Tree { bool supported = false, complete = false; std::vector<Node> nodes; };

inline Tree read()
{
    using namespace browser::framework;
    using Instance = void*(*)();
    using Windows = void(*)(const void*, std::vector<void*>&, int, int);
    using Scalar = int(*)(const void*);
    using Boolean = bool(*)(const void*);
    using Pointer = void*(*)(const void*);
    using Alpha = float(*)(const void*);
    using Color = uint32_t(*)(const void*);
    using Child = void*(*)(const void*, int);
    using Type = const __cxxabiv1::__class_type_info*;
    std::string rejected;
    Tree tree;
    auto manager = checked<Instance>("_ZN7greenui13WindowManager8instanceEv", 0x6664e0, rejected);
    auto windows = checked<Windows>("_ZNK7greenui13WindowManager20getRenderableWindowsERSt6vectorIPNS_6WindowESaIS3_EEii", 0x667b50, rejected);
    auto showing = checked<Boolean>("_ZNK7greenui7NWindow9isShowingEv", 0x46f6f0, rejected);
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
    if (!manager || !windows || !showing || !left || !top || !width || !height || !visible ||
        !clickable || !longClickable || !alpha || !color || !background || !count || !child ||
        !viewType || !groupType) return tree;
    tree.supported = true;
    void* instance = manager();
    if (!instance) return tree;
    std::vector<void*> renderables, visited;
    windows(instance, renderables, INT_MIN, INT_MAX);
    if (renderables.size() > 32) return tree;
    bool complete = true;
    std::function<void(void*, unsigned, int, int)> walk = [&](void* view, unsigned window, int parent, int depth) {
        if (!view || depth > 12 || tree.nodes.size() >= 96 ||
            std::find(visited.begin(), visited.end(), view) != visited.end()) { complete = false; return; }
        visited.push_back(view);
        const auto type = windowType(view);
        if (type == "unidentified" || type == "none") { complete = false; return; }
        const unsigned index = tree.nodes.size();
        const float opacity = alpha(view);
        const int w = width(view), h = height(view);
        if (!std::isfinite(opacity) || w < 0 || h < 0 || w > 16384 || h > 16384) { complete = false; return; }
        tree.nodes.push_back({window, index, parent, depth, left(view), top(view), w, h,
            color(view), opacity, visible(view), clickable(view), longClickable(view),
            background(view) != nullptr, type});
        // Never call ViewGroup methods on a leaf or an invented class layout.
        void* group = __cxxabiv1::__dynamic_cast(view, viewType, groupType, -1);
        if (!group) return;
        int children = count(group);
        if (children < 0 || children > 96) { complete = false; return; }
        for (int i = 0; i < children && tree.nodes.size() < 96; ++i)
            walk(child(group, i), window, index, depth + 1);
        if (children && tree.nodes.size() >= 96) complete = false;
    };
    for (unsigned i = 0; i < renderables.size(); ++i) {
        void* window = renderables[i];
        if (windowType(window) != "_ZTVN6JQuick14FloatingWindowE") continue;
        if (!showing(window)) { complete = false; continue; }
        // On the SHA-pinned firmware, NWindow::getDecorView() reads +0x28
        // but creates decor when null. Copy only that already-mounted pointer;
        // do not invoke the lazy getter or write any vendor object field.
        void* decor = nullptr;
        std::memcpy(&decor, static_cast<const char*>(window) + 0x28, sizeof(decor));
        walk(decor, i, -1, 0);
    }
    tree.complete = complete;
    return tree;
}
} // namespace geometry_probe
