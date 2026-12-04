// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#pragma once

#include "BrowserDisplayConfig.h"
#include "../../../chromium/shared/pen-touch-lease.h"
#include "../../../chromium/shared/pen-display-lease.h"
#include <dlfcn.h>
#include <string>

namespace browser {
namespace hostinput {

// Operates on the host looper. The browser never sees symbols or device paths.
// PenChat dev 746f1ee: use the existing Falcon SettingPanel without loading
// another Falcon instance or inferring visibility from a firmware name.
using PanelShowing = bool (*)(const void*);
inline int systemPanelState(void *const *slot,PanelShowing showing) {
    // A readable, unconstructed singleton has no window to display. Missing
    // symbols remain unknown. This runs on the owning Falcon looper.
    return slot && showing ? (*slot?int(showing(*slot)):0) : -1;
}
inline int systemPanelVisible() {
    using Showing = bool (*)(const void*);
    static void* module = dlopen("libfalcon.so", RTLD_LAZY | RTLD_NOLOAD);
    static auto panel = reinterpret_cast<void**>(
        dlsym(module ? module : RTLD_DEFAULT, "_ZN6falcon14_setting_panelE"));
    static auto showing = reinterpret_cast<Showing>(
        dlsym(module ? module : RTLD_DEFAULT, "_ZNK7greenui7NWindow9isShowingEv"));
    return systemPanelState(panel,showing);
}

class TouchPlatform {
public:
    bool accepts(uint32_t page, uint32_t sequence) const {
        return pen_touch_newer(&lease_, page, sequence);
    }

    template<class Write>
    bool publish(const std::string& session, uint32_t page, uint32_t sequence, bool visible,
                 bool ime, int focus, uint64_t now, Write write) {
        return publishObserved(session,page,sequence,visible,ime,focus,systemPanelVisible(),now,write);
    }

    template<class Write>
    bool publishObserved(const std::string& session,uint32_t page,uint32_t sequence,bool visible,
                         bool ime,int focus,int panel,uint64_t now,Write write) {
        if (!accepts(page, sequence)) return false;
        bool available = false;
        const auto power = display::currentDisplayPower("/sys/class/backlight", &available);
        powerAvailable_ |= available;
        return publishFacts(session, page, sequence, visible, ime, focus, panel,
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
        ime_=ime;focus_=focus;panel_=panel;blocked_=blocked;
        if (write(lease_)) return true;
        // The publisher must remove the failed lease. Don't reuse its previous
        // grant timestamp and accidentally admit DOWNs from the revoked span.
        lease_.grant_ns = 0;
        return false;
    }

    unsigned reason() const { return lease_.reason; }
    uint64_t sceneEpoch() const { return sceneEpoch_; }
    pen_display_lease displayLease(uint32_t generation,bool visible) const {
        pen_display_lease result{};
        result.focus=lease_;result.generation=generation;
        result.focus.reason=pen_focus_reason_for(visible,ime_,focus_,panel_,blocked_);
        result.focus.grant_ns=result.focus.reason==PEN_FOCUS_CLEAR?lease_.observed_ns:0;
        return result;
    }

private:
    pen_touch_lease lease_{};
    uint64_t sceneEpoch_ = 0;
    bool sceneVisible_ = false;
    bool powerAvailable_ = false;
    bool ime_=false,blocked_=true;
    int focus_=-1,panel_=-1;
};
}  // namespace hostinput
}  // namespace browser
