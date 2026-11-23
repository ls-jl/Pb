#pragma once

#include <string>

namespace browser {
namespace display {

bool parseJsonIntField(const std::string& text, const std::string& key, int& value);
std::string parseJsonStringField(const std::string& text, const std::string& key);
int normalizeRotationValue(int value, int fallback);
struct DrmOutput {
    std::string device, connector, mode, error;
};
DrmOutput currentDrmOutput(const std::string& drmRoot = "/sys/class/drm",
    const std::string& debugRoot = "/sys/kernel/debug/dri");
std::string currentDrmModeSpec();
// -1 means unavailable or ambiguous; only a single readable backlight is used.
int currentDisplayPower(const std::string& backlightRoot = "/sys/class/backlight", bool* available = nullptr);

} // namespace display
} // namespace browser
