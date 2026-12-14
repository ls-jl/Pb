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
 * Diagnostic only. Read the verified firmware on its UI looper; no hooks,
 * Window/IME mutation, private messages or injected events.
 */
#include "JQuickContext.h"
#include "jsmodules/JSCModuleExtension.h"
#include "looper/FunctionalTask.h"
#include "../../jsapi/src/jsapi_browser/BrowserFrameworkScene.h"
#ifdef FRAMEWORK_PROBE_VIEW_GEOMETRY
#include "framework_view_geometry.h"
#endif
#include <atomic>
#include <climits>
#include <cstring>
#include <dlfcn.h>
#include <mutex>
#include <sstream>
#include <string>
#include <sys/syscall.h>
#include <time.h>
#include <unistd.h>
#include <vector>

namespace {
std::atomic<bool> pending(false);
std::atomic<unsigned> generation(1);
std::mutex mutex;
std::string latest = "{\"ready\":false}";
unsigned sequence;

void sample_ui(unsigned owner)
{
    if (generation.load() != owner) { pending = false; return; }
    auto scene = browser::framework::readScene();
    std::ostringstream value;
    if (!scene.supported) {
        value << "{\"ready\":false,\"unsupported_abi\":true,\"rejected\":\"" << scene.rejected << "\"}";
    } else if (!scene.complete) {
        value << "{\"ready\":false,\"unsupported_scene\":true}";
    } else {
        value << "{\"ready\":true,\"ui_tid\":" << scene.uiTid
              << ",\"observed_us\":" << scene.observedUs << ",\"ime_height\":" << scene.imeHeight
              << ",\"focus\":\"" << scene.focus << "\",\"windows\":[";
        for (size_t i = 0; i < scene.windows.size(); ++i) {
            const auto& window = scene.windows[i];
            if (i) value << ',';
            value << "{\"type\":\"" << window.type << "\",\"left\":" << window.left
                  << ",\"top\":" << window.top << ",\"layer\":" << window.layer
                  << ",\"flags\":" << window.flags << ",\"width\":" << window.width
                  << ",\"height\":" << window.height << '}';
        }
        value << "],\"sequence\":" << ++sequence;
#ifdef FRAMEWORK_PROBE_VIEW_GEOMETRY
        const auto tree = geometry_probe::read();
        value << ",\"tree_supported\":" << (tree.supported ? "true" : "false")
              << ",\"tree_complete\":" << (tree.complete ? "true" : "false") << ",\"views\":[";
        for (size_t i = 0; i < tree.nodes.size(); ++i) {
            const auto& node = tree.nodes[i];
            if (i) value << ',';
            value << "{\"window\":" << node.window << ",\"index\":" << node.index
                  << ",\"parent\":" << node.parent << ",\"depth\":" << node.depth
                  << ",\"left\":" << node.left << ",\"top\":" << node.top
                  << ",\"width\":" << node.width << ",\"height\":" << node.height
                  << ",\"color\":" << node.color << ",\"alpha\":" << node.alpha
                  << ",\"visible\":" << node.visible << ",\"clickable\":" << node.clickable
                  << ",\"longClickable\":" << node.longClickable << ",\"background\":" << node.background
                  << ",\"type\":\"" << node.type << "\"}";
        }
        value << ']';
#endif
        value << '}';
    }
    {
        std::lock_guard<std::mutex> lock(mutex);
        if (generation.load() == owner) latest = value.str();
    }
    pending = false;
}

template<class Poster> void enqueue_sample(unsigned owner, Poster post)
{
    auto task = new JQuick::std::FunctionalTask([owner] { sample_ui(owner); });
    // SDK Message owns the task even when its queue rejects the post.
    if (!post(task)) pending = false;
}

JSValue poll(JSContext* context, JSValueConst, int, JSValueConst*)
{
    if (JQuick::getAppid(context) != "8001237796221269") return JS_UNDEFINED;
    bool expected = false;
    if (pending.compare_exchange_strong(expected, true)) {
        auto looper = JQuick::Looper::getMainLooper();
        if (looper.get()) {
            JQuick::sp<JQuick::Handler> handler = new JQuick::Handler(looper);
            unsigned owner = generation.load();
            enqueue_sample(owner, [handler](JQuick::Task* task) { return handler->post(task); });
        } else pending = false;
    }
    std::lock_guard<std::mutex> lock(mutex);
    return JS_NewStringLen(context, latest.data(), latest.size());
}

JSValue stop(JSContext*, JSValueConst, int, JSValueConst*)
{
    ++generation;
    std::lock_guard<std::mutex> lock(mutex);
    latest = "{\"ready\":false}";
    return JS_UNDEFINED;
}

int initialize(JSContext* context, JSModuleDef* module)
{
    JS_SetModuleExport(context, module, "poll", JS_NewCFunction(context, poll, "poll", 0));
    JS_SetModuleExport(context, module, "stop", JS_NewCFunction(context, stop, "stop", 0));
    return 0;
}

JSModuleDef* load(JSContext* context, const char* name)
{
    JSModuleDef* module = JS_NewCModule(context, name, initialize);
    if (module) {
        JS_AddModuleExport(context, module, "poll");
        JS_AddModuleExport(context, module, "stop");
    }
    return module;
}
}

extern "C" __attribute__((visibility("default"))) void custom_init_jsapis()
{
    registerCModuleLoader("frameworkProbe", load);
}
