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
#include "BrowserHostInputState.h"
#include "BrowserFrameworkScene.h"
#include "BrowserFrameworkHint.h"
#include "BrowserFrameworkGestures.h"
#include "JQuickContext.h"
#include "looper/FunctionalTask.h"

namespace browser {
namespace hostinput {

std::unique_ptr<Observer> createObserver(bool inspectHint)
{
    return std::unique_ptr<Observer>(new Observer(
        [](std::function<void()> callback) {
            auto looper = JQuick::Looper::getMainLooper();
            if (!looper.get()) return false;
            JQuick::sp<JQuick::Handler> handler = new JQuick::Handler(looper);
            // Handler's Message owns this task on success and rejection.
            return handler->post(new JQuick::std::FunctionalTask(callback));
        },
        [inspectHint](const std::string& app) {
            const auto scene = framework::readScene();
            Facts facts;
            const auto top=JQuick::getTopApp();
            facts.foregroundKnown=!top.empty();
            facts.foreground=facts.foregroundKnown && top==app;
            facts.focusRendered = scene.focusRendered;
            facts.focusType = scene.focus;
            facts.reason = scene.supported ? scene.complete ? "scene" : "incomplete_scene" : scene.rejected;
            facts.supported = scene.supported;
            facts.complete = scene.complete && scene.focusRendered &&
                framework::role(scene.focus) != framework::Role::Unknown;
            unsigned pages = 0;
            for (const auto& window : scene.windows) {
                if (!facts.windowTypes.empty()) facts.windowTypes += ',';
                facts.windowTypes += window.type;
                const auto role = framework::role(window.type);
                if (role == framework::Role::Unknown) facts.complete = false;
                facts.keyboard |= role == framework::Role::Keyboard;
                facts.controlCenter |= role == framework::Role::ControlCenter;
                if (role == framework::Role::Page) { ++pages; facts.width = window.width; facts.height = window.height; }
            }
            facts.pages = pages;
            if (scene.complete && !facts.complete) facts.reason = "unknown_or_unfocused_window";
            if (inspectHint && facts.complete && facts.foreground && !facts.keyboard && !facts.controlCenter) {
                const auto hint = framework::readHint(scene);
                facts.complete = hint.valid && pages == 1 && framework::role(scene.focus) == framework::Role::Page;
                if (!facts.complete) facts.reason = hint.valid ? "page_count_or_focus" : "hint_invalid";
                facts.hint = hint.width > 0 && hint.height > 0;
                facts.hintX = hint.x; facts.hintY = hint.y;
                facts.hintWidth = hint.width; facts.hintHeight = hint.height;
                int width = 0, height = 0;
                facts.gesturesVerified = framework::readGestureDimensions(width, height, facts.leftBackDisabled);
                facts.gestureWidth = width; facts.gestureHeight = height;
                if (!facts.gesturesVerified) { facts.supported = false; facts.complete = false; facts.reason = "gesture_unverified"; }
                else if (width != facts.width || height != facts.height) { facts.complete = false; facts.reason = "dimensions_mismatch"; }
            }
            return facts;
        },
        [] {
            struct timespec now{};
            if (clock_gettime(CLOCK_MONOTONIC, &now)) return uint64_t(0);
            return uint64_t(now.tv_sec) * 1000 + now.tv_nsec / 1000000;
        }));
}

} // namespace hostinput
} // namespace browser
