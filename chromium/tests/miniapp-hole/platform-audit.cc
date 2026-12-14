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
// Diagnostic observer of the SDK lifecycle API, without hooks or input grabs.
#include "JQuickContext.h"
#include "jsmodules/JSCModuleExtension.h"
#include "jquick_config.h"
#include "pin-mapping.h"
#include "session-directory.h"
#include <deque>
#include <mutex>
#include <string>

namespace {
struct Event { int state; std::string app; };
std::mutex lock;
std::deque<Event> events;
JSContext* owner = nullptr;
bool mapping_retained = false;
std::string session_directory;

bool visible_locked(bool visible)
{
    return penprobe::write_visible(session_directory, visible);
}

std::string read_session()
{
    return penprobe::read_session_file("/run/pen-chromium-hole-session", "/userdisk/pen-cooperative-");
}

void lifecycle(JQuick::LifecycleState state, const std::string& app)
{
    std::lock_guard<std::mutex> guard(lock);
    if (!owner) return;
    if (events.size() == 64) events.pop_front();
    events.push_back({static_cast<int>(state), app});
}

JSValue begin(JSContext* ctx, JSValueConst, int, JSValueConst*)
{
    if (JQuick::getAppid(ctx) != "8001779591038451")
        return JS_ThrowInternalError(ctx, "Diagnostic broker belongs to the hole probe");
    {
        std::lock_guard<std::mutex> guard(lock);
        if (owner && owner != ctx) return JS_ThrowInternalError(ctx, "Lifecycle audit already owned");
        if (owner == ctx) return JS_UNDEFINED;
        owner = ctx;
        events.clear();
        session_directory = read_session();
    }
    JQuick::registerAppLifecycle(lifecycle);
    return JS_UNDEFINED;
}

JSValue setVisible(JSContext* ctx, JSValueConst, int argc, JSValueConst* argv)
{
    std::lock_guard<std::mutex> guard(lock);
    if (owner != ctx) return JS_FALSE;
    return JS_NewBool(ctx, visible_locked(argc > 0 && JS_ToBool(ctx, argv[0]) == 1));
}

JSValue workdir(JSContext* ctx, JSValueConst, int, JSValueConst*)
{
    std::lock_guard<std::mutex> guard(lock);
    return JS_NewString(ctx, owner == ctx ? session_directory.c_str() : "");
}

JSValue poll(JSContext* ctx, JSValueConst, int, JSValueConst*)
{
    std::deque<Event> pending;
    {
        std::lock_guard<std::mutex> guard(lock);
        if (owner != ctx) return JS_NewArray(ctx);
        pending.swap(events);
    }
    JSValue array = JS_NewArray(ctx);
    unsigned index = 0;
    for (const auto& event : pending) {
        JSValue item = JS_NewObject(ctx);
        JS_SetPropertyStr(ctx, item, "state", JS_NewInt32(ctx, event.state));
        JS_SetPropertyStr(ctx, item, "app", JS_NewString(ctx, event.app.c_str()));
        JS_SetPropertyUint32(ctx, array, index++, item);
    }
    return array;
}

JSValue end(JSContext* ctx, JSValueConst, int, JSValueConst*)
{
    {
        std::lock_guard<std::mutex> guard(lock);
        if (owner != ctx) return JS_UNDEFINED;
        visible_locked(false);
        session_directory.clear();
        owner = nullptr;
        events.clear();
    }
    JQuick::unregisterAppLifecycle(lifecycle);
    return JS_UNDEFINED;
}

int init(JSContext* ctx, JSModuleDef* module)
{
    JS_SetModuleExport(ctx, module, "begin", JS_NewCFunction(ctx, begin, "begin", 0));
    JS_SetModuleExport(ctx, module, "poll", JS_NewCFunction(ctx, poll, "poll", 0));
    JS_SetModuleExport(ctx, module, "end", JS_NewCFunction(ctx, end, "end", 0));
    JS_SetModuleExport(ctx, module, "setVisible", JS_NewCFunction(ctx, setVisible, "setVisible", 1));
    JS_SetModuleExport(ctx, module, "workdir", JS_NewCFunction(ctx, workdir, "workdir", 0));
    return 0;
}

JSModuleDef* load(JSContext* ctx, const char* name)
{
    JSModuleDef* module = JS_NewCModule(ctx, name, init);
    if (!module) return nullptr;
    for (const char* export_name : {"begin", "poll", "end", "setVisible", "workdir"}) JS_AddModuleExport(ctx, module, export_name);
    return module;
}
}

extern "C" JQUICK_EXPORT void custom_init_jsapis()
{
    mapping_retained = pin_mapping(reinterpret_cast<void*>(&custom_init_jsapis));
    registerCModuleLoader("pen_platform", load);
}

extern "C" JQUICK_EXPORT int jsapi_check_unload()
{
    // NODELETE preserves callback code after SDK dlclose, without retry logging.
    return mapping_retained ? 1 : 0;
}
