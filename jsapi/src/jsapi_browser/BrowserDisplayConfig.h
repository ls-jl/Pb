#pragma once

#include <string>

namespace browser {
namespace display {

bool parseJsonIntField(const std::string& text, const std::string& key, int& value);
std::string parseJsonStringField(const std::string& text, const std::string& key);
int normalizeRotationValue(int value, int fallback);
std::string currentDrmModeSpec();
// -1 means unavailable or ambiguous; only a single readable backlight is used.
int currentDisplayPower(const std::string& backlightRoot = "/sys/class/backlight");

} // namespace display
} // namespace browser
