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
    const auto mode = [&]() {
        return browser::display::currentDrmModeSpec(drmRoot, drmRoot + "/state");
    };
    assert(mode().empty());
    // Exercise both the preferred connector list and the directory fallback.
    for (const std::string name : {"card0-DSI-1", "card1-DP-2"}) {
        const std::string base = drmRoot + "/" + name;
        assert(mkdir(base.c_str(), 0700) == 0);
        put(base + "/modes", "960x266\n800x600\n");
        assert(mode().empty());  // Missing status is not connection evidence.
        for (const std::string& status : std::vector<std::string>{"disconnected\n", "unknown\n", "", "not connected\n",
                 "connected extra\n", "connected\nunknown\n", "CONNECTED\n", std::string("connected\0", 10)}) {
            put(base + "/status", status);
            assert(mode().empty());
        }
        for (const std::string status : {"connected", "connected\n"}) {
            put(base + "/status", status);
            assert(mode() == "960x266");
        }
        assert(unlink((base + "/modes").c_str()) == 0);
        assert(unlink((base + "/status").c_str()) == 0);
        assert(rmdir(base.c_str()) == 0);
    }
    put(drmRoot + "/state", "crtc[0]\n mode: \"266x960\"\n");
    assert(mode() == "266x960");
    assert(unlink((drmRoot + "/state").c_str()) == 0);
    assert(rmdir(drmRoot.c_str()) == 0);
}
