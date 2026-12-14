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
#include "BrowserHostInputState.h"
#include <cstring>
#include <algorithm>
#include <cmath>
#include "../../../chromium/shared/pen-host-scene.h"

namespace browser {
namespace hostinput {
// Both pinned native BottomSettingPanelGesture constructors use 20px when the
// optional vue setting is absent. makeScene still requires verified rules.
struct SceneConfig { int rotation = -1, edge = 20, width = 0, height = 0, x = 0, y = 0; };

inline struct pen_host_scene makeScene(const Observation& observation, const std::string& session,
                                       bool visible, const SceneConfig& config)
{
    struct pen_host_scene scene{};
    scene.magic = PEN_HOST_SCENE_MAGIC; scene.version = 1;
    if (session.size() != 32) return scene;
    std::memcpy(scene.session, session.data(), 32);
    scene.observed_us = observation.observed * 1000;
    scene.width = config.width; scene.height = config.height;
    const auto& facts = observation.facts;
    // A positively observed system editor/panel must never fall through to
    // pixel-based compatibility admission when another capability is unknown.
    if (facts.keyboard || facts.controlCenter || (facts.foregroundKnown && !facts.foreground)) return scene;
    if (observation.fresh && !facts.supported && visible) scene.state = PEN_HOST_UNSUPPORTED;
    else if (observation.fresh && facts.complete && facts.foreground && !facts.keyboard && !facts.controlCenter &&
        visible && facts.gesturesVerified && config.rotation >= 0 && config.rotation <= 270 && !(config.rotation % 90) &&
        config.edge > 0 && config.edge <= 64 && facts.width >= 64 && facts.height >= 64) {
        scene.state = PEN_HOST_CLEAR;
        auto add = [&](struct pen_host_rect rect) {
            if (rect.width <= 0 || rect.height <= 0) return true;
            rect = pen_host_rect_rotate(rect, facts.width, facts.height, config.rotation);
            rect.x += config.x; rect.y += config.y;
            if (!pen_host_rect_valid(&rect, config.width, config.height) || scene.count == PEN_HOST_SCENE_RECTS) return false;
            scene.reserved[scene.count++] = rect;
            return true;
        };
        bool valid = true;
        if (facts.hint) {
            valid = add({facts.hintX, facts.hintY, facts.hintWidth, facts.hintHeight});
            scene.opacity_count = valid ? 1 : 0;
        }
        // Pinned native rules: top minimum 20px; left minimum 30px; adaptive
        // edge minima are 1% of that axis. Bottom's configured origin is also
        // bounded by its default/closing origin. Top/bottom corners are
        // excluded (max(40px, width / 20)); left-back has no Y exclusion. Expand the
        // continuous bounds outwards by one pixel for inclusive evdev ranges.
        const int horizontal = static_cast<int>(std::ceil(std::max(30.0, facts.width / 100.0))) + 1;
        const int top = static_cast<int>(std::ceil(std::max(20.0, facts.height / 100.0))) + 1;
        const int bottom = static_cast<int>(std::ceil(std::max<double>(top - 1, config.edge))) + 1;
        const int cornerX = static_cast<int>(std::floor(std::max(40.0, facts.width / 20.0))) - 1;
        valid = valid && add({cornerX, 0, facts.width - cornerX * 2, top}) &&
            add({cornerX, facts.height - bottom, facts.width - cornerX * 2, bottom});
        if (!facts.leftBackDisabled) valid = valid && add({0, 0, horizontal, facts.height});
        if (!valid) { scene.state = PEN_HOST_BLOCKED; scene.count = scene.opacity_count = 0; }
    }
    return scene;
}
} // namespace hostinput
} // namespace browser
