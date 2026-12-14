// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// TestChannelIsolation, GuestManualOnlyAndShutdownClears, IssueDedup24Hours, HighestAmbiguousFallsBack
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
// Compile the full, unmodified controller with real Chromium base and queue.
#include "update_controller_boundaries.h"
#include "pen_browser/pen_update_controller.h"
#include "pen_browser/pen_diagnostics.h"
#include "pen_browser/pen-launch-ui.h"

#include <sys/stat.h>
#include <unistd.h>
#include <dirent.h>
#include <algorithm>
#include <cstdio>
#include <deque>
#include <utility>

#include "base/check.h"
#include "base/command_line.h"
#include "base/files/file_util.h"
#include "base/files/scoped_temp_dir.h"
#include "base/functional/bind.h"
#include "base/json/json_reader.h"
#include "base/strings/string_number_conversions.h"
#include "base/task/single_thread_task_runner.h"
#include "base/time/time_override.h"
#include "third_party/zlib/google/compression_utils.h"

namespace pen {
// Queue-level tests drive the local collector directly. The production UI
// only requests consent and manual reports via the launcher bridge.
class DiagnosticsQueueTestPeer {
 public:
  static void Collect(UpdateController& controller) { controller.CollectDiagnostics(false); }
  static void Consent(UpdateController& controller, bool enabled) {
    if (!controller.diagnostics_guest_ || !enabled)
      controller.DiagnosticsAction(enabled ? 1 : 2);
  }
};
ServiceNetwork* ServiceNetwork::instance = nullptr;
std::vector<std::shared_ptr<UpdateDownload::Job>> UpdateDownload::jobs;
std::map<std::string, update::CatalogLinks> controller_listings;
bool hold_parser_replies = false;
std::deque<base::OnceClosure> parser_replies;
namespace update {
void ExtractUpdateHrefs(std::string body, CatalogLinksCallback callback) {
  const auto found = controller_listings.find(body);
  auto links = found == controller_listings.end() ? CatalogLinks{} : found->second;
  auto reply = base::BindOnce(std::move(callback), std::move(links));
  if (hold_parser_replies) parser_replies.push_back(std::move(reply));
  else base::SingleThreadTaskRunner::GetCurrentDefault()->PostTask(FROM_HERE, std::move(reply));
}
ArchiveError verify_error = ArchiveError::kNone;
int verify_calls = 0;
bool verify_saw_cancel = false;
ArchiveResult VerifyUpdateArchive(const base::FilePath& path, Version version,
    const std::atomic_bool* cancel, const ArchiveLimits& limits) {
  ++verify_calls;
  verify_saw_cancel = cancel && cancel->load();
  CHECK(base::PathExists(path) || verify_saw_cancel);
  CHECK(limits.archive_bytes == 1024ULL * 1024 * 1024);
  CHECK(limits.total_bytes == 2ULL * 1024 * 1024 * 1024);
  ArchiveResult result;
  result.error = verify_saw_cancel ? ArchiveError::kCancelled : verify_error;
  result.target_version = version;
  result.app_id = kUpdateAppId;
  result.archive_size = 7;
  result.archive_sha256 = std::string(64,'a');
  result.launch_contract_sha256 = std::string(64,'b');
  return result;
}
}  // namespace update
}  // namespace pen

namespace {
using pen::UpdateController;
using pen::UpdateStage;
base::Time now = base::Time::FromSecondsSinceUnixEpoch(1800000000);
base::Time Now() { return now; }
base::TimeTicks Ticks() {
  return base::TimeTicks() + base::Seconds(now.InSecondsFSinceUnixEpoch());
}

// One OS thread, two independently drainable queues. Chromium's actual
// PostTaskAndReply, BindOnce, WeakPtr and OneShotTimer remain unchanged.
class Runner final : public base::SingleThreadTaskRunner {
 public:
  struct Task { base::TimeTicks due; base::OnceClosure callback; };
  bool PostDelayedTask(const base::Location&, base::OnceClosure callback,
                       base::TimeDelta delay) override {
    tasks_.push_back({Ticks() + delay, std::move(callback)});
    return true;
  }
  bool PostNonNestableDelayedTask(const base::Location& location,
      base::OnceClosure callback, base::TimeDelta delay) override {
    return PostDelayedTask(location, std::move(callback), delay);
  }
  bool RunsTasksInCurrentSequence() const override { return true; }
  bool One() {
    const auto next = std::min_element(tasks_.begin(), tasks_.end(),
        [](const Task& a, const Task& b) { return a.due < b.due; });
    if (next == tasks_.end() || next->due > Ticks()) return false;
    auto callback = std::move(next->callback);
    tasks_.erase(next);
    std::move(callback).Run();
    return true;
  }
 private:
  ~Runner() override = default;
  std::deque<Task> tasks_;
};

pen::ServiceResponse Response(int status = 200,
                              std::optional<std::string> body = std::string()) {
  pen::ServiceResponse result;
  result.status = status;
  result.body = std::move(body);
  return result;
}

struct Harness {
  scoped_refptr<Runner> ui = base::MakeRefCounted<Runner>();
  scoped_refptr<Runner> io = base::MakeRefCounted<Runner>();
  base::SingleThreadTaskRunner::CurrentDefaultHandle current{ui};
  base::ScopedTempDir temporary;
  base::FilePath work, assets;
  std::unique_ptr<UpdateController> controller;
  UpdateController* observed = nullptr;
  std::vector<pen::UpdateSnapshot> history;
  base::RepeatingClosure on_changed;
  int installs = 0;
  base::FilePath handed_path;
  pen::update::ArchiveResult handed_result;

  explicit Harness(bool apply_policy = true) {
    CHECK(temporary.CreateUniqueTempDir());
    work = temporary.GetPath().AppendASCII("work");
    assets = temporary.GetPath().AppendASCII("assets");
    CHECK(base::CreateDirectory(work));
    CHECK(base::CreateDirectory(assets));
    CHECK(chmod(work.value().c_str(), 0700) == 0);
    Write(assets.AppendASCII("browser-app.json"),
          R"({"appid":"8001237796221269","version":"1.0.0"})");
    pen::controller_listings = {
        {"empty", {true, {}}},
        {"root", {true, {"2.0.0/"}}},
        {"release", {true, {"browser.amr", "release_note.md"}}}};
    pen::UpdateDownload::jobs.clear();
    controller = std::make_unique<UpdateController>(work, assets, io,
        base::BindRepeating([](Harness* self) {
          self->history.push_back(self->observed->snapshot());
          if (self->on_changed) self->on_changed.Run();
        }, base::Unretained(this)));
    observed = controller.get();
    if (apply_policy) controller->SetPrivacyPolicy(false, true, true);
  }
  ~Harness() {
    on_changed.Reset();
    controller.reset();
    Pump();
    pen::UpdateDownload::jobs.clear();
  }
  static void Write(const base::FilePath& path, std::string_view bytes) {
    CHECK(base::WriteFile(path, bytes));
    CHECK(chmod(path.value().c_str(), 0600) == 0);
  }
  void Pump() {
    for (int i = 0; i < 10000; ++i) {
      const bool disk = io->One();
      const bool reply = ui->One();
      if (!disk && !reply) return;
    }
    CHECK(false) << "scheduler did not quiesce";
  }
  void Advance(base::TimeDelta delay) { now += delay; Pump(); }
  pen::ServiceNetwork& Network() { CHECK(pen::ServiceNetwork::instance); return *pen::ServiceNetwork::instance; }
  std::vector<uint64_t> Pending(std::string_view suffix = {}) {
    std::vector<uint64_t> result;
    for (const auto& [id, request] : Network().requests) {
      if (request.callback && !request.cancelled && request.url.ends_with(suffix))
        result.push_back(id);
    }
    return result;
  }
  uint64_t Only(std::string_view suffix) {
    const auto ids = Pending(suffix);
    CHECK(ids.size() == 1) << suffix << " pending=" << ids.size();
    return ids.front();
  }
  void Reply(std::string_view suffix, pen::ServiceResponse response) {
    auto callback = Network().Take(Only(suffix));
    std::move(callback).Run(std::move(response));
    Pump();
  }
  void Ready() { Pump(); CHECK(controller->snapshot().current == "1.0.0"); }
  void Check() { controller->Check(); Pump(); CHECK(controller->snapshot().stage == UpdateStage::kChecking); }
  void Available() {
    Ready(); Check();
    Reply("/chromium/", Response(200, "root"));
    Reply("/2.0.0/", Response(200, "release"));
    Reply("release_note.md", Response(200, "release two"));
    CHECK(controller->snapshot().stage == UpdateStage::kAvailable);
    CHECK(controller->snapshot().target == "2.0.0");
  }
  UpdateController::Install Installer() {
    return base::BindOnce([](Harness* self, base::FilePath path, pen::update::ArchiveResult result) {
      ++self->installs; self->handed_path = path; self->handed_result = std::move(result);
    }, base::Unretained(this));
  }
  std::shared_ptr<pen::UpdateDownload::Job> Download() {
    controller->Download(Installer()); Pump();
    CHECK(controller->snapshot().stage == UpdateStage::kDownloading);
    CHECK(!pen::UpdateDownload::jobs.empty());
    auto job = pen::UpdateDownload::jobs.back();
    Write(job->path, "archive");
    return job;
  }
  void Token(std::string token = std::string(40, 'A')) {
    Write(assets.AppendASCII("browser-log-upload.json"),
        "{\"endpoint\":\"https://cdn.ls-jl.cn/api/logs\",\"token\":\"" + token + "\"}");
  }
  std::vector<pen::PendingDiagnostics> Queue() {
    pen::DiagnosticsQueue queue;
    CHECK(queue.Open(work.AppendASCII("diagnostics")));
    std::vector<pen::PendingDiagnostics> result;
    CHECK(queue.List(now, &result));
    return result;
  }
  base::DictValue Report(const std::string& id) {
    pen::DiagnosticsQueue queue;
    CHECK(queue.Open(work.AppendASCII("diagnostics")));
    std::string gzip, body;
    CHECK(queue.ReadGzip(id, now, &gzip));
    CHECK(compression::GzipUncompress(gzip, &body));
    auto report = base::JSONReader::ReadDict(body, base::JSON_PARSE_RFC);
    CHECK(report); return std::move(*report);
  }
  void Issue() {
    Ready(); Check();
    Reply("/chromium/", Response(200, "root"));
    pen::controller_listings["bad-release"] = {true, {"a.amr", "b.amr", "release_note.md"}};
    Reply("/2.0.0/", Response(200, "bad-release"));
    CHECK(controller->snapshot().stage == UpdateStage::kCurrent);
  }
};

void TestChannelIsolation() {
  Harness h;
  h.Ready();h.Check();
  CHECK(!h.controller->snapshot().test_channel && h.Pending("/chromium-test/").empty());
  auto stale=h.Network().Take(h.Only("/chromium/"));
  h.controller->ToggleTestChannel();
  CHECK(h.controller->snapshot().channel_pending);
  std::move(stale).Run(Response(200,"root"));
  h.Pump();
  CHECK(h.controller->snapshot().test_channel && h.Pending("/chromium/").empty());
  CHECK(base::PathExists(h.work.AppendASCII("updates").AppendASCII("channel")));
  h.Reply("/chromium-test/",Response(200,"root"));
  h.Reply("/2.0.0/",Response(200,"release"));
  h.Reply("release_note.md",Response(200,"test release"));
  auto job=h.Download();
  h.controller->ToggleTestChannel();
  h.Pump();
  CHECK(job->cancelled && !h.controller->snapshot().test_channel && h.installs==0);
  CHECK(h.Pending("/chromium-test/").empty() && h.Pending("/chromium/").size()==1);
}
void TestPersistedChannel() {
  for (const std::string_view value : {"test", "invalid", "stable"}) {
    Harness h;
    const auto root=h.work.AppendASCII("updates");
    CHECK(base::CreateDirectory(root)); CHECK(chmod(root.value().c_str(),0700)==0);
    Harness::Write(root.AppendASCII("channel"),std::string(value));
    h.Ready();h.Check();
    const bool test=value=="test";
    CHECK(h.controller->snapshot().test_channel==test);
    CHECK(h.Pending(test?"/chromium-test/":"/chromium/").size()==1);
    CHECK(h.Pending(test?"/chromium/":"/chromium-test/").empty());
  }
}
void DeferredManualCheck() {
  Harness h;
  h.controller->BrowserReady(); h.controller->Check(); h.controller->Check();
  CHECK(h.Pending().empty());
  h.Pump(); CHECK(h.Pending("/chromium/").size() == 1);
  h.Advance(base::Seconds(10)); CHECK(h.Pending().size() == 1);
  CHECK(h.controller->snapshot().message == "update_checking");
}
void ReadyDelayAndManualBypass() {
  Harness h; h.Ready();
  h.controller->BrowserReady(); h.controller->BrowserReady();
  h.Advance(base::Seconds(4)); CHECK(h.Pending().empty());
  h.controller->Check(); h.Pump();
  CHECK(h.Pending("/chromium/").size() == 1);
  h.Advance(base::Seconds(2)); CHECK(h.Pending().size() == 1);
  h.Reply("/chromium/", Response(503, "NEVER_EMIT_SERVER_BODY"));
  CHECK(h.controller->snapshot().stage == UpdateStage::kFailed);
  CHECK(h.controller->snapshot().message == "update_check_failed");
  h.controller->Check(); h.Pump(); CHECK(h.Pending().size() == 1);
}
void DailyThrottle(int offset_hours) {
  Harness h;
  const auto root = h.work.AppendASCII("updates");
  CHECK(base::CreateDirectory(root)); CHECK(chmod(root.value().c_str(), 0700) == 0);
  Harness::Write(root.AppendASCII("last-check"),
      base::NumberToString((now + base::Hours(offset_hours)).InSecondsFSinceUnixEpoch()));
  h.Ready(); h.controller->BrowserReady(); h.Advance(base::Seconds(5));
  const bool due = offset_hours <= -24 || offset_hours >= 24;
  CHECK(h.Pending("/chromium/").size() == (due ? 1u : 0u));
  if (!due) { h.controller->Check(); h.Pump(); CHECK(h.Pending().size() == 1); }
  std::string persisted;
  CHECK(base::ReadFileToString(root.AppendASCII("last-check"), &persisted));
  double seconds = 0; CHECK(base::StringToDouble(persisted, &seconds));
  CHECK(base::Time::FromSecondsSinceUnixEpoch(seconds) == now);
  struct stat info{}; CHECK(stat(root.AppendASCII("last-check").value().c_str(), &info) == 0);
  CHECK((info.st_mode & 0777) == 0600);
}
void DailySameSession() {
  Harness h; h.Ready(); h.controller->BrowserReady(); h.Advance(base::Seconds(5));
  h.Reply("/chromium/", Response(200, "empty"));
  CHECK(h.controller->snapshot().stage == UpdateStage::kCurrent);
  h.Advance(base::Days(1) - base::Seconds(1)); CHECK(h.Pending().empty());
  h.Advance(base::Seconds(1)); CHECK(h.Pending("/chromium/").size() == 1);
}
void DailyRescheduledAfterThrottle() {
  Harness h;
  const auto root = h.work.AppendASCII("updates");
  CHECK(base::CreateDirectory(root)); CHECK(chmod(root.value().c_str(), 0700) == 0);
  Harness::Write(root.AppendASCII("last-check"),
      base::NumberToString((now - base::Hours(23)).InSecondsFSinceUnixEpoch()));
  h.Ready(); h.controller->BrowserReady(); h.Advance(base::Seconds(5));
  CHECK(h.Pending().empty());
  h.Advance(base::Hours(1) - base::Seconds(6)); CHECK(h.Pending().empty());
  h.Advance(base::Seconds(1)); CHECK(h.Pending("/chromium/").size() == 1);
}
void DailyRescheduledAfterFailure() {
  Harness h; h.Ready(); h.controller->BrowserReady(); h.Advance(base::Seconds(5));
  h.Reply("/chromium/", Response(503, "failure"));
  CHECK(h.controller->snapshot().stage == UpdateStage::kFailed);
  h.Advance(base::Days(1) - base::Seconds(1)); CHECK(h.Pending().empty());
  h.Advance(base::Seconds(1)); CHECK(h.Pending("/chromium/").size() == 1);
}
void CancelReadyTimer() {
  Harness h; h.Ready(); h.controller->BrowserReady(); h.controller->Cancel();
  h.Advance(base::Seconds(5));
  CHECK(h.Pending("/chromium/").empty());
  CHECK(h.controller->snapshot().stage == UpdateStage::kCancelled);
}
void CancelDeferredManual() {
  Harness h; h.controller->Check(); h.controller->Cancel(); h.Pump();
  CHECK(h.Pending().empty()); CHECK(h.controller->snapshot().stage == UpdateStage::kCancelled);
}
void OldRootCallback() {
  Harness h; h.Ready(); h.Check();
  auto old = h.Network().Take(h.Only("/chromium/"));
  h.controller->Cancel(); h.Check();
  const auto before = h.history.size();
  std::move(old).Run(Response(200, "root")); h.Pump();
  CHECK(h.history.size() == before); CHECK(h.Pending("/2.0.0/").empty());
  h.Reply("/chromium/", Response(200, "empty"));
  CHECK(h.controller->snapshot().stage == UpdateStage::kCurrent);
}
void OldParserReply(bool release) {
  Harness h; h.Ready(); h.Check();
  if (release) h.Reply("/chromium/", Response(200, "root"));
  auto old = h.Network().Take(h.Only(release ? "/2.0.0/" : "/chromium/"));
  std::move(old).Run(Response(200, release ? "release" : "root"));
  // Worker may finish successfully before cancellation, with its reply queued.
  while (h.io->One()) {}
  h.controller->Cancel(); h.Check();
  const auto before = h.history.size(); h.Pump();
  CHECK(h.history.size() == before); CHECK(h.Pending().size() == 1);
  h.Reply("/chromium/", Response(200, "empty"));
  CHECK(h.controller->snapshot().stage == UpdateStage::kCurrent);
}
void OldNoteCallback() {
  Harness h; h.Ready(); h.Check();
  h.Reply("/chromium/", Response(200, "root"));
  h.Reply("/2.0.0/", Response(200, "release"));
  auto old = h.Network().Take(h.Only("release_note.md"));
  h.controller->Cancel(); h.Check();
  const auto before = h.history.size();
  std::move(old).Run(Response(200, "old notes")); h.Pump();
  CHECK(h.history.size() == before); CHECK(h.controller->snapshot().notes.empty());
}
void ParserFailure(bool release) {
  Harness h; h.Ready(); h.Check();
  if (release) h.Reply("/chromium/", Response(200, "root"));
  h.Reply(release ? "/2.0.0/" : "/chromium/", Response(200, "malformed"));
  CHECK(h.controller->snapshot().stage == UpdateStage::kFailed);
  CHECK(h.controller->snapshot().message == (release ? "update_check_failed" : "update_catalog_invalid"));
  CHECK(h.Pending().empty());
}
void EmptyCatalogAndReleaseBound(bool overflow) {
  Harness h; h.Ready(); h.Check();
  std::vector<std::string> versions;
  if (overflow) for (int version = 2; version <= 66; ++version)
    versions.push_back(base::NumberToString(version) + ".0.0/");
  pen::controller_listings["bounded"] = {true, std::move(versions)};
  h.Reply("/chromium/", Response(200, "bounded"));
  CHECK(h.controller->snapshot().stage == (overflow ? UpdateStage::kFailed : UpdateStage::kCurrent));
  CHECK(h.Pending().empty()); CHECK(h.Queue().empty());
}
void OlderDirectoryFailureKeepsUpdate() {
  Harness h; h.Ready(); h.Check();
  pen::controller_listings["two-releases"] = {true, {"2.0.0/", "3.0.0/"}};
  h.Reply("/chromium/", Response(200, "two-releases"));
  h.Reply("/3.0.0/", Response(200, "release"));
  h.Reply("/2.0.0/", Response(404, ""));
  h.Reply("/3.0.0/release_note.md", Response(200, "latest"));
  const auto& snapshot = h.controller->snapshot();
  CHECK(snapshot.stage == UpdateStage::kAvailable && snapshot.target == "3.0.0");
  CHECK(snapshot.notes.size() == 1 && snapshot.notes[0].text == "latest");
}
void CheckDeadlineAndOldReply(bool rejected) {
  Harness h; h.Ready(); h.Network().reject_next = rejected; h.Check();
  pen::ServiceNetwork::Callback old;
  if (!rejected) old = h.Network().Take(h.Only("/chromium/"));
  h.Advance(base::Minutes(2) - base::Seconds(1));
  CHECK(h.controller->snapshot().stage == UpdateStage::kChecking);
  h.Advance(base::Seconds(1));
  CHECK(h.controller->snapshot().stage == UpdateStage::kFailed);
  const auto before = h.history.size();
  if (old) std::move(old).Run(Response(200, "root"));
  h.Pump(); CHECK(h.history.size() == before); CHECK(h.Pending().empty());
  h.Check(); CHECK(h.Pending().size() == 1);
}
void DeadlineLateParser(bool release) {
  Harness h; h.Ready(); h.Check();
  if (release) {
    h.Advance(base::Seconds(100));
    h.Reply("/chromium/", Response(200, "root"));
  }
  pen::hold_parser_replies = true;
  auto response = h.Network().Take(h.Only(release ? "/2.0.0/" : "/chromium/"));
  std::move(response).Run(Response(200, release ? "release" : "root"));
  CHECK(pen::parser_replies.size() == 1);
  h.Advance(base::Seconds(release ? 20 : 120));
  CHECK(h.controller->snapshot().stage == UpdateStage::kFailed);
  const auto before = h.history.size();
  h.ui->PostTask(FROM_HERE, std::move(pen::parser_replies.front()));
  pen::parser_replies.pop_front(); pen::hold_parser_replies = false;
  h.Pump(); CHECK(h.history.size() == before); CHECK(h.Pending().empty());
}
void InitializeFailureAndRetry() {
  Harness h; CHECK(chmod(h.work.value().c_str(), 0755) == 0); h.Pump();
  CHECK(h.controller->snapshot().stage == UpdateStage::kFailed);
  CHECK(h.controller->snapshot().message == "update_storage_failed");
  CHECK(h.controller->snapshot().current.empty()); CHECK(h.Pending().empty());
  CHECK(chmod(h.work.value().c_str(), 0700) == 0);
  h.controller->Check(); h.Pump();
  CHECK(h.controller->snapshot().current == "1.0.0");
  CHECK(h.controller->snapshot().stage == UpdateStage::kChecking);
  CHECK(h.Pending().size() == 1);
}
void InvalidMetadata(bool symlink) {
  Harness h;
  const auto metadata = h.assets.AppendASCII("browser-app.json");
  if (symlink) {
    const auto outside = h.assets.AppendASCII("outside");
    CHECK(base::Move(metadata, outside));
    CHECK(::symlink(outside.value().c_str(), metadata.value().c_str()) == 0);
  } else Harness::Write(metadata, R"({"appid":"8001779591038449","version":"1.0.0"})");
  h.Pump(); CHECK(h.controller->snapshot().stage == UpdateStage::kFailed);
  CHECK(h.Pending().empty());
}
void DownloadCancelAndOldCallbacks() {
  Harness h; h.Available(); auto old = h.Download();
  old->progress.Run({11, 100}); CHECK(h.controller->snapshot().progress.received == 11);
  h.controller->Cancel(); h.Pump();
  CHECK(old->cancelled); CHECK(base::PathExists(old->path));
  CHECK(base::DirectoryExists(old->path.DirName()));
  std::string retained; CHECK(base::ReadFileToString(old->path,&retained)); CHECK(retained=="archive");
  h.Check(); const auto before = h.history.size();
  old->progress.Run({99, 100}); std::move(old->completion).Run(true, {}); h.Pump();
  CHECK(h.history.size() == before); CHECK(h.installs == 0);
  CHECK(pen::update::verify_calls == 0);
}
void CancelBeforeDownloadDirectoryReply() {
  Harness h; h.Available(); h.controller->Download(h.Installer());
  h.controller->Cancel(); h.Pump();
  CHECK(pen::UpdateDownload::jobs.empty()); CHECK(h.installs == 0);
}
void VerifyCancelled(bool worker_finished) {
  Harness h; h.Available(); auto job = h.Download();
  std::move(job->completion).Run(true, {});
  CHECK(h.controller->snapshot().stage == UpdateStage::kVerifying);
  if (worker_finished) CHECK(h.io->One());
  h.controller->Cancel(); h.Pump();
  CHECK(h.controller->snapshot().stage == UpdateStage::kCancelled);
  CHECK(h.installs == 0); CHECK(base::PathExists(job->path));
  CHECK(pen::update::verify_calls == 1);
  CHECK(pen::update::verify_saw_cancel == !worker_finished);
}
void FailedHandoffRetainsArchive() {
  Harness h; h.Available(); auto job = h.Download();
  std::move(job->completion).Run(true, {}); h.Pump();
  CHECK(h.controller->snapshot().stage == UpdateStage::kInstalling);
  CHECK(h.installs == 1); CHECK(h.handed_path == job->path);
  CHECK(h.handed_result.ok()); CHECK(h.handed_result.target_version.ToString() == "2.0.0");
  const auto before = h.history.size(); h.controller->Check(); h.controller->Cancel(); h.Pump();
  CHECK(h.history.size() == before); CHECK(base::PathExists(job->path));
  h.controller->InstallFailed("update_install_failed");
  CHECK(h.controller->snapshot().stage == UpdateStage::kVerified);
  CHECK(h.controller->snapshot().message == "update_install_failed");
  h.controller->Cancel(); h.Pump(); CHECK(base::PathExists(job->path));
  h.controller->Shutdown(); h.Pump(); CHECK(base::PathExists(job->path));
}
void VerifiedReceipt(bool test_channel,bool fail_storage,bool cancel,bool download_only=false) {
  auto* command=base::CommandLine::ForCurrentProcess();
  command->AppendSwitch("pen-runtime");
  command->AppendSwitchASCII("pen-session",std::string(32,'c'));
  command->AppendSwitchASCII("pen-control-generation","7");
  Harness h;
  if (test_channel) {
    h.Ready();h.controller->ToggleTestChannel();h.Pump();
    h.Reply("/chromium-test/",Response(200,"root"));
    h.Reply("/2.0.0/",Response(200,"release"));
    h.Reply("release_note.md",Response(200,"release two"));
  } else h.Available();
  auto job=h.Download();
  if (download_only) {
    h.controller->Cancel();h.Available();h.controller->Download({});h.Pump();
    job=pen::UpdateDownload::jobs.back();Harness::Write(job->path,"archive");
  }
  const auto path=job->path.DirName().AppendASCII("verified.v1.json");
  if (fail_storage) CHECK(base::CreateDirectory(path));
  std::move(job->completion).Run(true,{});
  if (cancel) h.controller->Cancel();
  h.Pump();
  CHECK(base::PathExists(job->path));
  if (fail_storage || cancel) {
    CHECK(h.installs==0);
    if (fail_storage) CHECK(h.controller->snapshot().message=="update_storage_failed");
    else CHECK(!base::PathExists(path));
  } else {
    struct stat st{};
    CHECK(!lstat(path.value().c_str(),&st) && S_ISREG(st.st_mode) && (st.st_mode&0777)==0600);
    std::string bytes;
    CHECK(base::ReadFileToString(path,&bytes));
    auto receipt=base::JSONReader::ReadDict(bytes,base::JSON_PARSE_RFC);
    CHECK(receipt && !receipt->FindString("path"));
    auto field=[&](std::string_view key) {const auto* value=receipt->FindString(key);CHECK(value);return *value;};
    CHECK(field("kind")=="pen-update-verified-v1" && field("stage")=="verified");
    CHECK(field("appId")==pen::update::kUpdateAppId && field("session")==std::string(32,'c'));
    CHECK(field("generation")=="7" && field("channel")== (test_channel?"test":"stable"));
    CHECK(field("current")=="1.0.0" && field("target")=="2.0.0" && field("bytes")=="7");
    CHECK(field("sha256")==std::string(64,'a') && field("launchContractSha256")==std::string(64,'b'));
    CHECK(field("id").size()==32 && h.installs==(download_only?0:1));
    if(download_only) CHECK(h.controller->snapshot().stage==UpdateStage::kVerified);
  }
  command->RemoveSwitch("pen-control-generation");
  command->RemoveSwitch("pen-session");
  command->RemoveSwitch("pen-runtime");
}
void InvalidArchiveNeverInstalls() {
  Harness h; h.Available(); auto job = h.Download();
  pen::update::verify_error = pen::update::ArchiveError::kBinding;
  std::move(job->completion).Run(true, {}); h.Pump();
  CHECK(h.installs == 0); CHECK(h.controller->snapshot().stage == UpdateStage::kFailed);
  CHECK(h.controller->snapshot().message == "update_invalid_archive");
  CHECK(!base::PathExists(job->path));
}
void UnavailableInstallerRetainsArchive() {
  Harness h; h.Available(); h.controller->Download({}); h.Pump();
  CHECK(pen::UpdateDownload::jobs.size() == 1);
  auto job = pen::UpdateDownload::jobs.back(); Harness::Write(job->path, "archive");
  std::move(job->completion).Run(true, {}); h.Pump();
  CHECK(h.controller->snapshot().stage == UpdateStage::kVerified);
  CHECK(h.controller->snapshot().message == "update_install_unavailable");
  for (const auto& state : h.history) CHECK(state.stage != UpdateStage::kInstalling);
  CHECK(base::PathExists(job->path)); CHECK(h.installs == 0);
}
void LateInstallCapability() {
  auto* command=base::CommandLine::ForCurrentProcess();
  const std::string session(32,'c');command->AppendSwitchASCII("pen-session",session);
  Harness h;h.Ready();
  h.controller->RefreshInstallCapability();h.controller->RefreshInstallCapability();h.Pump();
  CHECK(!h.controller->snapshot().install_available);
  CHECK(h.controller->snapshot().install_reason=="update_install_pending");
  const auto before=h.history.size();
  h.controller->RefreshInstallCapability();h.Pump();CHECK(h.history.size()==before);
  Harness::Write(h.work.AppendASCII("update-bridge-capability"),std::string(32,'d')+"\nfalcon-v1\n");
  h.controller->RefreshInstallCapability();h.Pump();CHECK(!h.controller->snapshot().install_available);
  Harness::Write(h.work.AppendASCII("update-bridge-capability"),session+"\nunavailable\nverifier_unavailable\n");
  h.controller->RefreshInstallCapability();h.Pump();
  CHECK(h.controller->snapshot().install_reason=="update_install_verifier_unavailable");
  Harness::Write(h.work.AppendASCII("update-bridge-capability"),session+"\nfalcon-v1\n");
  h.controller->RefreshInstallCapability();h.Pump();
  CHECK(h.controller->snapshot().install_available && h.controller->snapshot().install_reason.empty());
  h.controller->RefreshInstallCapability();h.controller->Shutdown();h.Pump();
  command->RemoveSwitch("pen-session");
}
void RetryVerifiedInstall(bool invalid,bool cancel) {
  auto* command=base::CommandLine::ForCurrentProcess();
  const std::string session(32,'c');command->AppendSwitchASCII("pen-session",session);
  Harness h;h.Available();h.controller->Download({});h.Pump();
  auto job=pen::UpdateDownload::jobs.back();Harness::Write(job->path,"archive");
  std::move(job->completion).Run(true,{});h.Pump();
  CHECK(h.controller->snapshot().stage==UpdateStage::kVerified);
  h.controller->InstallVerified(h.Installer());h.Pump();CHECK(h.installs==0);
  Harness::Write(h.work.AppendASCII("update-bridge-capability"),session+"\nfalcon-v1\n");
  h.controller->RefreshInstallCapability();h.Pump();
  const auto verified=pen::update::verify_calls;
  if (invalid) pen::update::verify_error=pen::update::ArchiveError::kBinding;
  h.controller->InstallVerified(h.Installer());
  if (cancel) h.controller->Cancel();
  h.Pump();
  CHECK(pen::UpdateDownload::jobs.size()==1 && pen::update::verify_calls==verified+1);
  CHECK(h.installs==(!invalid && !cancel?1:0));
  CHECK(h.controller->snapshot().stage==(cancel?UpdateStage::kCancelled:
      invalid?UpdateStage::kFailed:UpdateStage::kInstalling));
  h.controller->InstallVerified(h.Installer());h.Pump();
  CHECK(pen::update::verify_calls==verified+1);
  command->RemoveSwitch("pen-session");
}
void PendingInstallCapability() {
  auto* command=base::CommandLine::ForCurrentProcess();
  const std::string session(32,'c');command->AppendSwitchASCII("pen-session",session);
  Harness h;h.Ready();h.controller->RefreshInstallCapability();h.Pump();
  CHECK(!h.controller->snapshot().install_available);
  Harness::Write(h.work.AppendASCII("update-bridge-capability"),session+"\nfalcon-v1\n");
  h.Advance(base::Seconds(1));
  CHECK(h.controller->snapshot().install_available);
  CHECK(base::DeleteFile(h.work.AppendASCII("update-bridge-capability")));
  h.controller->RefreshInstallCapability();h.Pump();
  for(int i=0;i<16;++i)h.Advance(base::Seconds(1));
  Harness::Write(h.work.AppendASCII("update-bridge-capability"),session+"\nfalcon-v1\n");
  h.Advance(base::Seconds(1));CHECK(!h.controller->snapshot().install_available);
  h.controller->RefreshInstallCapability();h.Pump();CHECK(h.controller->snapshot().install_available);
  command->RemoveSwitch("pen-session");
}
void ShutdownDuringVerification() {
  Harness h; h.Available(); auto job = h.Download();
  std::move(job->completion).Run(true, {});
  h.controller->Shutdown(); const auto before = h.history.size();
  h.Pump(); CHECK(h.installs == 0); CHECK(h.history.size() == before);
  CHECK(base::PathExists(job->path)); CHECK(pen::update::verify_saw_cancel);
}
void LaterAndFailureNotices() {
  Harness h; h.Available(); CHECK(h.controller->snapshot().notice);
  h.controller->Later(); CHECK(!h.controller->snapshot().notice);
  h.Available(); CHECK(!h.controller->snapshot().notice);
  auto job = h.Download();
  std::move(job->completion).Run(false, "https://private.invalid/NEVER_EMIT"); h.Pump();
  CHECK(h.controller->snapshot().message == "update_download_failed"); CHECK(h.installs == 0);
}
void ShutdownOldReplies() {
  Harness h; h.Ready(); h.Check();
  auto old = h.Network().Take(h.Only("/chromium/"));
  h.controller->Shutdown(); const auto before = h.history.size();
  std::move(old).Run(Response(200, "root"));
  h.controller->BrowserReady(); h.controller->Check(); h.controller->Cancel();
  h.Advance(base::Days(2)); CHECK(h.history.size() == before);
}
void ShutdownSilencesObserver() {
  Harness h; h.Ready(); h.Check();
  auto old = h.Network().Take(h.Only("/chromium/"));
  int notifications = 0;
  h.on_changed = base::BindRepeating([](Harness* target, int* notifications) {
    ++*notifications;
    // An observer must not be allowed to start more work during teardown.
    if (*notifications == 1) target->controller->Check();
  }, base::Unretained(&h), base::Unretained(&notifications));
  const auto before = h.history.size();
  h.controller->Shutdown(); h.controller->Shutdown();
  CHECK(notifications == 0); CHECK(h.history.size() == before);
  std::move(old).Run(Response(200, "root")); h.Advance(base::Days(2));
  CHECK(notifications == 0); CHECK(h.history.size() == before);
  CHECK(h.Pending().empty()); h.on_changed.Reset();
}
void CancelNotificationTeardown(bool destroy) {
  Harness h; h.Available(); auto job = h.Download();
  int notifications = 0;
  h.on_changed = base::BindRepeating([](Harness* target, bool destroy,
      int* notifications) {
    ++*notifications;
    if (*notifications != 1) return;
    CHECK(target->observed->snapshot().stage == UpdateStage::kCancelled);
    if (destroy) target->controller.reset();
    else target->controller->Shutdown();
  }, base::Unretained(&h), destroy, base::Unretained(&notifications));
  const auto before = h.history.size();
  h.controller->Cancel(); h.Pump();
  CHECK(notifications == 1); CHECK(h.history.size() == before + 1);
  CHECK(job->cancelled); CHECK(base::PathExists(job->path));
  CHECK(base::DirectoryExists(job->path.DirName()));
  std::string retained; CHECK(base::ReadFileToString(job->path,&retained)); CHECK(retained=="archive");
  job->progress.Run({99, 100}); std::move(job->completion).Run(true, {}); h.Pump();
  CHECK(notifications == 1); CHECK(h.history.size() == before + 1);
  CHECK(h.installs == 0); CHECK(pen::update::verify_calls == 0);
  h.on_changed.Reset();
}
void DestroyBeforeInitializationReply() {
  Harness h; CHECK(h.io->One()); h.controller.reset();
  const auto before = h.history.size(); h.Pump(); CHECK(h.history.size() == before);
}
void ServerIssueDeviceFree() {
  Harness h; h.Token(); h.Issue();
  CHECK(h.Queue().size() == 1);
  const auto id = h.Only("/api/logs");
  const auto& request = h.Network().requests.at(id);
  CHECK(request.bearer == std::string(40, 'A'));
  std::string body; CHECK(compression::GzipUncompress(request.gzip, &body));
  auto report = base::JSONReader::ReadDict(body, base::JSON_PARSE_RFC); CHECK(report);
  CHECK(report->size() == 4);
  CHECK(report->FindString("event_id")); CHECK(report->Find("time"));
  CHECK(*report->FindString("kind") == "server_issue");
  const auto* issues = report->FindList("issues"); CHECK(issues && issues->size() == 1);
  const auto& issue = issues->front().GetDict();
  CHECK(*issue.FindString("version") == "2.0.0");
  CHECK(*issue.FindString("reason") == "multiple_amr");
  CHECK(issue.FindInt("amr_count") == 2);
  CHECK(body.find(h.work.value()) == std::string::npos);
  CHECK(body.find(request.bearer) == std::string::npos);
  h.Reply("/api/logs", Response(201, R"({"ok":true})")); CHECK(h.Queue().empty());
}
void UploadRetry(int status) {
  Harness h; h.Token(); h.Issue();
  const auto first = h.Network().requests.at(h.Only("/api/logs")).gzip;
  const auto event = h.Queue().front().event_id;
  auto failure = Response(status, R"({"ok":false,"secret":"NEVER_EMIT"})");
  failure.headers = std::make_shared<net::HttpResponseHeaders>();
  failure.headers->fields["retry-after"] = "120";
  h.Reply("/api/logs", std::move(failure));
  auto queue = h.Queue(); CHECK(queue.size() == 1); CHECK(queue.front().event_id == event);
  CHECK(queue.front().attempts == 1); CHECK(queue.front().last_http_status == status);
  if (status == 401 || status == 404 || status == 413) {
    CHECK(!queue.front().automatic_retry); h.Advance(base::Hours(2));
    CHECK(h.Pending("/api/logs").empty());
  } else {
    CHECK(queue.front().automatic_retry);
    CHECK(queue.front().retry_after >= now + base::Seconds(120));
    h.Advance(queue.front().retry_after - now - base::Seconds(1));
    CHECK(h.Pending("/api/logs").empty());
    h.Advance(base::Seconds(1));
    CHECK(h.Network().requests.at(h.Only("/api/logs")).gzip == first);
    h.Reply("/api/logs", Response(201, R"({"ok":true})")); CHECK(h.Queue().empty());
  }
}
void InvalidUploadAck(int status, const std::string& body) {
  Harness h; h.Token(); h.Issue(); h.Reply("/api/logs", Response(status, body));
  const auto queue = h.Queue(); CHECK(queue.size() == 1); CHECK(queue.front().attempts == 1);
}
void QueueWithoutCredentials() {
  Harness h; h.Issue(); CHECK(h.Queue().size() == 1); CHECK(h.Pending("/api/logs").empty());
  h.Token("short"); h.controller->BrowserReady(); h.Pump(); CHECK(h.Pending("/api/logs").empty());
  h.Token(); h.controller->BrowserReady(); h.Pump(); CHECK(h.Pending("/api/logs").size() == 1);
}
void CancelUploadThenResume() {
  Harness h; h.Token(); h.Issue();
  const auto id = h.Only("/api/logs");
  h.controller->Cancel(); h.Pump(); CHECK(h.Network().requests.at(id).cancelled);
  h.controller->BrowserReady(); h.Pump();
  CHECK(h.Pending("/api/logs").size() == 1);
}
void CancelBeforeUploadPreparationReply() {
  Harness h; h.Issue(); CHECK(h.Queue().size() == 1); h.Token();
  h.controller->BrowserReady();
  // NextReport is queued but its callback has not run. Cancel owns this work
  // just as it owns the download-directory and archive-verifier replies.
  h.controller->Cancel(); h.Pump(); CHECK(h.Pending("/api/logs").empty());
  CHECK(h.Queue().size() == 1);
  h.controller->BrowserReady(); h.Pump(); CHECK(h.Pending("/api/logs").size() == 1);
}
void CancelBeforeUploadStatusReply() {
  Harness h; h.Token(); h.Issue();
  auto completed = h.Network().Take(h.Only("/api/logs"));
  std::move(completed).Run(Response(503, R"({"ok":false})"));
  h.controller->Cancel(); h.Pump();
  const auto queue = h.Queue(); CHECK(queue.size() == 1);
  CHECK(queue.front().attempts == 1);
  h.Advance(queue.front().retry_after - now);
  CHECK(h.Pending("/api/logs").empty());
}
void CancelBeforeIssueEnqueueReply(bool worker_finished) {
  Harness h; h.Token(); h.Ready(); h.Check();
  h.Reply("/chromium/", Response(200, "root"));
  pen::controller_listings["ambiguous"] = {true, {"a.amr", "b.amr"}};
  auto fetched = h.Network().Take(h.Only("/2.0.0/"));
  std::move(fetched).Run(Response(200, "ambiguous"));
  // Run the parser reply through CatalogComplete, leaving enqueue on IO.
  CHECK(h.ui->One()); CHECK(h.controller->snapshot().stage == UpdateStage::kCurrent);
  if (worker_finished) CHECK(h.io->One());
  h.controller->Cancel(); h.Pump();
  CHECK(h.controller->snapshot().stage == UpdateStage::kCancelled);
  CHECK(h.Queue().size() == 1);
  CHECK(h.Pending("/api/logs").empty());
  h.controller->BrowserReady(); h.Pump(); CHECK(h.Pending("/api/logs").size() == 1);
}
void UploadSurvivesIndependentCheck() {
  Harness h; h.Token(); h.Issue();
  const auto event = h.Queue().front().event_id;
  auto response = h.Network().Take(h.Only("/api/logs"));
  std::move(response).Run(Response(201, R"({"ok":true})"));
  h.controller->Check(); h.Pump();
  CHECK(h.controller->snapshot().stage == UpdateStage::kChecking);
  CHECK(h.Queue().empty()); CHECK(h.Pending("/api/logs").empty());
  CHECK(!event.empty()); CHECK(h.Pending("/chromium/").size() == 1);
}
void CancelledUploadOldResponseIgnored() {
  Harness h; h.Token(); h.Issue();
  auto stale = h.Network().Take(h.Only("/api/logs"));
  h.controller->Cancel(); h.controller->BrowserReady(); h.Pump();
  CHECK(h.Pending("/api/logs").size() == 1);
  std::move(stale).Run(Response(201, R"({"ok":true})")); h.Pump();
  CHECK(h.Queue().size() == 1); CHECK(h.Pending("/api/logs").size() == 1);
  h.Reply("/api/logs", Response(201, R"({"ok":true})")); CHECK(h.Queue().empty());
}
void ReentrantChanged(UpdateStage stage, bool destroy) {
  Harness h; h.Ready();
  if (stage != UpdateStage::kChecking) h.Available();
  std::shared_ptr<pen::UpdateDownload::Job> job;
  if (stage == UpdateStage::kVerifying || stage == UpdateStage::kInstalling)
    job = h.Download();
  bool acted = false;
  h.on_changed = base::BindRepeating([](Harness* target, UpdateStage at,
      bool destroy, bool* acted) {
    if (*acted || target->observed->snapshot().stage != at) return;
    *acted = true;
    if (destroy) target->controller.reset();
    else target->controller->Shutdown();
  }, base::Unretained(&h), stage, destroy, base::Unretained(&acted));
  if (stage == UpdateStage::kChecking) h.controller->Check();
  else if (stage == UpdateStage::kDownloading) h.controller->Download(h.Installer());
  else std::move(job->completion).Run(true, {});
  h.Pump(); CHECK(acted); CHECK(h.installs == 0);
  if (stage == UpdateStage::kChecking && !destroy) CHECK(h.Pending().empty());
  if (stage == UpdateStage::kDownloading) CHECK(pen::UpdateDownload::jobs.empty());
  if (stage == UpdateStage::kVerifying) CHECK(pen::update::verify_calls == 0);
  if (stage == UpdateStage::kInstalling) CHECK(base::PathExists(job->path));
  h.on_changed.Reset();
}
void DeviceQueueNeverAutoUploaded() {
  Harness h; h.Ready(); h.Token();
  pen::DiagnosticsQueue queue; CHECK(queue.Open(h.work.AppendASCII("diagnostics")));
  CHECK(queue.SetDeviceConsent(true, now));
  pen::DiagnosticsConsent consent; CHECK(queue.GetConsent(&consent));
  std::string event;
  base::DictValue snapshot; snapshot.Set("app_build", "1.0.0");
  CHECK(queue.EnqueueDevice(snapshot, {}, consent.epoch, now, &event) ==
        pen::DiagnosticsEnqueueResult::kQueued);
  h.controller->BrowserReady(); h.Pump(); CHECK(h.Pending("/api/logs").empty());
  CHECK(h.Queue().size() == 1); CHECK(h.Queue().front().kind == "device");
}
void ConfigureDeviceDiagnostics(Harness& h, bool guest = false) {
  pen::DiagnosticsInputs inputs;
  inputs.system_root = h.work.AppendASCII("no-device-fixture");
  inputs.cfg_path = h.work.AppendASCII("no-cfg-fixture");
  inputs.log_directory = h.work;
  inputs.engine_build = "150.0.7871.256";
  h.controller->ConfigureDiagnostics(std::move(inputs), guest);
  h.Pump();
}
void PrivacyAutomaticCheck() {
  Harness h(false);
  h.controller->SetPrivacyPolicy(false, false, true);
  h.controller->BrowserReady();
  h.Ready();
  h.Advance(base::Days(2));
  CHECK(h.Pending().empty());
  h.controller->SetPrivacyPolicy(false, true, true);
  h.Advance(base::Seconds(5));
  const auto id = h.Only("/chromium/");
  auto late = h.Network().Take(id);
  h.controller->SetPrivacyPolicy(false, false, true);
  CHECK(h.Network().requests.at(id).cancelled);
  h.Check();
  std::move(late).Run(Response(200, "root"));
  h.controller->SetPrivacyPolicy(true, true, true);
  h.Pump();
  CHECK(h.Pending("/2.0.0/").empty());
  h.Reply("/chromium/", Response(200, "root"));
  h.Reply("/2.0.0/", Response(200, "release"));
  h.Reply("release_note.md", Response(200, "notes"));
  auto job = h.Download();
  h.controller->SetPrivacyPolicy(false, true, true);
  h.controller->SetPrivacyPolicy(true, false, false);
  h.Advance(base::Days(2));
  CHECK(!job->cancelled && h.controller->snapshot().stage == UpdateStage::kDownloading);
  CHECK(h.Pending().empty());
}
void PrivacyStaleIssueWorker() {
  Harness h;
  h.Token();
  h.Ready();
  h.Check();
  h.Reply("/chromium/", Response(200, "root"));
  pen::controller_listings["ambiguous"] = {true, {"a.amr", "b.amr"}};
  auto fetched = h.Network().Take(h.Only("/2.0.0/"));
  std::move(fetched).Run(Response(200, "ambiguous"));
  CHECK(h.ui->One() && h.controller->snapshot().stage == UpdateStage::kCurrent);
  h.controller->SetPrivacyPolicy(true, true, true);
  h.controller->SetPrivacyPolicy(false, true, true);
  h.Pump();
  CHECK(h.Queue().empty() && h.Pending().empty());
  h.Issue();
  CHECK(h.Pending("/api/logs").size() == 1);
}
void PrivacyServerReports() {
  Harness h;
  h.Token();
  h.controller->SetPrivacyPolicy(false, false, true);
  h.Issue();
  auto id = h.Only("/api/logs");
  auto late = h.Network().Take(id);
  h.controller->SetPrivacyPolicy(false, false, false);
  CHECK(h.Network().requests.at(id).cancelled);
  std::move(late).Run(Response(503));
  h.Pump();
  CHECK(h.Queue().empty());
  h.Advance(base::Days(2));
  h.Issue();
  CHECK(h.Queue().empty() && h.Pending().empty());
  h.controller->SetPrivacyPolicy(false, false, true);
  h.Issue();
  h.Reply("/api/logs", Response(503));
  h.controller->SetPrivacyPolicy(true, false, true);
  h.Advance(base::Days(1));
  CHECK(h.Pending().empty() && h.Queue().size() == 1);
  h.controller->BrowserReady();
  h.controller->SetPrivacyPolicy(false, false, true);
  CHECK(h.io->One());
  h.controller->SetPrivacyPolicy(false, false, false);
  h.Pump();
  CHECK(h.Pending().empty() && h.Queue().empty());
}
void PrivacyStartup(bool guest) {
  Harness h(false);
  h.Ready();
  h.Token();
  pen::DiagnosticsQueue queue;
  CHECK(queue.Open(h.work.AppendASCII("diagnostics")));
  CHECK(queue.SetDeviceConsent(true, now));
  pen::DiagnosticsConsent consent;
  CHECK(queue.GetConsent(&consent));
  std::string server, device;
  CHECK(queue.EnqueueServerIssues({{"2.0.0", "multiple_amr", 2, 0}}, now, &server) ==
        pen::DiagnosticsEnqueueResult::kQueued);
  base::DictValue snapshot;
  snapshot.Set("app_build", "1.0.0");
  CHECK(queue.EnqueueDevice(snapshot, {pen::DeviceReportTrigger::kAutomatic},
      consent.epoch, now, &device) == pen::DiagnosticsEnqueueResult::kQueued);
  if (guest) h.controller->SetPrivacyPolicy(false, false, false);
  ConfigureDeviceDiagnostics(h, guest);
  h.controller->BrowserReady();
  CHECK(!h.controller->diagnostics().busy);
  h.Advance(base::Seconds(30));
  h.Issue();
  CHECK(h.Pending().empty() && h.Queue().size() == 2);
  if (guest) {
    h.controller->SetPrivacyPolicy(false, false, true);
    h.Advance(base::Seconds(2));
    CHECK(h.Pending().empty() && h.Queue().size() == 2);
    return;
  }
  h.controller->SetPrivacyPolicy(true, false, false);
  h.Pump();
  CHECK(h.Queue().size() == 1 && h.Queue().front().event_id == device);
  CHECK(h.Pending().empty());
  pen::DiagnosticsQueueTestPeer::Collect(*h.controller);
  h.Pump();
  const auto manual = h.Only("/api/logs");
  h.controller->SetPrivacyPolicy(true, true, true);
  CHECK(!h.Network().requests.at(manual).cancelled);
  h.Reply("/api/logs", Response(201, R"({"ok":true})"));
  CHECK(h.Queue().size() == 1 && h.Queue().front().event_id == device);
  h.controller->SetPrivacyPolicy(false, false, false);
  CHECK(h.controller->diagnostics().busy);
  h.controller->SetPrivacyPolicy(true, false, false);
  h.Pump();
  CHECK(!h.controller->diagnostics().busy && h.Pending().empty());
  h.controller->SetPrivacyPolicy(false, false, false);
  h.Pump();
  auto id = h.Only("/api/logs");
  h.controller->SetPrivacyPolicy(false, false, true);
  CHECK(!h.Network().requests.at(id).cancelled);
  h.controller->SetPrivacyPolicy(true, false, true);
  CHECK(h.Network().requests.at(id).cancelled);
  h.Advance(base::Days(1));
  CHECK(h.Pending().empty() && h.Queue().front().event_id == device);
  pen::DiagnosticsConsent after;
  CHECK(queue.GetConsent(&after) && after.enabled && after.epoch == consent.epoch);
}
void ConfirmedManualDeviceUploadAndRevoke() {
  Harness h; h.Ready(); h.Token(); ConfigureDeviceDiagnostics(h);
  pen::DiagnosticsQueueTestPeer::Collect(*h.controller); h.Pump();
  CHECK(h.Queue().empty()); // No collection/send before successful presentation.
  h.controller->BrowserReady(); h.Pump();
  CHECK(!h.controller->diagnostics().enabled && h.Queue().empty());
  pen::DiagnosticsQueueTestPeer::Collect(*h.controller); h.Pump();
  CHECK(h.Queue().size() == 1 && !h.controller->diagnostics().enabled);
  const auto request = h.Only("/api/logs");
  const auto body = h.Network().requests.at(request).gzip;
  auto late = h.Network().Take(request);
  pen::DiagnosticsQueueTestPeer::Consent(*h.controller, false); h.Pump();
  CHECK(h.Network().requests.at(request).cancelled && h.Queue().empty());
  std::move(late).Run(Response(201, R"({"ok":true})")); h.Pump();
  CHECK(h.Queue().empty() && h.Pending("/api/logs").empty());
  pen::DiagnosticsQueueTestPeer::Collect(*h.controller); h.Pump();
  CHECK(h.Queue().size() == 1 && h.Network().requests.at(h.Only("/api/logs")).gzip != body);
  const auto retry_body = h.Network().requests.at(h.Only("/api/logs")).gzip;
  h.Reply("/api/logs", Response(503));
  h.controller->RetryDiagnostics(); h.Pump();
  CHECK(h.Network().requests.at(h.Only("/api/logs")).gzip == retry_body);
  h.Reply("/api/logs", Response(201, R"({"ok":true})"));
  CHECK(h.Queue().empty());
}
void RevokeBeforeDeviceCollectionWorker() {
  Harness h; h.Ready(); ConfigureDeviceDiagnostics(h);
  h.controller->BrowserReady(); h.Pump();
  pen::DiagnosticsQueueTestPeer::Collect(*h.controller);
  pen::DiagnosticsQueueTestPeer::Consent(*h.controller, false);
  h.Pump();
  CHECK(h.Queue().empty() && !h.controller->diagnostics().enabled);
}
void GuestManualOnlyAndShutdownClears() {
  Harness h; h.Ready(); h.Token(); ConfigureDeviceDiagnostics(h, true);
  pen::DiagnosticsQueueTestPeer::Consent(*h.controller, true); h.Pump();
  CHECK(!h.controller->diagnostics().enabled);
  h.controller->BrowserReady(); h.Pump();
  CHECK(h.Pending("/api/logs").empty());
  pen::DiagnosticsQueueTestPeer::Collect(*h.controller); h.Pump();
  const auto request = h.Only("/api/logs");
  std::string raw;
  CHECK(compression::GzipUncompress(h.Network().requests.at(request).gzip, &raw));
  auto report = base::JSONReader::ReadDict(raw, base::JSON_PARSE_RFC);
  CHECK(report && report->FindBool("guest_ephemeral").value_or(false));
  CHECK(*report->FindString("trigger") == "manual");
  h.controller->Shutdown(); h.Pump();
  CHECK(h.Network().requests.at(request).cancelled && h.Queue().empty());
}
void DiagnosticsWithoutTokenDoesNotDisableUpdates() {
  Harness h; h.Ready(); ConfigureDeviceDiagnostics(h);
  h.controller->BrowserReady(); h.Pump(); pen::DiagnosticsQueueTestPeer::Collect(*h.controller); h.Pump();
  CHECK(h.Queue().size() == 1 && h.Pending("/api/logs").empty());
  CHECK(h.controller->diagnostics().loaded && !h.controller->diagnostics().upload_configured);
  h.Check(); h.Reply("/chromium/", Response(200, "empty"));
  CHECK(h.controller->snapshot().stage == UpdateStage::kCurrent);
}
void LauncherDiagnosticsShareManualTask() {
  const std::string session(32,'a');
  base::CommandLine::ForCurrentProcess()->AppendSwitchASCII("pen-session",session);
  Harness h;h.Ready();
  auto host=[&](std::string request,std::string manual,std::string owner=std::string()) {
    if(owner.empty())owner=session;
    Harness::Write(h.work.AppendASCII("launcher-diagnostics-status"),owner+"\n"+
      "{\"request\":\""+request+"\",\"consent\":\"off\",\"uploadConfigured\":true,"
      "\"logStorageError\":false,\"consentStorageError\":false,\"logBytes\":12345,"
      "\"manualStatus\":\""+manual+"\"}");
  };
  host("","1234abcd:uploading:1:0");
  ConfigureDeviceDiagnostics(h);
  CHECK(h.controller->diagnostics().launcher_loaded);
  CHECK(h.controller->diagnostics().log_bytes==12345);
  CHECK(h.controller->diagnostics().manual_status=="1234abcd:uploading:1:0");
  h.controller->CancelManualDiagnostics();h.Pump();
  std::string request;
  CHECK(base::ReadFileToString(h.work.AppendASCII("launcher-diagnostics-request"),&request));
  pen::launch_ui::Request decoded;CHECK(pen::launch_ui::Decode(request,decoded));
  CHECK(decoded.session==session && decoded.action=="cancelManual");
  CHECK(h.controller->diagnostics().busy);
  h.controller->SendRuntimeLogs();h.Pump();
  std::string duplicate;CHECK(base::ReadFileToString(h.work.AppendASCII("launcher-diagnostics-request"),&duplicate));
  CHECK(request==duplicate);
  host(decoded.id,"1234abcd:cancelled:1:0");
  h.controller->RefreshDiagnostics();h.Pump();
  CHECK(!h.controller->diagnostics().busy);
  h.controller->SetPrivacyPolicy(true, false, false);
  h.controller->SendRuntimeLogs();h.Pump();
  CHECK(base::ReadFileToString(h.work.AppendASCII("launcher-diagnostics-request"),&request));
  CHECK(pen::launch_ui::Decode(request,decoded) && decoded.action=="manualUpload");
  CHECK(h.Pending("/api/logs").empty() && h.Queue().empty()); // Only the existing host worker performs the upload.
  host(decoded.id,"1234abcd:success:1:201",std::string(32,'b'));
  h.controller->RefreshDiagnostics();h.Pump();
  CHECK(!h.controller->diagnostics().launcher_loaded); // A foreign session cannot acknowledge the command.
}
void LauncherDiagnosticsGuestCannotEnable() {
  base::CommandLine::ForCurrentProcess()->AppendSwitchASCII("pen-session",std::string(32,'a'));
  Harness h;h.Ready();ConfigureDeviceDiagnostics(h,true);
  h.controller->SetLauncherDiagnosticsConsent(true);h.Pump();
  CHECK(!base::PathExists(h.work.AppendASCII("launcher-diagnostics-request")));
}
void LauncherDiagnosticsShutdownBeforeDisk() {
  const std::string session(32,'a');
  base::CommandLine::ForCurrentProcess()->AppendSwitchASCII("pen-session",session);
  Harness h;h.Ready();
  Harness::Write(h.work.AppendASCII("launcher-diagnostics-status"),session+"\n{\"consent\":\"off\"}");
  ConfigureDeviceDiagnostics(h);
  h.controller->SendRuntimeLogs();
  h.controller->Shutdown();h.Pump();
  CHECK(!base::PathExists(h.work.AppendASCII("launcher-diagnostics-request")));
}
void DiagnosticsNotificationTeardown(bool automatic, bool destroy) {
  Harness h; h.Ready(); h.Token(); ConfigureDeviceDiagnostics(h);
  if (!automatic) { h.controller->BrowserReady(); h.Pump(); }
  unsigned callbacks = 0;
  h.on_changed = base::BindRepeating([](Harness* target, bool destroy,
      unsigned* callbacks) {
    if (!target->controller || !target->controller->diagnostics().busy) return;
    ++*callbacks;
    if (destroy) target->controller.reset();
    else target->controller->Shutdown();
  }, base::Unretained(&h), destroy, base::Unretained(&callbacks));
  if (automatic) h.controller->BrowserReady();
  else pen::DiagnosticsQueueTestPeer::Collect(*h.controller);
  h.Pump();
  CHECK(callbacks == 1);
  if (destroy) CHECK(!pen::ServiceNetwork::instance);
  else CHECK(h.Pending().empty());
  CHECK(h.Queue().empty());
  h.on_changed.Reset();
}
void LiveGuestReportNotPurged() {
  Harness h; h.Ready(); h.Token(); h.controller->BrowserReady(); h.Pump();
  pen::DiagnosticsQueue queue; CHECK(queue.Open(h.work.AppendASCII("diagnostics")));
  CHECK(queue.SetDeviceConsent(true, now));
  pen::DiagnosticsConsent consent; CHECK(queue.GetConsent(&consent));
  std::string event;
  base::DictValue snapshot; snapshot.Set("app_build", "1.0.0");
  CHECK(queue.EnqueueDevice(snapshot, {pen::DeviceReportTrigger::kManual, true},
      consent.epoch, now, &event) == pen::DiagnosticsEnqueueResult::kQueued);
  h.controller->BrowserReady(); h.Pump();
  std::vector<pen::PendingDiagnostics> pending;
  CHECK(queue.List(now, &pending));
  CHECK(pending.size() == 1); CHECK(pending.front().event_id == event);
  h.Issue(); h.Reply("/api/logs", Response(201, R"({"ok":true})"));
  // Do not call Harness::Queue here: reopening a queue is intentionally the
  // crash-left Guest cleanup boundary. Inspect the live owner instead.
  CHECK(queue.List(now, &pending)); CHECK(pending.size() == 1);
  CHECK(pending.front().event_id == event); CHECK(pending.front().guest_ephemeral);
}
int OpenDescriptorsFor(const base::FilePath& path) {
  DIR* directory = opendir("/proc/self/fd"); CHECK(directory);
  int count = 0;
  while (const auto* entry = readdir(directory)) {
    base::FilePath destination;
    if (base::ReadSymbolicLink(base::FilePath("/proc/self/fd").AppendASCII(entry->d_name),
                              &destination) && destination == path) ++count;
  }
  CHECK(closedir(directory) == 0); return count;
}
void StorageDeletionPostedToIO() {
  Harness h; h.Ready(); h.Token(); h.controller->BrowserReady(); h.Pump();
  const auto lock = h.work.AppendASCII("diagnostics/lock");
  CHECK(OpenDescriptorsFor(lock) == 1);
  h.controller.reset();
  CHECK(OpenDescriptorsFor(lock) == 1);
  while (h.ui->One()) {}
  CHECK(OpenDescriptorsFor(lock) == 1);
  h.Pump(); CHECK(OpenDescriptorsFor(lock) == 0);
}
void IssueDedup24Hours() {
  Harness h; h.Token(); h.Issue();
  h.Reply("/api/logs", Response(201, R"({"ok":true})")); CHECK(h.Queue().empty());
  h.Issue(); CHECK(h.Queue().empty()); CHECK(h.Pending("/api/logs").empty());
  h.Advance(base::Hours(23)); h.Issue(); CHECK(h.Queue().empty());
  h.Advance(base::Hours(1)); h.Issue(); CHECK(h.Queue().size() == 1);
  CHECK(h.Pending("/api/logs").size() == 1);
}
void NoteIssue(const std::string& kind) {
  Harness h; h.Ready(); h.Check();
  h.Reply("/chromium/", Response(200, "root"));
  if (kind == "missing") {
    pen::controller_listings["missing"] = {true, {"browser.amr"}};
    h.Reply("/2.0.0/", Response(200, "missing"));
  } else {
    h.Reply("/2.0.0/", Response(200, "release"));
    if (kind == "failed") h.Reply("release_note.md", Response(503, "NEVER_EMIT"));
    else if (kind == "nul") h.Reply("release_note.md", Response(200, std::string("x\0y", 3)));
    else if (kind == "utf8") h.Reply("release_note.md", Response(200, std::string(1, '\xff')));
    else h.Reply("release_note.md", Response(200, " \t\r\n"));
  }
  CHECK(h.controller->snapshot().stage == UpdateStage::kAvailable);
  CHECK(h.controller->snapshot().notes.empty());
  const auto queue = h.Queue(); CHECK(queue.size() == 1);
  const auto report = h.Report(queue.front().event_id);
  const auto* issues = report.FindList("issues"); CHECK(issues && issues->size() == 1);
  const auto expected = "release_note_" + (kind == "missing" || kind == "empty" ? kind : "failed");
  CHECK(*issues->front().GetDict().FindString("reason") == expected);
}
void PublishingZeroArchiveQuiet() {
  Harness h; h.Ready(); h.Check();
  h.Reply("/chromium/", Response(200, "root"));
  pen::controller_listings["publishing"] = {true, {"release_note.md"}};
  h.Reply("/2.0.0/", Response(200, "publishing"));
  CHECK(h.controller->snapshot().stage == UpdateStage::kCurrent);
  CHECK(h.Queue().empty()); CHECK(h.Pending().empty());
}
void HighestAmbiguousFallsBack() {
  Harness h; h.Ready(); h.Check();
  pen::controller_listings["many"] = {true, {"1.0.0/", "2.0.0/", "3.0.0/", "4.0.0/"}};
  pen::controller_listings["ambiguous"] = {true, {"a.amr", "b.amr"}};
  h.Reply("/chromium/", Response(200, "many"));
  h.Reply("/4.0.0/", Response(200, "ambiguous"));
  h.Reply("/3.0.0/", Response(200, "release"));
  h.Reply("/3.0.0/release_note.md", Response(200, "release three"));
  h.Reply("/2.0.0/", Response(200, "release"));
  h.Reply("/2.0.0/release_note.md", Response(200, "release two"));
  CHECK(h.controller->snapshot().target == "3.0.0");
  const auto& notes = h.controller->snapshot().notes;
  CHECK(notes.size() == 2); CHECK(notes[0].version.ToString() == "3.0.0");
  CHECK(notes[1].version.ToString() == "2.0.0");
  CHECK(notes[0].text == "release three"); CHECK(notes[1].text == "release two");
  CHECK(h.Pending().empty()); CHECK(h.Queue().size() == 1);
}
void IssuesBoundedTo16() {
  Harness h; h.Ready(); h.Check();
  std::vector<std::string> versions;
  for (int i = 2; i <= 21; ++i) versions.push_back(base::NumberToString(i) + ".0.0/");
  pen::controller_listings["many"] = {true, std::move(versions)};
  pen::controller_listings["ambiguous"] = {true, {"a.amr", "b.amr"}};
  h.Reply("/chromium/", Response(200, "many"));
  for (int i = 21; i >= 2; --i)
    h.Reply("/" + base::NumberToString(i) + ".0.0/", Response(200, "ambiguous"));
  CHECK(h.controller->snapshot().stage == UpdateStage::kCurrent);
  const auto queue = h.Queue(); CHECK(queue.size() == 1);
  const auto report = h.Report(queue.front().event_id);
  CHECK(report.FindList("issues")->size() == 16);
}

struct Case { const char* name; void (*run)(); };
const Case cases[] = {
  {"privacy_automatic_check", PrivacyAutomaticCheck},
  {"privacy_server_reports", PrivacyServerReports},
  {"privacy_stale_issue_worker", PrivacyStaleIssueWorker},
  {"privacy_startup", [] { PrivacyStartup(false); }},
  {"privacy_guest", [] { PrivacyStartup(true); }},
  {"launcher_diagnostics_shared_manual_task", LauncherDiagnosticsShareManualTask},
  {"launcher_diagnostics_guest_cannot_enable", LauncherDiagnosticsGuestCannotEnable},
  {"launcher_diagnostics_shutdown_before_disk", LauncherDiagnosticsShutdownBeforeDisk},
  {"test_channel_isolation", TestChannelIsolation},
  {"test_persisted_channel", TestPersistedChannel},
  {"deferred_manual_check", DeferredManualCheck},
  {"ready_delay_manual_bypass", ReadyDelayAndManualBypass},
  {"daily_throttle_recent", [] { DailyThrottle(-23); }},
  {"daily_throttle_exact_day", [] { DailyThrottle(-24); }},
  {"daily_throttle_small_clock_rollback", [] { DailyThrottle(23); }},
  {"daily_throttle_large_clock_rollback", [] { DailyThrottle(25); }},
  {"daily_same_session", DailySameSession},
  {"daily_rescheduled_after_throttle", DailyRescheduledAfterThrottle},
  {"daily_rescheduled_after_failure", DailyRescheduledAfterFailure},
  {"cancel_ready_timer", CancelReadyTimer},
  {"cancel_deferred_manual", CancelDeferredManual},
  {"old_root_callback", OldRootCallback},
  {"old_root_parser_reply", [] { OldParserReply(false); }},
  {"old_release_parser_reply", [] { OldParserReply(true); }},
  {"old_note_callback", OldNoteCallback},
  {"root_parser_failure", [] { ParserFailure(false); }},
  {"release_parser_failure", [] { ParserFailure(true); }},
  {"empty_catalog_is_current", [] { EmptyCatalogAndReleaseBound(false); }},
  {"catalog_over_64_releases_rejected", [] { EmptyCatalogAndReleaseBound(true); }},
  {"older_directory_failure_keeps_update", OlderDirectoryFailureKeepsUpdate},
  {"check_deadline_old_reply", [] { CheckDeadlineAndOldReply(false); }},
  {"check_deadline_fetch_rejected", [] { CheckDeadlineAndOldReply(true); }},
  {"deadline_late_root_parser", [] { DeadlineLateParser(false); }},
  {"deadline_late_release_parser", [] { DeadlineLateParser(true); }},
  {"initialization_failure_retry", InitializeFailureAndRetry},
  {"wrong_app_metadata_rejected", [] { InvalidMetadata(false); }},
  {"symlink_metadata_rejected", [] { InvalidMetadata(true); }},
  {"download_cancel_old_callbacks", DownloadCancelAndOldCallbacks},
  {"cancel_before_download_directory_reply", CancelBeforeDownloadDirectoryReply},
  {"cancel_before_verification_worker", [] { VerifyCancelled(false); }},
  {"cancel_after_verification_worker", [] { VerifyCancelled(true); }},
  {"failed_handoff_retains_archive", FailedHandoffRetainsArchive},
  {"verified_receipt_stable", [] { VerifiedReceipt(false,false,false); }},
  {"verified_receipt_test", [] { VerifiedReceipt(true,false,false); }},
  {"verified_receipt_storage_error", [] { VerifiedReceipt(false,true,false); }},
  {"verified_receipt_cancelled", [] { VerifiedReceipt(false,false,true); }},
  {"verified_receipt_without_installer", [] { VerifiedReceipt(false,false,false,true); }},
  {"invalid_archive_never_installs", InvalidArchiveNeverInstalls},
  {"unavailable_installer_retains_archive", UnavailableInstallerRetainsArchive},
  {"late_install_capability", LateInstallCapability},
  {"pending_install_capability_bounded_retry", PendingInstallCapability},
  {"retry_verified_install", [] { RetryVerifiedInstall(false,false); }},
  {"retry_verified_install_rechecks_archive", [] { RetryVerifiedInstall(true,false); }},
  {"retry_verified_install_cancelled", [] { RetryVerifiedInstall(false,true); }},
  {"shutdown_during_verification", ShutdownDuringVerification},
  {"later_and_failure_notices", LaterAndFailureNotices},
  {"shutdown_old_replies", ShutdownOldReplies},
  {"shutdown_silences_observer", ShutdownSilencesObserver},
  {"shutdown_from_cancel_notification", [] { CancelNotificationTeardown(false); }},
  {"destroy_from_cancel_notification", [] { CancelNotificationTeardown(true); }},
  {"destroy_before_initialization_reply", DestroyBeforeInitializationReply},
  {"server_issue_device_free", ServerIssueDeviceFree},
  {"upload_retry_429", [] { UploadRetry(429); }},
  {"upload_retry_503", [] { UploadRetry(503); }},
  {"upload_park_401", [] { UploadRetry(401); }},
  {"upload_park_404", [] { UploadRetry(404); }},
  {"upload_park_413", [] { UploadRetry(413); }},
  {"upload_rejects_200_ok", [] { InvalidUploadAck(200, R"({"ok":true})"); }},
  {"upload_rejects_201_false", [] { InvalidUploadAck(201, R"({"ok":false})"); }},
  {"upload_rejects_malformed_ack", [] { InvalidUploadAck(201, "not json"); }},
  {"queue_without_credentials", QueueWithoutCredentials},
  {"cancel_upload_then_resume", CancelUploadThenResume},
  {"cancel_before_upload_preparation_reply", CancelBeforeUploadPreparationReply},
  {"cancel_before_upload_status_reply", CancelBeforeUploadStatusReply},
  {"cancel_before_issue_enqueue_worker", [] { CancelBeforeIssueEnqueueReply(false); }},
  {"cancel_after_issue_enqueue_worker", [] { CancelBeforeIssueEnqueueReply(true); }},
  {"upload_survives_independent_check", UploadSurvivesIndependentCheck},
  {"cancelled_upload_old_response_ignored", CancelledUploadOldResponseIgnored},
  {"shutdown_from_checking_notification", [] { ReentrantChanged(UpdateStage::kChecking, false); }},
  {"destroy_from_checking_notification", [] { ReentrantChanged(UpdateStage::kChecking, true); }},
  {"shutdown_from_downloading_notification", [] { ReentrantChanged(UpdateStage::kDownloading, false); }},
  {"destroy_from_downloading_notification", [] { ReentrantChanged(UpdateStage::kDownloading, true); }},
  {"shutdown_from_verifying_notification", [] { ReentrantChanged(UpdateStage::kVerifying, false); }},
  {"destroy_from_verifying_notification", [] { ReentrantChanged(UpdateStage::kVerifying, true); }},
  {"shutdown_from_installing_notification", [] { ReentrantChanged(UpdateStage::kInstalling, false); }},
  {"destroy_from_installing_notification", [] { ReentrantChanged(UpdateStage::kInstalling, true); }},
  {"device_queue_never_auto_uploaded", DeviceQueueNeverAutoUploaded},
  {"confirmed_manual_device_upload_and_revoke", ConfirmedManualDeviceUploadAndRevoke},
  {"revoke_before_device_collection_worker", RevokeBeforeDeviceCollectionWorker},
  {"guest_manual_only_and_shutdown_clears", GuestManualOnlyAndShutdownClears},
  {"diagnostics_without_token_preserves_updates", DiagnosticsWithoutTokenDoesNotDisableUpdates},
  {"shutdown_from_ready_diagnostics_notification", [] { DiagnosticsNotificationTeardown(true, false); }},
  {"destroy_from_ready_diagnostics_notification", [] { DiagnosticsNotificationTeardown(true, true); }},
  {"shutdown_from_manual_diagnostics_notification", [] { DiagnosticsNotificationTeardown(false, false); }},
  {"destroy_from_manual_diagnostics_notification", [] { DiagnosticsNotificationTeardown(false, true); }},
  {"live_guest_report_not_purged", LiveGuestReportNotPurged},
  {"storage_deletion_posted_to_io", StorageDeletionPostedToIO},
  {"issue_dedup_24_hours", IssueDedup24Hours},
  {"missing_note_issue", [] { NoteIssue("missing"); }},
  {"empty_note_issue", [] { NoteIssue("empty"); }},
  {"failed_note_issue", [] { NoteIssue("failed"); }},
  {"nul_note_issue", [] { NoteIssue("nul"); }},
  {"utf8_note_issue", [] { NoteIssue("utf8"); }},
  {"publishing_zero_archive_quiet", PublishingZeroArchiveQuiet},
  {"highest_ambiguous_falls_back", HighestAmbiguousFallsBack},
  {"issues_bounded_to_16", IssuesBoundedTo16},
};
}  // namespace

int main(int argc, char** argv) {
  CHECK(argc == 2);
  base::CommandLine::Init(argc,argv);
  if (std::string_view(argv[1]) == "--list") {
    for (const auto& test : cases) std::puts(test.name);
    return 0;
  }
  base::subtle::ScopedTimeClockOverrides clocks(&Now, &Ticks, nullptr);
  for (const auto& test : cases) {
    if (std::string_view(argv[1]) != test.name) continue;
    std::printf("RUN %s\n", test.name); std::fflush(stdout);
    test.run();
    std::printf("PASS %s\n", test.name);
    return 0;
  }
  return 2;
}
