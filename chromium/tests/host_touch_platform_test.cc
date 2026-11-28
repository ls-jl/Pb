// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#include "../../jsapi/src/jsapi_browser/BrowserTouchPlatform.h"
#include <cassert>

int main() {
    browser::hostinput::TouchPlatform platform;
    const std::string session(32, 'a'), old(32, 'b');
    pen_touch_lease observed{};
    auto write = [&](const pen_touch_lease& value) { observed = value; return true; };
    uint64_t clock = 1000000000;
    assert(platform.publishFacts(session, 1, 1, true, false, 1, -1, false, clock, write));
    assert(observed.reason == PEN_FOCUS_PANEL_UNKNOWN && observed.grant_ns == clock);
    const auto first = observed;
    const auto epoch = platform.sceneEpoch();
    assert(!platform.publishFacts(old, 2, 1, true, false, 1, 0, false, ++clock, write));
    assert(!platform.publishFacts(session, 1, 1, true, false, 1, 0, false, ++clock, write));
    assert(platform.publishFacts(session, 1, 2, true, true, 1, 0, false, ++clock, write));
    assert(observed.reason == PEN_FOCUS_IME && !observed.grant_ns);
    assert(platform.publishFacts(session, 1, 3, false, true, 1, 0, false, ++clock, write));
    assert(platform.sceneEpoch() != epoch);
    assert(!platform.publishFacts(session, 1, 4, true, false, 1, 0, false, ++clock,
                                  [](const pen_touch_lease&) { return false; }));
    assert(platform.publishFacts(session, 1, 5, true, false, 1, 0, false, ++clock, write));
    assert(observed.grant_ns == clock && observed.grant_ns > first.grant_ns);
    assert(platform.publishFacts(session, 2, 1, true, false, 1, 1, false, ++clock, write));
    assert(observed.reason == PEN_FOCUS_PANEL && !observed.grant_ns);
    assert(!platform.publishFacts(session, 1, 99, true, false, 1, 0, false, ++clock, write));
    assert(platform.publishFacts(session, 2, 2, true, false, -1, 0, false, ++clock, write));
    assert(observed.reason == PEN_FOCUS_UNKNOWN && !observed.grant_ns);
    assert(!pen_touch_fresh(observed.observed_ns, observed.observed_ns + PEN_TOUCH_LEASE_NS));
}
