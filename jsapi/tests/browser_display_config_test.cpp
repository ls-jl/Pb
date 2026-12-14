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

#include <cassert>
#include <cstdlib>
#include <fstream>
#include <initializer_list>
#include <string>
#include <sys/stat.h>
#include <unistd.h>
#include <vector>

int main()
{
    using browser::display::normalizeRotationValue;
    assert(normalizeRotationValue(-90, -1) == 270);
    assert(normalizeRotationValue(360, -1) == 0);
    assert(normalizeRotationValue(-1, -1) == -1);
    assert(normalizeRotationValue(45, -1) == -1);
    char pattern[] = "/tmp/browser-display-power-XXXXXX";
    const char* directory = mkdtemp(pattern);
    assert(directory);
    const std::string root(directory);
    const std::string device = root + "/backlight";
    const std::string power = device + "/bl_power";
    const auto read = [&]() { return browser::display::currentDisplayPower(root); };
    const auto write = [&](const std::string& value) {
        std::ofstream file(power.c_str(), std::ios::binary | std::ios::trunc);
        file.write(value.data(), value.size());
        assert(file.good());
    };
    assert(browser::display::currentDisplayPower(root + "/missing") == -1);
    assert(read() == -1);
    assert(mkdir(device.c_str(), 0700) == 0);
    assert(read() == -1);
    for (const std::string& value : std::initializer_list<std::string>{"", "1", "2", "3", "5", "40", "0x0", "4 trailing",
             std::string(32, '4'), std::string("4\0", 2)}) {
        write(value);
        assert(read() == -1);
    }
    for (int value : {0, 4}) {
        write(" \t" + std::to_string(value) + "\r\n");
        assert(read() == value);
    }
    assert(mkdir((root + "/second").c_str(), 0700) == 0);
    assert(read() == -1);
    assert(rmdir((root + "/second").c_str()) == 0);
    // sysfs class entries are symlinks, not directories owned by the caller.
    assert(rename(device.c_str(), (root + "/.target").c_str()) == 0);
    assert(symlink(".target", device.c_str()) == 0);
    assert(read() == 4);
    assert(unlink(device.c_str()) == 0);
    assert(unlink((root + "/.target/bl_power").c_str()) == 0);
    assert(rmdir((root + "/.target").c_str()) == 0);
    assert(rmdir(root.c_str()) == 0);

    char drmPattern[] = "/tmp/browser-drm-mode-XXXXXX";
    const char* drmDirectory = mkdtemp(drmPattern);
    assert(drmDirectory);
    const std::string drmRoot(drmDirectory);
    const auto put = [](const std::string& path, const std::string& contents) {
        std::ofstream stream(path, std::ios::binary);
        stream << contents;
        assert(stream.good());
    };
    const auto probe=[&]{return browser::display::currentDrmOutput(drmRoot,drmRoot);};
    const auto connector=[&](const std::string& name,const std::string& status,const std::string& enabled){
        std::string p=drmRoot+"/"+name;
        assert(mkdir(p.c_str(),0700)==0);
        put(p+"/status",status);put(p+"/enabled",enabled);put(p+"/modes","568x1210\n");
    };
    auto remove=[&](const std::string& name){
        std::string p=drmRoot+"/"+name;
        for(auto field:{"/status","/enabled","/modes"})assert(!unlink((p+field).c_str()));
        assert(!rmdir(p.c_str()));
    };
    assert(probe().error=="no-active-display");
    connector("card0-Writeback-1","connected\n","enabled\n");
    connector("card64-DSI-1","connected\n","enabled\n");
    connector("card02-eDP-1","connected\n","enabled\n");
    assert(probe().device.empty());
    connector("card1-HDMI-A-1","connected","enabled");
    assert(probe().device=="/dev/dri/card1");
    connector("card2-DSI-2","disconnected\n","enabled\n");
    assert(probe().device=="/dev/dri/card1");
    put(drmRoot+"/card2-DSI-2/status","connected\n");
    assert(probe().device=="/dev/dri/card2" && probe().mode=="568x1210");
    put(drmRoot+"/card2-DSI-2/modes","936x280\n280x936\n");
    assert(probe().error=="unknown-active-mode");
    assert(!mkdir((drmRoot+"/2").c_str(),0700));
    put(drmRoot+"/2/state","crtc[6]: unused\n mode: \"800x600\"\ncrtc[7]: panel\n mode: \"280x936\"\n"
        "connector[8]: DSI-2\n crtc=panel\nconnector[9]: HDMI-A-2\n crtc=unused\n");
    assert(probe().mode=="280x936" && probe().connector=="DSI-2");
    connector("card3-eDP-1","connected\n","enabled\n");
    assert(probe().error=="ambiguous-display");
    put(drmRoot+"/card3-eDP-1/enabled","disabled\n");
    assert(probe().device=="/dev/dri/card2");
    put(drmRoot+"/card2-DSI-2/status",std::string("connected\0",10));
    assert(probe().device=="/dev/dri/card1");
    for(auto name:{"card0-Writeback-1","card64-DSI-1","card02-eDP-1","card1-HDMI-A-1","card2-DSI-2","card3-eDP-1"})
        remove(name);
    assert(!unlink((drmRoot+"/2/state").c_str()) && !rmdir((drmRoot+"/2").c_str()));
    assert(rmdir(drmRoot.c_str()) == 0);
}
