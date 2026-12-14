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
#include "BrowserRendererStatus.h"
#include "BrowserSpawn.h"
#include "../../../chromium/shared/pen-renderer-state.h"
#include "../../../chromium/shared/pen-process-stamp.h"
#include <sstream>

namespace browser {
namespace process {
namespace {
bool executableIs(uint32_t pid, const std::string& expected)
{
    char path[4097];
    const std::string link = "/proc/" + std::to_string(pid) + "/exe";
    ssize_t size = readlink(link.c_str(), path, sizeof(path));
    return size > 0 && size < static_cast<ssize_t>(sizeof(path))
        && std::string(path, static_cast<size_t>(size)) == expected;
}

bool argumentsMatch(const pen_renderer_state& state, const Identity& owner, const std::string& session)
{
    const std::string path = "/proc/" + std::to_string(state.browser_pid) + "/cmdline";
    int fd = open(path.c_str(), O_RDONLY | O_NOFOLLOW | O_CLOEXEC);
    if (fd < 0) return false;
    char buffer[4096]; std::string command; bool ok = true;
    while (command.size() <= 65536) {
        ssize_t count = read(fd, buffer, sizeof(buffer));
        if (count < 0 && errno == EINTR) continue;
        if (count < 0) { ok = false; break; }
        if (!count) break;
        command.append(buffer, static_cast<size_t>(count));
    }
    close(fd);
    if (!ok || command.empty() || command.size() > 65536 || command.back() != '\0') return false;
    const std::string expected[] = {"--pen-session=" + session, "--pen-workdir=" + owner.workdir,
        "--pen-control-generation=" + std::to_string(state.generation)};
    const std::string keys[] = {"--pen-session", "--pen-workdir", "--pen-control-generation"};
    unsigned found[3] = {};
    size_t offset = 0;
    while (offset < command.size()) {
        const std::string argument(command.c_str() + offset);
        for (unsigned i = 0; i < 3; ++i) {
            if (argument == keys[i] || argument.compare(0, keys[i].size() + 1, keys[i] + "=") == 0) {
                if (argument != expected[i] || ++found[i] != 1) return false;
            }
        }
        offset += argument.size() + 1;
    }
    return found[0] == 1 && found[1] == 1 && found[2] == 1;
}
bool producerMatches(const pen_renderer_state& state, const Identity& owner)
{
    pen::ProcessStamp browser, supervisor;
    return pen::ReadProcessStamp(state.browser_pid, browser)
        && browser.birth == state.browser_birth && browser.parent == state.supervisor_pid
        && browser.group == browser.pid && pen::ReadProcessStamp(state.supervisor_pid, supervisor)
        && supervisor.birth == state.supervisor_birth && supervisor.group == static_cast<uint32_t>(owner.processGroup)
        && executableIs(browser.pid, owner.runtimePath + "/pen_browser")
        && executableIs(supervisor.pid, owner.runtimePath + "/browser-supervisor");
}
bool sessionReady(const Identity& owner, const std::string& session)
{
    return identityMatchesRunningProcess(owner)
        && readSessionValue(owner.workdir, "browser-session") == session
        && readSessionValue(owner.workdir, "browser-ready") == session
        && readSessionValue(owner.workdir, "browser-stop.request") != session;
}
} // namespace

std::string rendererEvidenceJson(const Identity& owner, const std::string& session,
    const std::string& lifecycleState)
{
    if (lifecycleState != "ready" || session.size() != 32 ||
        session.find_first_not_of("0123456789abcdef") != std::string::npos || !sessionReady(owner, session)) return "null";
    const std::string bytes = readSessionValue(owner.workdir, "browser-renderer");
    pen_renderer_state state;
    if (!pen_renderer_decode(bytes.data(), bytes.size(), &state) ||
        std::string(state.session, sizeof(state.session)) != session ||
        state.supervisor_pid != static_cast<uint32_t>(owner.pid) || state.supervisor_birth != owner.startTime ||
        !producerMatches(state, owner) || !argumentsMatch(state, owner, session)) return "null";
    const uint64_t now = pen::RendererMonotonicUs();
    if (!now || state.observed_us > now || !producerMatches(state, owner) || !sessionReady(owner, session)) return "null";
    const uint32_t f = state.flags;
    std::ostringstream out;
    out << "{\"source\":\"browser_gpu_manager\",\"status\":\"" << pen_renderer_name(state.kind)
        << "\",\"session\":\"" << session << "\",\"generation\":" << state.generation
        << ",\"presentation_epoch\":" << state.presentation_epoch << ",\"browser_pid\":" << state.browser_pid
        << ",\"browser_birth\":\"" << state.browser_birth << "\",\"supervisor_pid\":" << state.supervisor_pid
        << ",\"supervisor_birth\":\"" << state.supervisor_birth << "\",\"sequence\":\"" << state.sequence
        << "\",\"observed_us\":\"" << state.observed_us << "\",\"age_us\":\"" << now - state.observed_us << "\""
        << ",\"presented\":true,\"essential\":" << ((f & PEN_RENDERER_ESSENTIAL) ? "true" : "false")
        << ",\"hardware\":" << ((f & PEN_RENDERER_HARDWARE) ? "true" : "false")
        << ",\"feature_known\":" << ((f & PEN_RENDERER_FEATURE_KNOWN) ? "true" : "false")
        << ",\"gpu_compositing_enabled\":" << ((f & PEN_RENDERER_COMPOSITING) ? "true" : "false")
        << ",\"context_lost\":" << ((f & PEN_RENDERER_CONTEXT_LOST) ? "true" : "false")
        << ",\"driver\":\"" << ((f & PEN_RENDERER_DRIVER_G52) ? "mali-g52" :
            (f & PEN_RENDERER_DRIVER_MALI) ? "mali" : (f & PEN_RENDERER_DRIVER_KNOWN) ? "other" : "unknown") << "\"}";
    return out.str();
}
} // namespace process
} // namespace browser
