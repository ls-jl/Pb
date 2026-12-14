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
#include "BrowserHostInputState.h"
#include <cassert>
#include <iostream>
#include <stdexcept>
#include <vector>
using browser::hostinput::Observer;
using browser::hostinput::Facts;
using browser::hostinput::Observation;

struct Fixture {
    uint64_t now = 1000;
    unsigned reads = 0;
    bool reject = false, throwPost = false, throwRead = false;
    Facts facts;
    std::vector<std::function<void()>> ui, replies;
    Observer observer;
    Fixture() : observer([this](std::function<void()> task) { ui.push_back(task); return true; },
        [this](const std::string&) {
            ++reads;
            if (throwRead) throw std::runtime_error("read");
            return facts;
        }, [this] { return now; }) {
        facts.supported = facts.complete = facts.foreground = true;
    }
    Observer::Post post() {
        return [this](std::function<void()> task) {
            if (throwPost) throw std::runtime_error("post");
            if (reject) return false;
            replies.push_back(task); return true;
        };
    }
    Observation sample(Observer::Complete complete, const std::string& session = std::string(32, 'a')) {
        return observer.sample(session, "host-scene", "app", complete, post());
    }
    void read() { assert(ui.size() == 1); auto task = ui.front(); ui.clear(); task(); }
    void deliver() { assert(replies.size() == 1); auto task = replies.front(); replies.clear(); task(); }
};

int main() {
    const std::string session(32, 'a');
    // Legacy sample/publish has a whole heartbeat of avoidable age, even when
    // the native UI read completes promptly. Exercise the actual legacy API.
    Fixture legacy;
    auto published = legacy.observer.sample(session, "host-scene", "app");
    legacy.now = 1010; legacy.read();
    legacy.now = 1200; published = legacy.observer.sample(session, "host-scene", "app");
    assert(published.observed == 1010);
    legacy.now = 1210; legacy.read();
    legacy.now = 1511;
    assert(legacy.now - published.observed > 500);
    assert(legacy.observer.sample(session, "host-scene", "app").observed == 1210);

    {
        Fixture f; std::vector<Observation> seen;
        auto notify = [&](const Observation& value) { seen.push_back(value); };
        f.sample(notify); f.now = 1010; f.read(); f.now = 1015; f.deliver();
        // Caller cadence is measured from request, not completion. A 10ms UI
        // delay must not make the next 100ms heartbeat skip its read.
        f.now = 1100; f.sample(notify);
        assert(f.ui.size() == 1 && f.replies.empty());
        for (int i = 0; i < 20; ++i) f.sample(notify);
        assert(f.ui.size() == 1); // Caller bursts still have one UI read in flight.
        f.now = 1110; f.read(); f.now = 1115; f.deliver();
        assert(seen.back().observed == 1110 && seen.back().fresh);
        f.now = 1200; f.sample(notify); f.now = 1210; f.read();
        f.now = 1711; f.deliver();
        assert(!seen.back().fresh && seen.back().observed == 1210);
    }

    {
        Fixture f; std::vector<Observation> seen;
        auto notify = [&](const Observation& value) { seen.push_back(value); };
        f.sample(notify); f.now = 1010; f.read();
        assert(seen.empty() && f.replies.size() == 1);
        f.now = 1015; f.deliver();
        assert(seen.size() == 1 && seen.back().observed == 1010 && seen.back().fresh);
        f.now = 1200; f.sample(notify); f.now = 1210; f.read();
        // A delayed JS timer need not delay the already posted native reply.
        f.now = 1509; f.deliver();
        assert(seen.back().observed == 1210 && seen.back().fresh);
        f.now = 1511; assert(f.now - seen.back().observed == 301);
    }
    {
        Fixture f; unsigned old = 0, blocked = 0;
        f.sample([&](const Observation&) { ++old; }); f.read();
        f.now += 100;
        f.sample([&](const Observation&) { ++blocked; });
        assert(f.ui.empty() && f.replies.size() == 1);
        f.deliver(); assert(!old && blocked == 1); // Latest visibility/config listener.
    }
    {
        Fixture f; std::vector<Observation> seen;
        auto notify = [&](const Observation& value) { seen.push_back(value); };
        f.sample(notify); f.read();
        f.now += 501;
        for (int i = 0; i < 20; ++i) f.sample(notify);
        assert(f.ui.empty() && f.replies.size() == 1 && f.reads == 1);
        f.deliver(); assert(seen.size() == 1 && !seen.back().fresh && seen.back().observed == 1000);
        f.sample(notify); assert(f.ui.size() == 1); // No queue growth while reply is pending.
    }
    {
        Fixture f; unsigned calls = 0;
        f.sample([&](const Observation&) { ++calls; }); f.read();
        f.observer.cancelSession(session); f.deliver(); assert(!calls);
        f.sample([&](const Observation&) { ++calls; }); f.read();
        f.sample([&](const Observation&) { calls += 10; }, std::string(32, 'b'));
        f.deliver(); assert(!calls); // Replaced session cannot publish an old clear state.
        f.read(); f.deliver(); assert(calls == 10);
    }
    for (int failure = 0; failure < 2; ++failure) {
        Fixture f; unsigned calls = 0;
        f.reject = failure == 0; f.throwPost = failure == 1;
        auto notify = [&](const Observation&) { ++calls; };
        f.sample(notify); f.read(); assert(f.replies.empty() && !calls);
        f.reject = f.throwPost = false; f.now += 100;
        f.sample(notify); f.read(); f.deliver(); assert(calls == 1);
    }
    {
        Fixture f; bool fresh = true;
        f.throwRead = true;
        f.sample([&](const Observation& value) { fresh = value.fresh; }); f.read(); f.deliver();
        assert(!fresh); // No synthetic successful timestamp on failed scene read.
        f.throwRead = false;
        f.sample([](const Observation&) { throw std::runtime_error("publication"); }); f.read(); f.deliver();
        f.now += 100;
        f.sample([&](const Observation& value) { fresh = value.fresh; }); f.read(); f.deliver(); assert(fresh);
    }
    {
        Fixture f; bool fresh = true;
        f.sample([&](const Observation& value) { fresh = value.fresh; }); f.read();
        f.now = 999; f.deliver(); assert(!fresh); // Clock regression does not extend authority.
    }
    std::cout << "Host scene delivery: legacy heartbeat lag reproduced; bounded caller-looper reply, original timestamps, latest visibility, cancellation and failures passed\n";
}
