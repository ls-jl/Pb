// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#include "BrowserSessionPolicy.h"
#include <cassert>
#include <initializer_list>
#include <limits>

int main()
{
    int timeout = -1;
    assert(pen::ResolveSessionTimeout(false, false, 0, timeout) && timeout == 0);
    assert(pen::ResolveSessionTimeout(true, false, 0, timeout) && timeout == 600);
    for (bool instrumented : {false, true}) {
        assert(pen::ResolveSessionTimeout(instrumented, true, 0, timeout) && timeout == 0);
        assert(!pen::ResolveSessionTimeout(instrumented, true, -1, timeout));
        assert(!pen::ResolveSessionTimeout(instrumented, true, 15.5, timeout));
        assert(!pen::ResolveSessionTimeout(instrumented, true, std::numeric_limits<double>::quiet_NaN(), timeout));
        assert(!pen::ResolveSessionTimeout(instrumented, true, std::numeric_limits<double>::infinity(), timeout));
    }
    for (int value : {15, 600, 3600}) {
        assert(pen::ResolveSessionTimeout(true, true, value, timeout) && timeout == value);
        assert(!pen::ResolveSessionTimeout(false, true, value, timeout));
    }
    assert(pen::ParseSessionTimeout(nullptr, timeout) && timeout == 0);
    assert(pen::ParseSessionTimeout("0", timeout) && timeout == 0);
    assert(pen::ParseSessionTimeout("3600", timeout) && timeout == 3600);
    for (const char* invalid : {"", "-1", "14", "3601", "15.5", " 15", "15 ", "+15", "999999999999999999999999999999"})
        assert(!pen::ParseSessionTimeout(invalid, timeout));
    const auto began = pen::BrowserSessionLifetime::Clock::now();
    const pen::BrowserSessionLifetime normal(0, began), diagnostic(600, began);
    assert(!normal.expired(began + std::chrono::hours(48)));
    assert(!diagnostic.expired(began + std::chrono::seconds(599)));
    assert(diagnostic.expired(began + std::chrono::seconds(600)));
    assert(diagnostic.expired(began + std::chrono::seconds(900)));
}
