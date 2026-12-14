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
#pragma once

#include <chrono>
#include <cmath>

namespace pen {

inline const char* SessionPolicyMarker() { return "lifetime-v1\n"; }

inline bool ValidSessionTimeout(double value)
{
    return std::isfinite(value) && std::floor(value) == value
        && (value == 0 || (value >= 15 && value <= 3600));
}

inline bool ResolveSessionTimeout(bool instrumented, bool supplied, double value, int& seconds)
{
    if (!supplied) {
        seconds = instrumented ? 600 : 0;
        return true;
    }
    if (!ValidSessionTimeout(value) || (!instrumented && value != 0))
        return false;
    seconds = static_cast<int>(value);
    return true;
}

inline bool ParseSessionTimeout(const char* raw, int& seconds)
{
    seconds = 0;
    if (!raw)
        return true;
    if (!*raw)
        return false;
    for (const char* p = raw; *p; ++p) {
        if (*p < '0' || *p > '9' || seconds > 3600)
            return false;
        seconds = seconds * 10 + (*p - '0');
    }
    return ValidSessionTimeout(seconds);
}

class BrowserSessionLifetime {
public:
    using Clock = std::chrono::steady_clock;
    BrowserSessionLifetime(int seconds, Clock::time_point began)
        : enabled_(seconds > 0)
        , deadline_(began + std::chrono::seconds(seconds))
    {
    }
    bool expired(Clock::time_point now) const { return enabled_ && now >= deadline_; }

private:
    bool enabled_;
    Clock::time_point deadline_;
};

} // namespace pen
