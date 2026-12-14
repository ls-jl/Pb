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
#include "BrowserDisplayConfig.h"
#include "../../../chromium/shared/pen-drm-device.h"
#include <map>

#include <cctype>
#include <cerrno>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <dirent.h>
#include <fstream>
#include <unistd.h>
#include <sstream>

namespace browser {
namespace display {
namespace {

std::string joinPath(const std::string& base, const std::string& name)
{
    if (base.empty()) return name;
    return base[base.size() - 1] == '/' ? base + name : base + "/" + name;
}

std::string readFile(const std::string& path)
{
    std::ifstream input(path.c_str(), std::ios::in | std::ios::binary);
    if (!input.good()) return "";
    std::ostringstream stream;
    stream << input.rdbuf();
    return stream.str();
}

bool parseDrmModeLine(const std::string& line, int& width, int& height)
{
    const char* mode = std::strstr(line.c_str(), "mode: \"");
    if (!mode) return false;
    int parsedWidth = 0;
    int parsedHeight = 0;
    if (std::sscanf(mode, "mode: \"%dx%d\"", &parsedWidth, &parsedHeight) != 2
            || parsedWidth <= 0 || parsedHeight <= 0)
        return false;
    width = parsedWidth;
    height = parsedHeight;
    return true;
}

bool parseSizeLine(const std::string& line, int& width, int& height)
{
    int parsedWidth = 0;
    int parsedHeight = 0;
    char extra=0;
    if (std::sscanf(line.c_str(), "%dx%d%c", &parsedWidth, &parsedHeight,&extra) != 2
            || parsedWidth <= 0 || parsedHeight <= 0)
        return false;
    width = parsedWidth;
    height = parsedHeight;
    return true;
}

bool connected(const std::string& base)
{
    const std::string status = readFile(joinPath(base, "status"));
    return status == "connected\n" || status == "connected";
}

} // namespace

bool parseJsonIntField(const std::string& text, const std::string& key, int& value)
{
    const std::string needle = "\"" + key + "\"";
    size_t position = text.find(needle);
    if (position == std::string::npos) return false;
    position = text.find(':', position + needle.size());
    if (position == std::string::npos) return false;
    position++;
    while (position < text.size()
            && std::isspace(static_cast<unsigned char>(text[position])))
        position++;
    if (position >= text.size()) return false;
    char* end = nullptr;
    errno = 0;
    long parsed = std::strtol(text.c_str() + position, &end, 10);
    if (errno || end == text.c_str() + position) return false;
    value = static_cast<int>(parsed);
    return true;
}

std::string parseJsonStringField(const std::string& text, const std::string& key)
{
    const std::string needle = "\"" + key + "\"";
    size_t position = text.find(needle);
    if (position == std::string::npos) return "";
    position = text.find(':', position + needle.size());
    if (position == std::string::npos) return "";
    position++;
    while (position < text.size()
            && std::isspace(static_cast<unsigned char>(text[position])))
        position++;
    if (position >= text.size() || text[position] != '"') return "";
    position++;
    std::string result;
    while (position < text.size()) {
        char character = text[position++];
        if (character == '"') break;
        if (character == '\\' && position < text.size()) {
            char escaped = text[position++];
            switch (escaped) {
            case '"': result += '"'; break;
            case '\\': result += '\\'; break;
            case '/': result += '/'; break;
            case 'b': result += '\b'; break;
            case 'f': result += '\f'; break;
            case 'n': result += '\n'; break;
            case 'r': result += '\r'; break;
            case 't': result += '\t'; break;
            default: result += escaped; break;
            }
        } else
            result += character;
    }
    return result;
}

int normalizeRotationValue(int value, int fallback)
{
    value %= 360;
    if (value < 0) value += 360;
    return value == 0 || value == 90 || value == 180 || value == 270
        ? value : fallback;
}

int currentDisplayPower(const std::string& backlightRoot, bool* available)
{
    if (available) *available=false;
    DIR* directory = opendir(backlightRoot.c_str());
    if (!directory) return -1;
    std::string name;
    bool ambiguous = false;
    while (dirent* entry = readdir(directory)) {
        if (entry->d_name[0] == '.') continue;
        if (available && access(joinPath(joinPath(backlightRoot,entry->d_name),"bl_power").c_str(),F_OK)==0)
            *available=true;
        if (!name.empty()) { ambiguous = true; break; }
        name = entry->d_name;
    }
    closedir(directory);
    if (ambiguous || name.empty()) return -1;

    std::ifstream input(joinPath(joinPath(backlightRoot, name), "bl_power").c_str(),
        std::ios::in | std::ios::binary);
    char buffer[32];
    input.read(buffer, sizeof(buffer));
    const std::streamsize size = input.gcount();
    if (input.bad() || !input.eof() || size <= 0) return -1;
    size_t first = 0;
    while (first < static_cast<size_t>(size) && std::isspace(static_cast<unsigned char>(buffer[first]))) first++;
    if (first == static_cast<size_t>(size) || (buffer[first] != '0' && buffer[first] != '4')) return -1;
    const int value = buffer[first++] - '0';
    while (first < static_cast<size_t>(size) && std::isspace(static_cast<unsigned char>(buffer[first]))) first++;
    return first == static_cast<size_t>(size) ? value : -1;
}

// Match the connector's CRTC by name. Other planes, disconnected connectors
// and an HDMI mode earlier in the same debugfs file do not describe the pen.
static std::string boundMode(const std::string& statePath, const std::string& connector)
{
    std::ifstream in(statePath);
    std::map<std::string,std::string> modes;
    std::string line, section, crtc, binding;
    while (std::getline(in,line)) {
        if (!line.empty() && !std::isspace(static_cast<unsigned char>(line[0]))) {
            section.clear();
            const auto split=line.find("]: ");
            if (split==std::string::npos) continue;
            if (line.compare(0,5,"crtc[")==0) { section="crtc"; crtc=line.substr(split+3); }
            if (line.compare(0,10,"connector[")==0 && line.substr(split+3)==connector) section="connector";
        } else {
            const auto start=line.find_first_not_of(" \t");
            if (start==std::string::npos) continue;
            int w,h;
            if (section=="crtc" && line.compare(start,6,"mode: ")==0 && parseDrmModeLine(line,w,h))
                modes[crtc]=std::to_string(w)+"x"+std::to_string(h);
            if (section=="connector" && line.compare(start,5,"crtc=")==0) binding=line.substr(start+5);
        }
    }
    auto found=modes.find(binding);
    return found==modes.end()?"":found->second;
}

DrmOutput currentDrmOutput(const std::string& drmRoot, const std::string& debugRoot)
{
    DrmOutput chosen;
    DIR* directory=opendir(drmRoot.c_str());
    if (!directory) { chosen.error="drm-class-unavailable"; return chosen; }
    unsigned best=0, matches=0;
    while (dirent* entry=readdir(directory)) {
        std::string name=entry->d_name;
        auto first=name.find('-'), last=name.rfind('-');
        if (name.compare(0,4,"card") || first==std::string::npos || first<=4 || first==last ||
            !pen_drm_card_number(name.substr(4,first-4).c_str()) ||
            last+1>=name.size() || name.find_first_not_of("0123456789",last+1)!=std::string::npos) continue;
        const auto type=name.substr(first+1,last-first-1);
        const bool panel=type=="DSI" || type=="eDP" || type=="LVDS" || type=="DPI";
        if (!panel && type!="HDMI-A" && type!="HDMI-B" && type!="DP" &&
            type!="DVI-D" && type!="DVI-I" && type!="DVI-A" && type!="VGA") continue;
        const std::string base=joinPath(drmRoot,name);
        if (!connected(base)) continue;
        const auto enabled=readFile(joinPath(base,"enabled"));
        if (!enabled.empty() && enabled!="enabled" && enabled!="enabled\n") continue;
        const auto index=name.substr(4,first-4), connector=name.substr(first+1);
        std::string mode=boundMode(joinPath(joinPath(debugRoot,index),"state"),connector);
        if (enabled.empty() && mode.empty()) continue;
        if (mode.empty()) {
            // The modes attribute lists advertised modes, not the active one.
            // Without a binding only a unique advertised geometry is usable.
            std::ifstream advertised(joinPath(base,"modes"));
            std::string spec;
            while (std::getline(advertised,spec)) {
                int w,h;
                if (!parseSizeLine(spec,w,h) || (!mode.empty() && mode!=spec)) { mode.clear(); break; }
                mode=spec;
            }
        }
        const unsigned rank=panel?2:1;
        if (rank<best) continue;
        if (rank==best) { ++matches; continue; }
        best=rank; matches=1;
        chosen.device="/dev/dri/card"+index; chosen.connector=connector; chosen.mode=mode;
    }
    closedir(directory);
    if (matches!=1 || chosen.mode.empty()) {
        const char* reason=!matches?"no-active-display":matches>1?"ambiguous-display":"unknown-active-mode";
        chosen=DrmOutput(); chosen.error=reason;
    }
    return chosen;
}
std::string currentDrmModeSpec()
{
    return currentDrmOutput().mode;
}
} // namespace display
} // namespace browser
