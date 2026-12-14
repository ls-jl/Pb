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
#include "../embedder/pen_diagnostics.h"

#include <sys/stat.h>
#include <unistd.h>

#include <cmath>
#include <memory>
#include <string>
#include <utility>
#include <vector>

#include "base/check.h"
#include "base/files/file_util.h"
#include "base/files/scoped_temp_dir.h"
#include "base/json/json_reader.h"
#include "base/json/json_writer.h"
#include "testing/gtest/include/gtest/gtest.h"
#include "third_party/zlib/google/compression_utils.h"

namespace pen {
namespace {

std::string Json(const base::DictValue& value) {
  std::string bytes;
  CHECK(base::JSONWriter::Write(value, &bytes));
  return bytes;
}

base::DictValue Parse(const std::string& bytes) {
  auto value = base::JSONReader::Read(bytes, base::JSON_PARSE_RFC);
  CHECK(value && value->is_dict());
  return std::move(*value).TakeDict();
}

base::DictValue Device() {
  base::DictValue snapshot;
  snapshot.Set("app_build", "1.2.3");
  snapshot.Set("engine_build", "150.0.7871.256");
  base::ListValue events;
  events.Append("gpu_timeout");
  snapshot.Set("kernel_events", std::move(events));
  return snapshot;
}

ServerIssue Problem(std::string reason = "multiple_amr") {
  return {"2.3.4", std::move(reason), 2, 200};
}
std::string Hex(const std::string& value) {
  const char digits[] = "0123456789abcdef";
  std::string out;
  for (char character : value) {
    const auto c = static_cast<unsigned char>(character);
    out += digits[c >> 4]; out += digits[c & 15];
  }
  return out;
}
std::string Bundle(const std::string& receipt, const std::string& app,
                   base::Time time) {
  base::DictValue value;
  value.Set("schema", 1); value.Set("receipt_time", time.InSecondsFSinceUnixEpoch());
  value.Set("receipt", Hex(receipt)); value.Set("app", Hex(app)); value.Set("weston", "");
  return Json(value);
}

class DiagnosticsTest : public testing::Test {
 protected:
  void SetUp() override {
    ASSERT_TRUE(temp_.CreateUniqueTempDir());
    path_ = temp_.GetPath().Append("queue");
    queue_ = std::make_unique<DiagnosticsQueue>();
    ASSERT_TRUE(queue_->Open(path_));
    now_ = base::Time::FromSecondsSinceUnixEpoch(
        std::floor(base::Time::Now().InSecondsFSinceUnixEpoch()));
    ASSERT_TRUE(queue_->GetConsent(&consent_));
  }

  void Enable() {
    ASSERT_TRUE(queue_->SetDeviceConsent(true, now_));
    ASSERT_TRUE(queue_->GetConsent(&consent_));
    ASSERT_TRUE(consent_.enabled);
  }

  DiagnosticsEnqueueResult Enqueue(base::DictValue snapshot = Device(),
                                    DeviceReportOptions options = {}) {
    return queue_->EnqueueDevice(snapshot, options, consent_.epoch, now_, &id_);
  }

  base::DictValue Report(const std::string& id) {
    std::string gzip, raw;
    CHECK(queue_->ReadGzip(id, now_, &gzip));
    CHECK(compression::GzipUncompress(gzip, &raw));
    return Parse(raw);
  }

  base::DictValue State() {
    std::string raw;
    CHECK(base::ReadFileToString(path_.Append("state.json"), &raw));
    return Parse(raw);
  }

  void WriteState(const base::DictValue& state) {
    ASSERT_TRUE(base::WriteFile(path_.Append("state.json"), Json(state)));
  }

  std::vector<PendingDiagnostics> Pending() {
    std::vector<PendingDiagnostics> pending;
    EXPECT_TRUE(queue_->List(now_, &pending));
    return pending;
  }

  base::FilePath Body(const std::string& id) { return path_.Append(id + ".json.gz"); }
  base::ScopedTempDir temp_;
  base::FilePath path_;
  std::unique_ptr<DiagnosticsQueue> queue_;
  base::Time now_;
  DiagnosticsConsent consent_;
  std::string id_;
};

TEST_F(DiagnosticsTest, ConsentDefaultsOffAndInvalidEpochIsRejected) {
  EXPECT_FALSE(consent_.enabled);
  EXPECT_FALSE(consent_.epoch.empty());
  EXPECT_EQ(DiagnosticsEnqueueResult::kConsentRequired, Enqueue());
  EXPECT_TRUE(Pending().empty());
  EXPECT_EQ(DiagnosticsEnqueueResult::kInvalid,
      queue_->EnqueueDevice(Device(), {}, "", now_, &id_));
}

TEST_F(DiagnosticsTest, ConfirmedManualDoesNotEnableGlobalConsentAndRevocationInvalidatesIt) {
  DeviceReportOptions options;
  options.confirmed = true;
  EXPECT_EQ(DiagnosticsEnqueueResult::kQueued, Enqueue(Device(), options));
  DiagnosticsConsent current;
  ASSERT_TRUE(queue_->GetConsent(&current));
  EXPECT_FALSE(current.enabled);
  EXPECT_EQ(consent_.epoch, current.epoch);
  EXPECT_EQ(1u, Pending().size());
  EXPECT_EQ("manual", *Report(id_).FindString("trigger"));
  ASSERT_TRUE(queue_->Revoke(now_));
  EXPECT_TRUE(Pending().empty());
  EXPECT_EQ(DiagnosticsEnqueueResult::kConsentChanged, Enqueue(Device(), options));
}

TEST_F(DiagnosticsTest, PreviousReceiptDedupSurvivesSuccessClearAndConsentEpochChange) {
  Enable();
  DeviceReportOptions options;
  options.trigger = DeviceReportTrigger::kAutomatic;
  options.previous_receipt = std::string(64, 'A');
  ASSERT_EQ(DiagnosticsEnqueueResult::kQueued, Enqueue(Device(), options));
  ASSERT_TRUE(queue_->Success(id_, now_));
  ASSERT_TRUE(queue_->ClearPending(now_));
  ASSERT_TRUE(queue_->Revoke(now_));
  Enable();
  now_ += base::Hours(2);
  EXPECT_EQ(DiagnosticsEnqueueResult::kThrottled, Enqueue(Device(), options));
  EXPECT_TRUE(Pending().empty());
}

TEST_F(DiagnosticsTest, ServerReportHasExactlyIndependentSchema) {
  auto report = BuildServerIssueReport({Problem()}, now_);
  ASSERT_EQ(4u, report.size());
  EXPECT_TRUE(report.contains("event_id"));
  EXPECT_TRUE(report.contains("time"));
  EXPECT_EQ("server_issue", *report.FindString("kind"));
  ASSERT_EQ(1u, report.FindList("issues")->size());
  const auto& issue = report.FindList("issues")->front().GetDict();
  EXPECT_EQ(4u, issue.size());
  EXPECT_EQ("2.3.4", *issue.FindString("version"));
  for (auto key : {"device", "app_build", "session", "epoch", "guest_ephemeral", "profile"})
    EXPECT_FALSE(report.contains(key));
  EXPECT_EQ(DiagnosticsEnqueueResult::kQueued,
      queue_->EnqueueServerIssues({Problem()}, now_, &id_));
  EXPECT_EQ(4u, Report(id_).size());
}

TEST_F(DiagnosticsTest, ServerReasonCodesAndUntrustedVersions) {
  for (auto reason : {"multiple_amr", "release_note_missing", "release_note_empty",
                      "release_note_failed", "invalid_amr"}) {
    auto p = Problem(reason);
    p.version = "https://private.test/?token=NEVER_EMIT";
    auto report = BuildServerIssueReport({p}, now_);
    ASSERT_FALSE(report.empty());
    EXPECT_EQ("unknown", *report.FindList("issues")->front().GetDict().FindString("version"));
    EXPECT_EQ(std::string::npos, Json(report).find("NEVER_EMIT"));
  }
  EXPECT_TRUE(BuildServerIssueReport({Problem("untrusted reason")}, now_).empty());
  EXPECT_TRUE(BuildServerIssueReport({}, now_).empty());
  EXPECT_TRUE(BuildServerIssueReport(std::vector<ServerIssue>(17, Problem()), now_).empty());
}

TEST_F(DiagnosticsTest, ReportsProjectUnknownFieldsAndNeverEchoUntrustedLogText) {
  auto device = Device();
  device.Set("session", "PRIVATE_SESSION");
  device.Set("hostname", "PRIVATE_HOST");
  device.Set("cfg", "PRIVATE_CFG");
  device.Set("description", "password NEVER_EMIT");
  device.Set("board_model", "rk3562 serial NEVER_EMIT");
  device.Set("gpu_renderer", "Mali https://private.test/");
  base::ListValue lines;
  for (auto text : {"NEVER_EMIT", "gpu_timeout", "https://private.test/?q=user_input"}) lines.Append(text);
  device.Set("app_events", std::move(lines));
  auto report = BuildDeviceReport(device, {}, now_);
  auto json = Json(report);
  for (auto secret : {"PRIVATE_", "NEVER_EMIT", "https", "user_input", "password"})
    EXPECT_EQ(std::string::npos, json.find(secret));
  EXPECT_NE(std::string::npos, json.find("gpu_timeout"));
}

TEST_F(DiagnosticsTest, FreeformUserTextIsOptionalAndModelIsExplicitlyUnverified) {
  auto snapshot = Device();
  snapshot.Set("description", "The display froze after opening a page.");
  base::DictValue model;
  model.Set("label", "Unknown Y07 pen");
  model.Set("verified", true);
  model.Set("source", "firmware");
  snapshot.Set("user_model", std::move(model));
  auto report = BuildDeviceReport(snapshot, {}, now_);
  const auto& data = *report.FindDict("device");
  EXPECT_EQ("The display froze after opening a page.", *data.FindString("description"));
  auto* label = data.FindDict("user_model");
  ASSERT_TRUE(label);
  EXPECT_EQ("user", *label->FindString("source"));
  EXPECT_EQ("unknown", *label->FindString("identity"));
  EXPECT_FALSE(*label->FindBool("verified"));
  for (const std::string& text : std::vector<std::string>{"site example.com failed", "contact me a@b.test",
      "call 138 0013 8000", "mac aa:bb:cc:dd:ee:ff", "token abcdef", "field=value",
      "https://example.test/?q=typedwords", "my query is private", std::string(1001, 'a')}) {
    snapshot.Set("description", text);
    EXPECT_FALSE(BuildDeviceReport(snapshot, {}, now_).FindDict("device")->contains("description")) << text;
  }
}

TEST_F(DiagnosticsTest, LogAllowlistDropsConsoleSecretsUrlsQueriesAndUnknownInput) {
  std::string input =
      "Pen MPP native decoder initialization failed\n"
      "[123:123:1102/153124.123456:WARNING:pen_window_menus.cc(733)] Pen shutdown: browser database barrier and storage callbacks completed\n"
      "[INFO:CONSOLE] Pen EGL output creation failed\n"
      "Pen EGL output creation failed https://private.test/?q=NEVER_EMIT\n"
      "Pen EGL output creation failed token=NEVER_EMIT\n"
      "Pen EGL output creation failed a@private.test\n"
      "Pen EGL output creation failed 13800138000\n"
      "Pen EGL output creation failed aa:bb:cc:dd:ee:ff\n"
      "Pen user typed NEVER_EMIT\n"
      "unrelated framework diagnostic NEVER_EMIT\n";
  auto events = SanitizeDiagnosticsLog(input, DiagnosticsLogSource::kApp);
  ASSERT_EQ(2u, events.size());
  EXPECT_EQ("pen_mpp_init_failed", events[0].GetString());
  EXPECT_EQ("pen_shutdown_complete", events[1].GetString());
}

TEST_F(DiagnosticsTest, StructuredPenErrorAndKernelEventsNeverCopyFreeText) {
  auto kms = SanitizeDiagnosticsLog(
      "Pen KMS failure: op=present stage=atomic-present errno=5 plane=2 expected_fb=3 expected_crtc=4 observed=1 observed_fb=3 observed_crtc=4\n",
      DiagnosticsLogSource::kWeston);
  ASSERT_EQ(1u, kms.size());
  EXPECT_EQ("pen_kms_failure", kms[0].GetString());
  auto kernel = SanitizeDiagnosticsLog(
      "<3>[ 12.34] mali 123.gpu timeout\n"
      "drm commit failed\n"
      "rga job failed\n"
      "mpp decoder error\n"
      "rkisp frame timeout\n"
      "alsa buffer error\n"
      "Out of memory: Kill process 42\n"
      "mali failed token=NEVER_EMIT\n"
      "mali failed https://private.test/?q=NEVER_EMIT\n"
      "random free text NEVER_EMIT\n", DiagnosticsLogSource::kKernel);
  ASSERT_EQ(7u, kernel.size());
  base::DictValue wrap;
  wrap.Set("kernel_events", std::move(kernel));
  EXPECT_EQ(std::string::npos, Json(wrap).find("NEVER_EMIT"));
  EXPECT_EQ(std::string::npos, Json(wrap).find("Kill process"));
  std::string many;
  for (int i = 0; i < 1000; ++i) many += "Pen EGL output creation failed\n";
  EXPECT_EQ(128u, SanitizeDiagnosticsLog(many, DiagnosticsLogSource::kApp).size());
}

TEST_F(DiagnosticsTest, CollectionProjectsCfgAndExplicitGeometryAndPreviousCrash) {
  const auto root = temp_.GetPath().Append("fixture");
  ASSERT_TRUE(base::CreateDirectory(root.Append("proc/device-tree")));
  ASSERT_TRUE(base::CreateDirectory(root.Append("logs")));
  ASSERT_EQ(0, chmod(root.Append("logs").value().c_str(), 0700));
  const auto cfg = root.Append("cfg.json");
  ASSERT_TRUE(base::WriteFile(cfg,
      R"({"screen":{"width":720,"height":1280,"direction":90,"NEVER_EMIT":"private"},"device":{"tp":"/dev/input/event4","serial":"NEVER_EMIT"},"wifi":{"password":"NEVER_EMIT"}})"));
  ASSERT_TRUE(base::WriteFile(root.Append("proc/meminfo"),
      "MemTotal: 2048000 kB\nMemAvailable: 1024000 kB\nPrivateField: 123 kB\n"));
  ASSERT_TRUE(base::WriteFile(root.Append("proc/device-tree/model"), "Rockchip RK3562 board"));
  ASSERT_TRUE(base::WriteFile(root.Append("proc/device-tree/compatible"), "rockchip,rk3562"));
  ASSERT_TRUE(base::WriteFile(root.Append("logs/browser.previous-run.json"), Bundle(
      R"({"reason":"crash","code":139,"everReady":true,"session":"NEVER_EMIT","url":"https://private.test/"})",
      "Pen MPP native decoder initialization failed\nCONSOLE NEVER_EMIT\n", now_)));
  ASSERT_EQ(0, chmod(root.Append("logs/browser.previous-run.json").value().c_str(), 0600));
  ASSERT_TRUE(base::WriteFile(root.Append("logs/chromium.log"), "Pen EGL output creation failed\n"));
  DiagnosticsInputs inputs;
  inputs.system_root = root;
  inputs.cfg_path = cfg;
  inputs.log_directory = root.Append("logs");
  inputs.previous_run_only = true;
  inputs.geometry.width = 600;
  inputs.geometry.height = 900;
  inputs.geometry.panel_width = 720;
  inputs.geometry.panel_height = 1280;
  inputs.geometry.viewport_width = 600;
  inputs.geometry.viewport_height = 900;
  inputs.geometry.output_x = 10;
  inputs.geometry.output_y = 20;
  inputs.geometry.output_width = 1280;
  inputs.geometry.output_height = 720;
  inputs.geometry.rotation = 270;
  inputs.geometry.touch_rotation = 90;
  inputs.geometry.browser_mode = "rotate270";
  inputs.geometry.drm_mode = "1280x720@60";
  inputs.gpu_renderer = "Mali-G52";
  inputs.gpu_vendor = "ARM";
  inputs.app_build = "1.2.3";
  inputs.engine_build = "150.0.7871.256";
  auto snapshot = CollectDeviceDiagnostics(inputs);
  EXPECT_EQ(720, snapshot.FindDict("screen")->FindInt("width"));
  EXPECT_EQ(600, snapshot.FindDict("runtime_geometry")->FindInt("width"));
  EXPECT_EQ(270, snapshot.FindDict("runtime_geometry")->FindInt("rotation"));
  EXPECT_EQ(90, snapshot.FindDict("runtime_geometry")->FindInt("touch_rotation"));
  EXPECT_EQ(10, snapshot.FindDict("runtime_geometry")->FindInt("output_x"));
  EXPECT_EQ("1280x720@60", *snapshot.FindDict("runtime_geometry")->FindString("drm_mode"));
  EXPECT_EQ("/dev/input/event4", *snapshot.FindString("touch_node"));
  EXPECT_EQ("crash", *snapshot.FindDict("previous_exit")->FindString("reason"));
  EXPECT_EQ("rk3562", *snapshot.FindString("board_model"));
  EXPECT_EQ("mali", *snapshot.FindString("gpu_renderer"));
  EXPECT_EQ(1u, snapshot.FindList("app_events")->size());
  EXPECT_TRUE(snapshot.FindList("cameras")->empty());  // No fake camera/hardware.
  EXPECT_TRUE(snapshot.FindList("audio_nodes")->empty());
  auto raw = Json(snapshot);
  for (auto private_text : {"NEVER_EMIT", "PrivateField", "password", "session", "https"})
    EXPECT_EQ(std::string::npos, raw.find(private_text));
}

TEST_F(DiagnosticsTest, AutomaticReceiptSelectionRejectsControlledAndUnreceiptedRuns) {
  const auto logs = temp_.GetPath().Append("logs");
  ASSERT_TRUE(base::CreateDirectory(logs)); ASSERT_EQ(0, chmod(logs.value().c_str(), 0700));
  const auto file = logs.Append("browser.previous-run.json");
  for (int code : {0, 2, 71, 72, 73, 74, 75, 124, 139, 143}) {
    const auto raw = "{\"reason\":\"crash\",\"code\":" + std::to_string(code) +
        ",\"session\":\"0123456789abcdef0123456789abcdef\"}";
    ASSERT_TRUE(base::WriteFile(file, Bundle(raw, "", now_)));
    ASSERT_EQ(0, chmod(file.value().c_str(), 0600));
    std::string key;
    EXPECT_EQ(code == 2 || code == 139, ReadPreviousFailure(logs, &key));
    if (code == 2 || code == 139) EXPECT_EQ(64u, key.size());
  }
  for (bool presented : {false, true}) {
    const auto raw = std::string("{\"reason\":\"start_failed\",\"code\":0,\"everReady\":") +
        (presented ? "true" : "false") + ",\"session\":\"0123456789abcdef0123456789abcdef\"}";
    ASSERT_TRUE(base::WriteFile(file, Bundle(raw, "", now_)));
    std::string key;
    EXPECT_EQ(!presented, ReadPreviousFailure(logs, &key));
  }
  ASSERT_TRUE(base::WriteFile(file, Bundle("", "Pen EGL output creation failed\n", now_)));
  std::string key;
  EXPECT_FALSE(ReadPreviousFailure(logs, &key));
  ASSERT_EQ(0, chmod(file.value().c_str(), 0644));
  EXPECT_FALSE(ReadPreviousFailure(logs, &key));
}

TEST_F(DiagnosticsTest, CollectionRejectsOversizedCfgAndMalformedMetadata) {
  DiagnosticsInputs inputs;
  inputs.system_root = temp_.GetPath();
  inputs.cfg_path = temp_.GetPath().Append("cfg.json");
  ASSERT_TRUE(base::WriteFile(inputs.cfg_path, std::string(65537, 'x')));
  auto data = CollectDeviceDiagnostics(inputs);
  EXPECT_FALSE(data.contains("screen"));
  EXPECT_FALSE(data.contains("touch_node"));
  ASSERT_TRUE(base::WriteFile(inputs.cfg_path,
      R"({"screen":{"width":"720","height":99999},"device":{"tp":"/dev/input/by-id/PRIVATE"}})"));
  data = CollectDeviceDiagnostics(inputs);
  EXPECT_TRUE(data.FindDict("screen")->empty());
  EXPECT_FALSE(data.contains("touch_node"));
}

TEST_F(DiagnosticsTest, PrivatePermissionsAndGzipBytes) {
  Enable();
  ASSERT_EQ(DiagnosticsEnqueueResult::kQueued, Enqueue());
  struct stat st{};
  ASSERT_EQ(0, stat(path_.value().c_str(), &st));
  EXPECT_EQ(0700u, st.st_mode & 07777);
  for (const auto& file : {Body(id_), path_.Append("state.json"), path_.Append("device-consent-v2"), path_.Append("lock")}) {
    ASSERT_EQ(0, stat(file.value().c_str(), &st));
    EXPECT_EQ(0600u, st.st_mode & 07777);
    EXPECT_EQ(1u, st.st_nlink);
  }
  EXPECT_EQ(id_, *Report(id_).FindString("event_id"));
}

TEST_F(DiagnosticsTest, RevocationChangesEpochAndRemovesOnlyDeviceReports) {
  Enable();
  std::string device;
  ASSERT_EQ(DiagnosticsEnqueueResult::kQueued,
      queue_->EnqueueDevice(Device(), {}, consent_.epoch, now_, &device));
  ASSERT_EQ(DiagnosticsEnqueueResult::kQueued,
      queue_->EnqueueServerIssues({Problem()}, now_, &id_));
  ASSERT_TRUE(queue_->Revoke(now_));
  auto pending = Pending();
  ASSERT_EQ(1u, pending.size());
  EXPECT_EQ("server_issue", pending[0].kind);
  EXPECT_FALSE(base::PathExists(Body(device)));
  EXPECT_EQ(id_, *Report(id_).FindString("event_id"));
  DiagnosticsConsent current;
  ASSERT_TRUE(queue_->GetConsent(&current));
  EXPECT_FALSE(current.enabled);
  EXPECT_NE(consent_.epoch, current.epoch);
  auto old_epoch = consent_.epoch;
  Enable();
  EXPECT_EQ(DiagnosticsEnqueueResult::kConsentChanged,
      queue_->EnqueueDevice(Device(), {}, old_epoch, now_, &id_));
}

TEST_F(DiagnosticsTest, GuestIsManualOnlyAndClearedOnExitAndReopen) {
  Enable();
  EXPECT_EQ(DiagnosticsEnqueueResult::kGuestAutomaticDenied,
      Enqueue(Device(), {DeviceReportTrigger::kAutomatic, true}));
  ASSERT_EQ(DiagnosticsEnqueueResult::kQueued, Enqueue(Device(), {DeviceReportTrigger::kManual, true}));
  EXPECT_TRUE(*Report(id_).FindBool("guest_ephemeral"));
  EXPECT_TRUE(Pending()[0].guest_ephemeral);
  ASSERT_TRUE(queue_->ClearGuestReports(now_));
  EXPECT_TRUE(Pending().empty());
  ASSERT_EQ(DiagnosticsEnqueueResult::kQueued, Enqueue(Device(), {DeviceReportTrigger::kManual, true}));
  queue_.reset();
  queue_ = std::make_unique<DiagnosticsQueue>();
  ASSERT_TRUE(queue_->Open(path_));
  EXPECT_TRUE(Pending().empty());
}

TEST_F(DiagnosticsTest, ClearPendingPreservesConsentAndRateLimits) {
  Enable();
  ASSERT_EQ(DiagnosticsEnqueueResult::kQueued, Enqueue(Device(), {DeviceReportTrigger::kAutomatic, false}));
  ASSERT_EQ(DiagnosticsEnqueueResult::kQueued,
      queue_->EnqueueServerIssues({Problem()}, now_, &id_));
  ASSERT_TRUE(queue_->ClearPending(now_));
  EXPECT_TRUE(Pending().empty());
  DiagnosticsConsent current;
  ASSERT_TRUE(queue_->GetConsent(&current));
  EXPECT_TRUE(current.enabled);
  EXPECT_EQ(consent_.epoch, current.epoch);
  EXPECT_EQ(DiagnosticsEnqueueResult::kThrottled, Enqueue(Device(), {DeviceReportTrigger::kAutomatic, false}));
  EXPECT_EQ(DiagnosticsEnqueueResult::kThrottled,
      queue_->EnqueueServerIssues({Problem()}, now_, &id_));
}

TEST_F(DiagnosticsTest, RetryHasStableBytesAndEventIdWithPrivateStatus) {
  Enable();
  ASSERT_EQ(DiagnosticsEnqueueResult::kQueued, Enqueue());
  std::string first, retry;
  ASSERT_TRUE(queue_->ReadGzip(id_, now_, &first));
  const auto after = now_ + base::Hours(2);
  ASSERT_TRUE(queue_->Failure(id_, 429, now_, after));
  auto pending = Pending();
  ASSERT_EQ(1u, pending.size());
  EXPECT_EQ(1, pending[0].attempts);
  EXPECT_EQ(429, pending[0].last_http_status);
  EXPECT_EQ(after, pending[0].retry_after);
  EXPECT_TRUE(pending[0].automatic_retry);
  ASSERT_TRUE(queue_->ReadGzip(id_, now_, &retry));
  EXPECT_EQ(first, retry);
  EXPECT_FALSE(Report(id_).contains("attempts"));
  EXPECT_FALSE(Report(id_).contains("last_http_status"));
  for (int status : {401, 404, 413}) {
    ASSERT_TRUE(queue_->Failure(id_, status, now_));
    EXPECT_FALSE(Pending()[0].automatic_retry);
  }
  ASSERT_TRUE(queue_->Success(id_, now_));
  EXPECT_TRUE(Pending().empty());
}

TEST_F(DiagnosticsTest, RetryStatusSurvivesReopen) {
  Enable();
  ASSERT_EQ(DiagnosticsEnqueueResult::kQueued, Enqueue());
  ASSERT_TRUE(queue_->Failure(id_, 503, now_));
  queue_.reset();
  queue_ = std::make_unique<DiagnosticsQueue>();
  ASSERT_TRUE(queue_->Open(path_));
  ASSERT_EQ(1u, Pending().size());
  EXPECT_EQ(1, Pending()[0].attempts);
  EXPECT_EQ(503, Pending()[0].last_http_status);
}

TEST_F(DiagnosticsTest, AutomaticFingerprintHourAndThreePerUtcDay) {
  Enable();
  // Use a same-day hour with room to advance; never cross a UTC day boundary.
  now_ = base::Time::FromSecondsSinceUnixEpoch(
      std::floor(now_.InSecondsFSinceUnixEpoch() / 86400) * 86400 + 3600);
  const DeviceReportOptions automatic{DeviceReportTrigger::kAutomatic, false};
  ASSERT_EQ(DiagnosticsEnqueueResult::kQueued, Enqueue(Device(), automatic));
  ASSERT_TRUE(queue_->Success(id_, now_));
  auto changed_memory = Device();
  base::DictValue mem;
  mem.Set("MemAvailable", 1234);
  changed_memory.Set("memory_kib", std::move(mem));
  EXPECT_EQ(DiagnosticsEnqueueResult::kThrottled, Enqueue(std::move(changed_memory), automatic));
  now_ += base::Hours(1);
  EXPECT_EQ(DiagnosticsEnqueueResult::kQueued, Enqueue(Device(), automatic));
  now_ += base::Hours(1);
  EXPECT_EQ(DiagnosticsEnqueueResult::kQueued, Enqueue(Device(), automatic));
  now_ += base::Hours(1);
  EXPECT_EQ(DiagnosticsEnqueueResult::kThrottled, Enqueue(Device(), automatic));
  now_ += base::Days(1);
  EXPECT_EQ(DiagnosticsEnqueueResult::kQueued, Enqueue(Device(), automatic));
}

TEST_F(DiagnosticsTest, ServerDedupIsPerIssueAndBatchesOnlyFreshIssuesFor24Hours) {
  ASSERT_EQ(DiagnosticsEnqueueResult::kQueued,
      queue_->EnqueueServerIssues({Problem(), Problem()}, now_, &id_));
  EXPECT_EQ(1u, Report(id_).FindList("issues")->size());
  ASSERT_TRUE(queue_->Success(id_, now_));
  EXPECT_EQ(DiagnosticsEnqueueResult::kThrottled,
      queue_->EnqueueServerIssues({Problem()}, now_ + base::Hours(23), &id_));
  ASSERT_EQ(DiagnosticsEnqueueResult::kQueued,
      queue_->EnqueueServerIssues({Problem(), Problem("no_amr")}, now_, &id_));
  const auto report = Report(id_);
  ASSERT_EQ(1u, report.FindList("issues")->size());
  EXPECT_EQ("no_amr", *report.FindList("issues")->front().GetDict().FindString("reason"));
  EXPECT_EQ(DiagnosticsEnqueueResult::kQueued,
      queue_->EnqueueServerIssues({Problem()}, now_ + base::Hours(24), &id_));
}

TEST_F(DiagnosticsTest, QueueEvictsOldestAndExpiresAtSevenDays) {
  Enable();
  ASSERT_EQ(DiagnosticsEnqueueResult::kQueued, Enqueue());
  const auto oldest = id_;
  for (int i = 0; i < 3; ++i) {
    now_ += base::Seconds(1);
    ASSERT_EQ(DiagnosticsEnqueueResult::kQueued, Enqueue());
  }
  EXPECT_EQ(3u, Pending().size());
  EXPECT_FALSE(base::PathExists(Body(oldest)));
  now_ += base::Days(7);
  EXPECT_TRUE(Pending().empty());
}

TEST_F(DiagnosticsTest, PrivateDirectoryRejectsUnsafeModeAndAncestorSymlinks) {
  auto unsafe = temp_.GetPath().Append("unsafe");
  ASSERT_TRUE(base::CreateDirectory(unsafe));
  ASSERT_EQ(0, chmod(unsafe.value().c_str(), 0755));
  DiagnosticsQueue bad;
  EXPECT_FALSE(bad.Open(unsafe));
  auto alias = temp_.GetPath().Append("alias");
  ASSERT_EQ(0, symlink(temp_.GetPath().value().c_str(), alias.value().c_str()));
  DiagnosticsQueue linked;
  EXPECT_FALSE(linked.Open(alias.Append("linked-queue")));
}

TEST_F(DiagnosticsTest, BodySymlinkAndHardlinkCannotExposeOutsideData) {
  Enable();
  ASSERT_EQ(DiagnosticsEnqueueResult::kQueued, Enqueue());
  auto outside = temp_.GetPath().Append("outside");
  ASSERT_TRUE(base::WriteFile(outside, "NEVER_EMIT"));
  ASSERT_TRUE(base::DeleteFile(Body(id_)));
  ASSERT_EQ(0, symlink(outside.value().c_str(), Body(id_).value().c_str()));
  std::string bytes = "must be cleared";
  EXPECT_FALSE(queue_->ReadGzip(id_, now_, &bytes));
  EXPECT_TRUE(bytes.empty());
  EXPECT_TRUE(base::PathExists(outside));
  ASSERT_EQ(DiagnosticsEnqueueResult::kQueued, Enqueue());
  ASSERT_EQ(0, link(Body(id_).value().c_str(), temp_.GetPath().Append("second-link").value().c_str()));
  EXPECT_FALSE(queue_->ReadGzip(id_, now_, &bytes));
  EXPECT_TRUE(bytes.empty());
}

TEST_F(DiagnosticsTest, SchemaInjectionAndTraversalAreFailClosed) {
  Enable();
  ASSERT_EQ(DiagnosticsEnqueueResult::kQueued, Enqueue());
  auto state = State();
  state.FindList("records")->front().GetDict().Set("event_id", "../../outside");
  WriteState(state);
  std::vector<PendingDiagnostics> pending;
  EXPECT_FALSE(queue_->List(now_, &pending));
  EXPECT_TRUE(pending.empty());
  std::string bytes = "stale";
  EXPECT_FALSE(queue_->ReadGzip("../../outside", now_, &bytes));
  EXPECT_TRUE(bytes.empty());
}

TEST_F(DiagnosticsTest, ServerEnvelopeInjectionIsNotUploaded) {
  ASSERT_EQ(DiagnosticsEnqueueResult::kQueued,
      queue_->EnqueueServerIssues({Problem()}, now_, &id_));
  auto report = Report(id_);
  report.Set("device", Device());
  report.Set("session", "NEVER_EMIT");
  std::string gzip;
  ASSERT_TRUE(compression::GzipCompress(Json(report), &gzip));
  ASSERT_TRUE(base::WriteFile(Body(id_), gzip));
  EXPECT_TRUE(Pending().empty());
  EXPECT_FALSE(base::PathExists(Body(id_)));
}

TEST_F(DiagnosticsTest, DuplicateJsonKeysCannotHidePrivateBytesInGzip) {
  ASSERT_EQ(DiagnosticsEnqueueResult::kQueued,
      queue_->EnqueueServerIssues({Problem()}, now_, &id_));
  auto raw = Json(Report(id_));
  raw = "{\"event_id\":\"NEVER_EMIT\"," + raw.substr(1);
  std::string gzip;
  ASSERT_TRUE(compression::GzipCompress(raw, &gzip));
  ASSERT_TRUE(base::WriteFile(Body(id_), gzip));
  std::string output = "stale";
  EXPECT_FALSE(queue_->ReadGzip(id_, now_, &output));
  EXPECT_TRUE(output.empty());
  EXPECT_TRUE(Pending().empty());
}

TEST_F(DiagnosticsTest, OversizedAndConcatenatedGzipAreRejected) {
  Enable();
  ASSERT_EQ(DiagnosticsEnqueueResult::kQueued, Enqueue());
  std::string gzip;
  ASSERT_TRUE(compression::GzipCompress(std::string(512 * 1024 + 1, 'x'), &gzip));
  ASSERT_TRUE(base::WriteFile(Body(id_), gzip));
  EXPECT_TRUE(Pending().empty());
  ASSERT_EQ(DiagnosticsEnqueueResult::kQueued, Enqueue());
  ASSERT_TRUE(queue_->ReadGzip(id_, now_, &gzip));
  ASSERT_TRUE(base::WriteFile(Body(id_), gzip + gzip));
  EXPECT_TRUE(Pending().empty());
  ASSERT_EQ(DiagnosticsEnqueueResult::kQueued, Enqueue());
  ASSERT_TRUE(base::WriteFile(Body(id_), std::string(4 * 1024 * 1024 + 1, 'x')));
  EXPECT_TRUE(Pending().empty());
}

TEST_F(DiagnosticsTest, ConsentFileTamperingAndStateCorruptionFailClosed) {
  Enable();
  ASSERT_EQ(DiagnosticsEnqueueResult::kQueued, Enqueue());
  ASSERT_EQ(0, chmod(path_.Append("device-consent-v2").value().c_str(), 0644));
  DiagnosticsConsent current;
  EXPECT_FALSE(queue_->GetConsent(&current));
  EXPECT_FALSE(current.enabled);
  std::vector<PendingDiagnostics> pending;
  EXPECT_FALSE(queue_->List(now_, &pending));
  EXPECT_TRUE(pending.empty());
  ASSERT_EQ(0, chmod(path_.Append("device-consent-v2").value().c_str(), 0600));
  ASSERT_TRUE(base::WriteFile(path_.Append("state.json"), "broken"));
  EXPECT_FALSE(queue_->List(now_, &pending));
}

TEST_F(DiagnosticsTest, CrashLeftUnindexedBodyIsRemovedWithoutResettingConsent) {
  Enable();
  ASSERT_EQ(DiagnosticsEnqueueResult::kQueued, Enqueue());
  auto state = State();
  state.Set("records", base::ListValue());
  WriteState(state);
  EXPECT_TRUE(Pending().empty());
  EXPECT_FALSE(base::PathExists(Body(id_)));
  DiagnosticsConsent current;
  ASSERT_TRUE(queue_->GetConsent(&current));
  EXPECT_EQ(consent_.epoch, current.epoch);
  EXPECT_TRUE(current.enabled);
}

}  // namespace
}  // namespace pen
