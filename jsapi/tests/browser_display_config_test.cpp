#include "BrowserDisplayConfig.h"

#include <cassert>
#include <cstdlib>
#include <fstream>
#include <initializer_list>
#include <string>
#include <sys/stat.h>
#include <unistd.h>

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
}
