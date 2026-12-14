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

int main()
{
    using browser::hostinput::Observer;
    using browser::hostinput::Facts;
    uint64_t now = 1000;
    unsigned reads = 0, posts = 0;
    bool reject = false, postThrow = false, readThrow = false;
    std::vector<std::function<void()>> jobs;
    Facts facts;
    facts.supported = facts.complete = facts.foreground = facts.keyboard = true;
    facts.focusRendered = true;
    facts.focusType = "unknown-focus";
    facts.windowTypes = "unknown-page,unknown-overlay";
    auto post = [&](std::function<void()> job) {
        ++posts;
        if (postThrow) throw std::runtime_error("post failure");
        if (reject) return false;
        jobs.push_back(job); return true;
    };
    auto read = [&](const std::string& app) {
        assert(app == "app"); ++reads;
        if (readThrow) throw std::runtime_error("read failure");
        return facts;
    };
    const std::string a(32, 'a'), b(32, 'b');
    auto has = [](const std::string& json, const char* token) { return json.find(token) != std::string::npos; };
    auto status = [](const std::string& json, const char* expected) {
        return json.find(std::string("\"status\":\"") + expected + '"') != std::string::npos;
    };
    Observer observer(post, read, [&] { return now; });
    assert(status(observer.poll(a, "one", "app"), "pending"));
    assert(status(observer.poll(a, "one", "app"), "pending") && jobs.size() == 1);
    jobs[0](); jobs.clear();
    auto value = observer.poll(a, "one", "app");
    assert(has(value, "\"status\":\"ready\"") && has(value, "\"keyboard\":true") && reads == 1);
    auto snapshot = observer.sample(a, "one", "app");
    assert(snapshot.fresh && snapshot.facts.focusRendered);
    assert(snapshot.facts.focusType == facts.focusType && snapshot.facts.windowTypes == facts.windowTypes);
    assert(!has(value, "unknown-focus") && !has(value, "unknown-overlay"));
    assert(status(observer.poll("invalid", "one", "app"), "invalid"));
    assert(status(observer.poll(a, "bad\"id", "app"), "invalid"));
    assert(status(observer.poll(a, "one", "app"), "ready") && jobs.empty());
    now += 100;
    observer.poll(a, "one", "app");
    assert(jobs.size() == 1);
    observer.cancelSession(b);
    jobs[0](); jobs.clear();
    assert(status(observer.poll(a, "one", "app"), "ready"));

    now += 100;
    observer.poll(a, "one", "app");
    observer.poll(b, "two", "app");
    assert(jobs.size() == 2);
    unsigned before = reads;
    jobs[0]();
    assert(reads == before); // superseded source is never read
    jobs[1](); jobs.clear();
    value = observer.poll(b, "two", "app");
    assert(has(value, b.c_str()) && status(value, "ready"));

    now += 501;
    assert(status(observer.poll(b, "two", "app"), "pending"));
    observer.cancelSession(b);
    before = reads;
    jobs[0](); jobs.clear();
    assert(reads == before);
    reject = true;
    for (int i = 0; i < 10; ++i) assert(status(observer.poll(b, "rejected", "app"), "pending"));
    assert(jobs.empty());
    reject = false; postThrow = true;
    assert(status(observer.poll(b, "throws", "app"), "pending"));
    postThrow = false; readThrow = true;
    observer.poll(b, "throws", "app");
    jobs[0](); jobs.clear();
    assert(status(observer.poll(b, "throws", "app"), "pending"));
    jobs[0](); jobs.clear();
    readThrow = false;

    facts.supported = false;
    observer.poll(a, "unsupported", "app"); jobs[0](); jobs.clear();
    assert(status(observer.poll(a, "unsupported", "app"), "unsupported"));
    facts.supported = true; facts.complete = false;
    observer.poll(a, "partial", "app"); jobs[0](); jobs.clear();
    assert(status(observer.poll(a, "partial", "app"), "uncertain"));
    {
        Observer temporary(post, read, [&] { return now; });
        temporary.poll(a, "destroyed", "app");
    }
    before = reads;
    jobs[0](); jobs.clear();
    assert(reads == before);
    assert(posts > reads);
    // A blocked UI queue may retain cancelled Entry objects, but must not
    // retain the subscriber's page/looper until that queue eventually drains.
    for (int phase = 0; phase < 3; ++phase) {
        std::vector<std::function<void()>> delayed;
        Observer retained([&](std::function<void()> job) { delayed.push_back(job); return true; },
                          read, [&] { return now; });
        auto owner = std::make_shared<int>(1);
        std::weak_ptr<int> weak = owner;
        retained.sample(a, "retained", "app", [owner](const browser::hostinput::Observation&) {},
            [owner, &delayed](std::function<void()> job) { delayed.push_back(job); return true; });
        owner.reset();
        if (phase == 1) {
            auto job = std::move(delayed.front()); delayed.clear(); job();
        }
        if (phase == 2) retained.sample(b, "replacement", "app");
        else retained.cancelSession(a);
        assert(weak.expired());
        before = reads;
        // Only the replacement may read. All old replies remain no-ops.
        for (auto& job : delayed) job();
        assert(reads == before + (phase == 2 ? 1 : 0));
    }
    std::cout << "Host input observer: bounded posts, replacement, teardown, rejection, unknown ABI and stale snapshots passed\n";
}
