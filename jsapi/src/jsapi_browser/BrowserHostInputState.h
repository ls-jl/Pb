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

#include <atomic>
#include <cstdint>
#include <functional>
#include <memory>
#include <mutex>
#include <sstream>
#include <string>
#include <utility>

namespace browser {
namespace hostinput {

struct Facts {
    bool supported = false;
    bool complete = false;
    bool foreground = false;
    bool foregroundKnown = false;
    bool keyboard = false;
    bool controlCenter = false;
    int width = 0, height = 0;
    bool hint = false;
    bool gesturesVerified = false;
    bool leftBackDisabled = false;
    int hintX = 0, hintY = 0, hintWidth = 0, hintHeight = 0;
    unsigned pages = 0;
    int gestureWidth = 0, gestureHeight = 0;
    // Read-only scene diagnostics, never substitutes for admission predicates.
    bool focusRendered = false;
    std::string focusType, windowTypes;
    std::string reason;
};

struct Observation { Facts facts; uint64_t observed = 0; bool fresh = false; };

// Owns no JSContext or browser object. A queued read keeps only its private
// entry alive; cancelling/replacing the observer cannot publish into a new one.
class Observer {
public:
    using Post = std::function<bool(std::function<void()>)>;
    using Read = std::function<Facts(const std::string&)>;
    using Clock = std::function<uint64_t()>;
    using Complete = std::function<void(const Observation&)>;
    Observer(Post post, Read read, Clock clock) : post_(post), read_(read), clock_(clock) {}
    ~Observer() { cancel(); }

    Observation sample(const std::string& session, const std::string& id, const std::string& app,
                       Complete complete = {}, Post reply = {})
    {
        if (session.size() != 32 || session.find_first_not_of("0123456789abcdef") != std::string::npos ||
            id.empty() || id.size() > 128 || id.find_first_not_of("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-") != std::string::npos)
            return {};
        std::shared_ptr<Entry> entry;
        std::shared_ptr<Entry> replaced;
        {
            std::lock_guard<std::mutex> lock(mutex_);
            if (!entry_ || entry_->session != session || entry_->id != id || entry_->app != app) {
                auto next = std::make_shared<Entry>(session, id, app);
                replaced = std::move(entry_);
                if (replaced) replaced->cancelled = true;
                entry_ = std::move(next);
            }
            entry = entry_;
        }
        releaseSubscribers(replaced);
        bool post = false;
        Facts facts;
        bool completed;
        uint64_t observed, now = clock_();
        {
            std::lock_guard<std::mutex> lock(entry->mutex);
            if (entry->cancelled.load()) return {};
            if (complete && reply) {
                entry->notify = std::move(complete);
                entry->reply = std::move(reply);
            }
            facts = entry->facts;
            completed = entry->completed;
            observed = entry->observed;
            // Callback subscribers already pace their requests. Throttling
            // again from UI completion skips the next 100ms caller tick when
            // the UI read finishes even slightly late. Poll-only clients keep
            // their cache interval; both paths retain one read/reply in flight.
            const bool subscribed = entry->notify && entry->reply;
            if (!entry->pending && !entry->notifying &&
                (subscribed || !completed || !observed || now < observed || now - observed >= 100)) {
                entry->pending = true;
                post = true;
            }
        }
        if (post) {
            Read read = read_;
            Clock clock = clock_;
            bool accepted = false;
            try { accepted = post_([entry, read, clock] {
                if (entry->cancelled.load()) return;
                Facts value;
                uint64_t time = 0;
                try { value = read(entry->app); time = clock(); }
                catch (...) { value.supported = true; }
                Post reply;
                {
                    std::lock_guard<std::mutex> lock(entry->mutex);
                    entry->pending = false;
                    if (entry->cancelled.load()) return;
                    entry->facts = value; entry->observed = time; entry->completed = true;
                    if (entry->notify && entry->reply) {
                        entry->notifying = true;
                        reply = entry->reply;
                    }
                }
                if (!reply) return;
                bool accepted = false;
                try { accepted = reply([entry, clock] {
                    Complete notify;
                    Observation value;
                    {
                        std::lock_guard<std::mutex> lock(entry->mutex);
                        entry->notifying = false;
                        if (entry->cancelled.load()) return;
                        notify = entry->notify;
                        value.facts = entry->facts; value.observed = entry->observed;
                        const auto now = clock();
                        value.fresh = entry->completed && value.observed && now >= value.observed &&
                            now - value.observed <= 500;
                    }
                    // Delivery is on the caller's looper, outside the scene/UI
                    // read and locks. A late reply cannot rejuvenate evidence.
                    try { if (notify) notify(value); } catch (...) {}
                }); } catch (...) {}
                if (!accepted) {
                    std::lock_guard<std::mutex> lock(entry->mutex);
                    entry->notifying = false;
                }
            }); } catch (...) {}
            if (!accepted) {
                std::lock_guard<std::mutex> lock(entry->mutex);
                entry->pending = false;
            }
        }
        Observation result;
        result.facts = facts;
        result.observed = observed;
        result.fresh = completed && observed && now >= observed && now - observed <= 500;
        return result;
    }

    std::string poll(const std::string& session, const std::string& id, const std::string& app)
    {
        if (session.size() != 32 || session.find_first_not_of("0123456789abcdef") != std::string::npos ||
            id.empty() || id.size() > 128 || id.find_first_not_of("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-") != std::string::npos)
            return "{\"status\":\"invalid\"}";
        const auto observation = sample(session, id, app);
        const auto& facts = observation.facts;
        const bool fresh = observation.fresh;
        const uint64_t now = clock_(), observed = observation.observed;
        const char* status = !fresh ? "pending" : !facts.supported ? "unsupported" :
            !facts.complete ? "uncertain" : "ready";
        std::ostringstream value;
        value << "{\"status\":\"" << status << "\",\"session\":\"" << session
              << "\",\"id\":\"" << id << "\",\"ageMs\":" << (fresh ? now - observed : 0)
              << ",\"foreground\":" << (facts.foreground ? "true" : "false")
              << ",\"keyboard\":" << (facts.keyboard ? "true" : "false")
              << ",\"controlCenter\":" << (facts.controlCenter ? "true" : "false") << '}';
        return value.str();
    }

    void cancel()
    {
        std::shared_ptr<Entry> cancelled;
        {
            std::lock_guard<std::mutex> lock(mutex_);
            cancelled = std::move(entry_);
            if (cancelled) cancelled->cancelled = true;
        }
        releaseSubscribers(cancelled);
    }

    void cancelSession(const std::string& session)
    {
        std::shared_ptr<Entry> cancelled;
        {
            std::lock_guard<std::mutex> lock(mutex_);
            if (entry_ && entry_->session == session) {
                cancelled = std::move(entry_);
                cancelled->cancelled = true;
            }
        }
        releaseSubscribers(cancelled);
    }

private:
    struct Entry {
        Entry(const std::string& s, const std::string& i, const std::string& a) : session(s), id(i), app(a) {}
        const std::string session, id, app;
        std::atomic<bool> cancelled{false};
        std::mutex mutex;
        bool pending = false, completed = false, notifying = false;
        uint64_t observed = 0;
        Facts facts;
        Complete notify;
        Post reply;
    };
    static void releaseSubscribers(const std::shared_ptr<Entry>& entry)
    {
        if (!entry) return;
        Complete notify;
        Post reply;
        {
            std::lock_guard<std::mutex> lock(entry->mutex);
            notify.swap(entry->notify);
            reply.swap(entry->reply);
        }
        // Destruction may release a looper/page or reenter the observer. Keep
        // it outside both locks, even when the UI still owns a cancelled job.
    }
    Post post_;
    Read read_;
    Clock clock_;
    std::mutex mutex_;
    std::shared_ptr<Entry> entry_;
};

std::unique_ptr<Observer> createObserver(bool inspectHint = false);

} // namespace hostinput
} // namespace browser
