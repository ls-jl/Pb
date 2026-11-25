// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#pragma once

#include "BrowserDisplayConfig.h"
#include "../../../chromium/shared/pen-touch-lease.h"
#include <dlfcn.h>
#include <string>

namespace browser {
namespace hostinput {

// Operates on the host looper. The browser never sees symbols or device paths.
// PenChat dev 746f1ee: use the existing Falcon SettingPanel without loading
// another Falcon instance or inferring visibility from a firmware name.
inline int systemPanelVisible() {
    using Showing = bool (*)(const void*);
    static void* module = dlopen("libfalcon.so", RTLD_LAZY | RTLD_NOLOAD);
    static auto panel = reinterpret_cast<void**>(
        dlsym(module ? module : RTLD_DEFAULT, "_ZN6falcon14_setting_panelE"));
    static auto showing = reinterpret_cast<Showing>(
        dlsym(module ? module : RTLD_DEFAULT, "_ZNK7greenui7NWindow9isShowingEv"));
    return panel && *panel && showing ? int(showing(*panel)) : -1;
}

class TouchPlatform {
public:
    bool accepts(uint32_t page, uint32_t sequence) const {
        return pen_touch_newer(&lease_, page, sequence);
    }

    template<class Write>
    bool publish(const std::string& session, uint32_t page, uint32_t sequence, bool visible,
                 bool ime, int focus, uint64_t now, Write write) {
        if (!accepts(page, sequence)) return false;
        bool available = false;
        const auto power = display::currentDisplayPower("/sys/class/backlight", &available);
        powerAvailable_ |= available;
        return publishFacts(session, page, sequence, visible, ime, focus, systemPanelVisible(),
                            powerAvailable_ && power != 0, now, write);
    }

    template<class Write>
    bool publishFacts(const std::string& session, uint32_t page, uint32_t sequence, bool visible,
                      bool ime, int focus, int panel, bool blocked, uint64_t now, Write write) {
        if (lease_.sequence && (session.size() != sizeof(lease_.session) ||
                session.compare(0, session.size(), lease_.session, sizeof(lease_.session))))
            return false;
        auto next = lease_;
        const auto reason = pen_focus_reason_for(visible, ime, focus, panel, blocked);
        if (!pen_touch_issue(&next, session.c_str(), page, sequence, reason, now)) return false;
        // Reject callbacks from prior visibility/page epochs without using
        // touch authority for the independently observed capture scene.
        if (page != lease_.page || visible != sceneVisible_) ++sceneEpoch_;
        sceneVisible_ = visible;
        lease_ = next;
        if (write(lease_)) return true;
        // The publisher must remove the failed lease. Don't reuse its previous
        // grant timestamp and accidentally admit DOWNs from the revoked span.
        lease_.grant_ns = 0;
        return false;
    }

    unsigned reason() const { return lease_.reason; }
    uint64_t sceneEpoch() const { return sceneEpoch_; }

private:
    pen_touch_lease lease_{};
    uint64_t sceneEpoch_ = 0;
    bool sceneVisible_ = false;
    bool powerAvailable_ = false;
};
}  // namespace hostinput
}  // namespace browser
