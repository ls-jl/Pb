// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// Startup, TimeoutAndExit, Retry
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include "pen_browser/pen_announcements.h"
#include <algorithm>
#include <deque>
#include "base/check.h"
#include "base/command_line.h"
#include "base/functional/bind.h"
#include "base/task/single_thread_task_runner.h"
#include "base/time/time_override.h"

namespace pen { ServiceNetwork* ServiceNetwork::instance = nullptr; }
namespace {
base::Time now = base::Time::FromSecondsSinceUnixEpoch(1800000000);
base::Time Now() { return now; }
base::TimeTicks Ticks() { return base::TimeTicks() + base::Seconds(now.InSecondsFSinceUnixEpoch()); }
class Runner final : public base::SingleThreadTaskRunner {
 public:
  struct Task { base::TimeTicks due; base::OnceClosure callback; };
  bool PostDelayedTask(const base::Location&, base::OnceClosure callback, base::TimeDelta delay) override {
    tasks_.push_back({Ticks() + delay, std::move(callback)}); return true;
  }
  bool PostNonNestableDelayedTask(const base::Location& location,
      base::OnceClosure callback, base::TimeDelta delay) override {
    return PostDelayedTask(location, std::move(callback), delay);
  }
  bool RunsTasksInCurrentSequence() const override { return true; }
  void Pump() {
    while (true) {
      const auto next = std::min_element(tasks_.begin(), tasks_.end(),
          [](const Task& a, const Task& b) { return a.due < b.due; });
      if (next == tasks_.end() || next->due > Ticks()) return;
      auto callback = std::move(next->callback); tasks_.erase(next); std::move(callback).Run();
    }
  }
 private:
  ~Runner() override = default;
  std::deque<Task> tasks_;
};
const char kFeed[] = R"({"schema_version":1,"announcements":[
  {"id":"older","published_at":"2026-12-08T00:00:00Z","title":"Old","body":"Old body"},
  {"id":"newer","published_at":"2026-12-09T00:00:00Z","title":"New","body":"<script>plain text</script>\nLine 2"}]})";
pen::ServiceResponse Response(int status, std::string body = {}) {
  return {0, status, std::move(body)};
}
struct Harness {
  scoped_refptr<Runner> runner = base::MakeRefCounted<Runner>();
  base::SingleThreadTaskRunner::CurrentDefaultHandle current{runner};
  int changed = 0;
  pen::Announcements controller{base::BindRepeating([](int* n) { ++*n; }, &changed)};
  pen::ServiceNetwork& network() { return *pen::ServiceNetwork::instance; }
  void Advance(int seconds) { now += base::Seconds(seconds); runner->Pump(); }
  void Reply(uint64_t id, int status, std::string body = {}) {
    std::move(network().Take(id)).Run(Response(status, std::move(body)));
  }
};
void Parser() {
  using pen::announcements::ParseFeed;
  auto entries = ParseFeed(kFeed);
  CHECK(entries && entries->size() == 2 && entries->at(0).id == "newer");
  CHECK(entries->at(0).body == "<script>plain text</script>\nLine 2");
  CHECK(ParseFeed(R"({"schema_version":1,"announcements":[]})"));
  for (const char* invalid : {"", "[]", "{}", "{", R"({"schema_version":2,"announcements":[]})",
      R"({"schema_version":"1","announcements":[]})", R"({"schema_version":1,"announcements":[false]})",
      R"({"schema_version":1,"announcements":[{"id":"a","published_at":"2026-12-09T00:00:00Z","title":"A","body":false}]})",
      R"({"schema_version":1,"announcements":[],})"}) CHECK(!ParseFeed(invalid));
  CHECK(!ParseFeed(std::string(pen::announcements::kFeedLimit + 1, ' ')));
  CHECK(!ParseFeed(std::string("\xef\xbb\xbf") + kFeed));
  CHECK(!ParseFeed(std::string("{\"invalid\":\"") + char(0xff) + "\"}"));
}
void NetworkPolicy() {
  const std::string url = std::string("https://cdn.ls-jl.cn") + pen::announcements::kFeedPath;
  CHECK(pen::ServiceNetwork::Allowed(GURL(url), "GET"));
  for (const auto& bad : {url + "?token=x", url + "#fragment", url + "/another",
      std::string("http://cdn.ls-jl.cn") + pen::announcements::kFeedPath,
      std::string("https://other.example") + pen::announcements::kFeedPath,
      std::string("https://user:password@cdn.ls-jl.cn") + pen::announcements::kFeedPath})
    CHECK(!pen::ServiceNetwork::Allowed(GURL(bad), "GET"));
  CHECK(!pen::ServiceNetwork::Allowed(GURL(url), "POST"));
  CHECK(pen::ServiceNetwork::Allowed(GURL("https://cdn.ls-jl.cn/chromium/"), "GET"));
  CHECK(pen::ServiceNetwork::Allowed(GURL("https://cdn.ls-jl.cn/api/logs"), "POST"));
}
void Startup() {
  Harness h;
  h.controller.Refresh(); CHECK(h.network().requests.empty());
  h.controller.BrowserReady(); h.controller.BrowserReady();
  CHECK(h.network().requests.size() == 1 && h.controller.attempts() == 1);
  CHECK(h.network().requests.at(1).limit == pen::announcements::kFeedLimit);
  h.Reply(1, 200, kFeed);
  CHECK(!h.controller.loading() && h.controller.auto_pending() && h.controller.selected() == 0);
  CHECK(h.controller.Select(1) && !h.controller.Select(2));
  h.controller.DismissAutomatic();
  h.controller.Refresh(); h.Reply(2, 200, kFeed);
  CHECK(h.controller.selected() == 1 && !h.controller.auto_pending());
  h.controller.Refresh(); h.Reply(3, 200, "invalid");
  CHECK(!h.controller.loading() && h.controller.error() == "announcement_invalid");
  CHECK(h.controller.entries().size() == 2);
  h.controller.Refresh(); h.Reply(4, 200, R"({"schema_version":1,"announcements":[]})");
  CHECK(h.controller.entries().empty() && !h.controller.auto_pending());
}
void AutomaticPrivacy() {
  Harness h;
  h.controller.SetAutomaticEnabled(false);
  h.controller.BrowserReady();
  CHECK(h.network().requests.empty());
  h.controller.SetAutomaticEnabled(true);
  auto late = h.network().Take(1);
  h.controller.DismissAutomatic();
  h.controller.SetAutomaticEnabled(false);
  CHECK(h.network().requests.at(1).cancelled && !h.controller.loading());
  h.controller.Refresh();
  std::move(late).Run(Response(200, kFeed));
  CHECK(h.controller.loading() && h.controller.entries().empty());
  h.controller.SetAutomaticEnabled(true);
  h.controller.SetAutomaticEnabled(false);
  h.Reply(2, 200, kFeed);
  CHECK(!h.controller.auto_pending() && h.controller.entries().size() == 2);
  h.controller.SetAutomaticEnabled(true);
  h.Reply(3, 503);
  h.controller.SetAutomaticEnabled(false);
  h.Advance(120);
  CHECK(!h.controller.loading() && h.network().requests.size() == 3);
  h.controller.SetAutomaticEnabled(true);
  h.Reply(4, 200, kFeed);
  CHECK(h.controller.auto_pending());
  h.controller.SetAutomaticEnabled(false);
  CHECK(!h.controller.auto_pending() && h.controller.entries().size() == 2);
}
void Retry() {
  Harness h; h.controller.BrowserReady();
  h.Reply(1, 503); CHECK(h.controller.loading());
  h.Advance(1); CHECK(h.network().requests.size() == 2);
  h.Reply(2, 500); h.Advance(3); CHECK(h.network().requests.size() == 3);
  h.Reply(3, 503); h.Advance(120);
  CHECK(h.network().requests.size() == 3 && !h.controller.loading());
  h.controller.Refresh(); CHECK(h.controller.attempts() == 1);
  h.Reply(4, 404); h.Advance(120); CHECK(h.network().requests.size() == 4);
  h.controller.Refresh();
  auto disconnected = Response(0);
  disconnected.net_error = -106;
  std::move(h.network().Take(5)).Run(std::move(disconnected));
  h.Advance(1); CHECK(h.network().requests.size() == 6);
  h.Reply(6, 200, kFeed); CHECK(h.controller.error().empty() && !h.controller.loading());
}
void TimeoutAndExit() {
  Harness h; h.controller.BrowserReady();
  auto late = h.network().Take(1);
  h.Advance(10); CHECK(h.network().requests.at(1).cancelled);
  std::move(late).Run(Response(200, kFeed)); CHECK(h.controller.entries().empty());
  h.Advance(1); h.Advance(10); h.Advance(3); h.Advance(10); h.Advance(120);
  CHECK(h.network().requests.size() == 3 && !h.controller.loading());
  h.controller.Refresh(); auto stopped = h.network().Take(4);
  h.controller.Shutdown(); const int changed = h.changed;
  std::move(stopped).Run(Response(200, kFeed)); h.Advance(120);
  h.controller.BrowserReady(); h.controller.Refresh();
  CHECK(!h.controller.auto_pending() && h.changed == changed && h.network().requests.size() == 4);
}
void Destroyed() {
  auto runner = base::MakeRefCounted<Runner>();
  base::SingleThreadTaskRunner::CurrentDefaultHandle current(runner);
  pen::ServiceNetwork::Callback late;
  {
    pen::Announcements c({}); c.BrowserReady(); late = pen::ServiceNetwork::instance->Take(1);
  }
  std::move(late).Run(Response(200, kFeed)); runner->Pump();
}
}  // namespace
int main(int argc, char** argv) {
  base::CommandLine::Init(argc, argv);
  base::subtle::ScopedTimeClockOverrides clocks(Now, Ticks, nullptr);
  Parser(); NetworkPolicy(); Startup(); AutomaticPrivacy(); Retry(); TimeoutAndExit(); Destroyed();
}
