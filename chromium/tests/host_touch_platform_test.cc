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
#include "../../jsapi/src/jsapi_browser/BrowserTouchPlatform.h"
#include <cassert>
#include <cstdio>
#include <sys/stat.h>

int main() {
    void *panel=nullptr;
    auto showing=[](const void* value){return *static_cast<const bool*>(value);};
    assert(browser::hostinput::systemPanelState(nullptr,showing)==-1);
    assert(browser::hostinput::systemPanelState(&panel,nullptr)==-1);
    assert(browser::hostinput::systemPanelState(&panel,showing)==0);
    bool visible=true;panel=&visible;
    assert(browser::hostinput::systemPanelState(&panel,showing)==1);
    visible=false;assert(browser::hostinput::systemPanelState(&panel,showing)==0);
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
    assert(platform.publishFacts(session,2,3,false,false,1,0,false,++clock,write));
    assert(!observed.grant_ns);
    auto bootstrap=platform.displayLease(7,true);
    pen_touch_lease empty{};
    assert(pen_display_accept(&bootstrap,&empty,session.c_str(),7,clock));
    assert(pen_display_granted(&bootstrap));
    assert(!pen_display_accept(&bootstrap,&empty,session.c_str(),8,clock));
    assert(!pen_display_accept(&bootstrap,&empty,old.c_str(),7,clock));
    assert(!pen_display_accept(&bootstrap,&empty,session.c_str(),7,clock+PEN_TOUCH_LEASE_NS));
    assert(!pen_display_accept(&bootstrap,&empty,session.c_str(),7,clock-1));
    assert(pen_display_generation((session+":7").c_str(),session.c_str())==7);
    for(const auto* suffix:{":0",":01",":4294967296",":-1",":1x"})
        assert(!pen_display_generation((session+suffix).c_str(),session.c_str()));
    for(int reason=0;reason<4;++reason) {
        assert(platform.publishFacts(session,2,4+reason,true,reason==0,reason==1?-1:1,
            reason==2?-1:0,reason==3,++clock,write));
        const auto display=platform.displayLease(7,true);
        assert(!pen_display_granted(&display));
    }
    char directory[]="/tmp/pb-display-lease-XXXXXX";
    assert(mkdtemp(directory));int dir=open(directory,O_RDONLY|O_DIRECTORY|O_CLOEXEC);
    int fd=openat(dir,"display-lease",O_CREAT|O_EXCL|O_WRONLY|O_CLOEXEC,0600);
    assert(fd>=0&&::write(fd,&bootstrap,sizeof(bootstrap))==(ssize_t)sizeof(bootstrap));close(fd);
    pen_display_lease read{};assert(pen_display_read(dir,&read));
    assert(!fchmodat(dir,"display-lease",0644,0));assert(!pen_display_read(dir,&read));
    assert(!unlinkat(dir,"display-lease",0));close(dir);assert(!rmdir(directory));
}
