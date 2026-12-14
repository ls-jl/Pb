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
#include "pen_update_model.h"
#include <cassert>
#include <iostream>
#include <limits>

using namespace pen::update;
namespace {
Version V(const char* text) { return Version::Parse(text).value(); }
DownloadHeaders Range(uint64_t first, uint64_t last, uint64_t total,
                      std::string tag = "\"stable\"") {
  return {206, last - first + 1, "bytes " + std::to_string(first) + "-" +
          std::to_string(last) + "/" + std::to_string(total), tag, true};
}
void Complete(DownloadSchedule& d, const DownloadRequest& r, uint64_t length) {
  assert(d.OnNetworkComplete(r.id, true, length));
  assert(d.state() != DownloadState::kReadyToVerify);
  assert(d.OnWriterComplete(r.id, true));
}
}
int main() {
  for (const char* bad : {"", "1", "1.2", "1.2.3.4", "v1.2.3", "1.2.3-beta", "01.2.3",
                          "1.02.3", "1.2.03", "1.2.-3", "1.2.+3", " 1.2.3", "1.2.3\n",
                          "4294967296.0.0", "18446744073709551616.0.0", "1..3"})
    assert(!Version::Parse(bad));
  assert(V("0.0.0").ToString() == "0.0.0");
  assert(V("4294967295.0.0") > V("99.99.99"));
  assert(V("1.10.0") > V("1.9.100"));
  const std::string root = "https://updates.example/chromium/";
  const std::string listing = root + "1.2.3/";
  const std::string test = "https://updates.example/chromium-test/";
  const auto test_release=test+"1.2.3/";
  assert(ClassifyHref(test,test,"1.2.3/").url==test_release);
  assert(ClassifyHref(test,test,"/chromium-test/1.2.3/").url==test_release);
  assert(ClassifyHref(test,test_release,"/chromium-test/1.2.3/a.amr").url==test_release+"a.amr");
  assert(ClassifyHref(test,test_release,"/chromium-test/1.2.3/release_note.md").kind==LinkKind::kReleaseNote);
  assert(ClassifyHref(test,test_release,"a.amr").url==test_release+"a.amr");
  assert(ClassifyHref(test,test_release,listing+"a.amr").kind==LinkKind::kRejected);
  assert(ClassifyHref(root,listing,test_release+"a.amr").kind==LinkKind::kRejected);
  assert(ClassifyHref(root, root, "1.2.3/").kind == LinkKind::kVersionDirectory);
  assert(ClassifyHref(root, root, "/chromium/1.2.3/").url == listing);
  assert(ClassifyHref(root, listing, "a.amr").url == listing + "a.amr");
  assert(ClassifyHref(root, listing, listing + "a.amr").kind == LinkKind::kAmr);
  assert(ClassifyHref(root, listing, "release_note.md").kind == LinkKind::kReleaseNote);
  assert(ClassifyHref(root, listing, listing + "release_note.md").url ==
         listing + "release_note.md");
  assert(ClassifyHref(root, listing, "/chromium/1.2.3/release_note.md").kind ==
         LinkKind::kReleaseNote);
  for (const char* bad : {"../a.amr", "./a.amr", "a/../b.amr", "a%2fb.amr", "a%5Cb.amr",
                          "a%252fb.amr", "a\\b.amr", "//updates.example/chromium/1.2.3/a.amr",
                          "https://evil.example/chromium/1.2.3/a.amr", "a.amr?x", "a.amr#x",
                          "/chromium/1.2.4/a.amr", "a\nb.amr", "a.amr/", "release_note.txt",
                          "release_note", "release_note.MD", "release_note.md/",
                          "release_note.md?raw", "release_note.md#part",
                          "../release_note.md", "./release_note.md", "x/../release_note.md",
                          "release_note%2emd", "/chromium/1.2.4/release_note.md",
                          "https://evil.example/chromium/1.2.3/release_note.md",
                          "https://updates.example.evil/chromium/1.2.3/release_note.md",
                          "//updates.example/chromium/1.2.3/release_note.md"})
    assert(ClassifyHref(root, listing, bad).kind == LinkKind::kRejected);
  Catalog catalog(root, V("1.0.0"));
  for (auto version : {"0.9.0/", "1.0.0/", "1.1.0/", "1.2.0/", "1.3.0/", "1.4.0/", "1.5.0/"})
    assert(catalog.AddVersionHref(version));
  for (auto version : {"0.9.0", "1.0.0", "1.1.0", "1.2.0", "1.3.0", "1.4.0"})
    assert(catalog.AddReleaseHref(V(version), "browser.amr"));
  assert(catalog.AddReleaseHref(V("1.4.0"), root + "1.4.0/browser.amr"));
  assert(catalog.AddReleaseHref(V("1.4.0"), "/chromium/1.4.0/browser.amr"));
  assert(catalog.AddReleaseHref(V("1.4.0"), "release_note.md"));
  assert(!catalog.AddReleaseHref(V("1.4.0"), "release_note"));
  assert(!catalog.AddReleaseHref(V("1.4.0"), "../release_note.md"));
  catalog.SetNote(V("1.1.0"), NoteStatus::kAvailable, " old note \n");
  catalog.SetNote(V("1.2.0"), NoteStatus::kAvailable, " \r\t\n");
  catalog.SetNote(V("1.3.0"), NoteStatus::kFailed, "must not leak response");
  auto selected = catalog.Select();
  assert(selected.target->version == V("1.4.0"));
  assert(selected.target->amr_urls.size() == 1);
  assert(selected.notes.size() == 1 && selected.notes[0].text == "old note");
  assert(selected.issues.size() == 3);
  catalog.AddReleaseHref(V("1.4.0"), "other.amr");
  selected = catalog.Select();
  assert(selected.target->version == V("1.3.0"));
  assert(selected.issues[0].kind == ServerIssueKind::kMultipleArchives);
  catalog.SetNote(V("1.3.0"), NoteStatus::kAvailable, "new note");
  selected = catalog.Select();
  assert(selected.notes.size() == 2 && selected.notes[0].version == V("1.3.0"));

  DownloadSchedule d(4, 100);
  auto first = d.Poll(0).at(0);
  assert(first.range && first.offset == 0 && first.length == 4);
  assert(d.OnHeaders(first.id, Range(0, 3, 40)) == HeaderAction::kAccept);
  assert(d.Poll(999).empty());
  assert(d.Poll(1000).size() == 1);
  assert(d.Poll(2000).size() == 1);
  assert(d.Poll(7000).size() == 5);
  assert(d.Poll(999999).empty());
  assert(d.concurrency(0) == 1 && d.concurrency(7000) == 8);
  assert(d.OnWriterComplete(first.id, true));  // Writer may drain first.
  assert(d.OnNetworkComplete(first.id, true, 4));
  assert(d.completed_bytes() == 4);

  DownloadSchedule done(4, 100);
  first = done.Poll(0).at(0);
  assert(done.OnHeaders(first.id, Range(0, 3, 10)) == HeaderAction::kAccept);
  Complete(done, first, 4);
  auto rest = done.Poll(2000);
  assert(rest.size() == 2 && rest[0].if_range == "\"stable\"");
  assert(done.OnHeaders(rest[0].id, Range(4, 7, 10)) == HeaderAction::kAccept);
  assert(done.OnHeaders(rest[1].id, Range(8, 9, 10)) == HeaderAction::kAccept);
  Complete(done, rest[1], 2);
  Complete(done, rest[0], 4);
  assert(done.state() == DownloadState::kReadyToVerify && done.completed_bytes() == 10);
  assert(done.Poll(4000).empty());

  for (auto tag : {"", "W/\"weak\""}) {
    DownloadSchedule fallback(4, 100);
    first = fallback.Poll(0).at(0);
    assert(fallback.OnHeaders(first.id, Range(0, 3, 10, tag)) == HeaderAction::kRestartSingle);
    auto full = fallback.Poll(1000).at(0);
    assert(!full.range && full.if_range.empty() && full.offset == 0);
    assert(!fallback.OnNetworkComplete(first.id, true, 4));
    assert(fallback.OnHeaders(full.id, {200, 10, "", "", true}) == HeaderAction::kAccept);
    Complete(fallback, full, 10);
    assert(fallback.state() == DownloadState::kReadyToVerify);
  }
  DownloadSchedule ignored(4, 100);
  first = ignored.Poll(0).at(0);
  assert(ignored.OnHeaders(first.id, {200, 10, "", "", true}) == HeaderAction::kAccept);
  assert(ignored.request(first.id)->length == 10 && !ignored.request(first.id)->range);
  assert(ignored.Poll(10000).empty());
  Complete(ignored, first, 10);
  assert(ignored.state() == DownloadState::kReadyToVerify);

  for (int fault = 0; fault < 9; ++fault) {
    DownloadSchedule bad(4, 100);
    first = bad.Poll(0).at(0);
    auto h = Range(0, 3, 10);
    if (fault == 0) h.content_range = "bytes 1-4/10";
    if (fault == 1) h.content_range = "bytes 0-3/*";
    if (fault == 2) h.content_range = "bytes 0-3/18446744073709551616";
    if (fault == 3) h.content_length = 3;
    if (fault == 4) h.identity_encoding = false;
    if (fault == 5) h.status = 416;
    if (fault == 6) h.content_range = "bytes 0-100/101";
    if (fault == 7) h.content_length.reset();
    if (fault == 8) h.content_range = "bytes 0-2/10";
    assert(bad.OnHeaders(first.id, h) == HeaderAction::kReject);
    assert(bad.state() == DownloadState::kFailed);
  }
  for (int fault = 0; fault < 3; ++fault) {
    DownloadSchedule changed(4, 100);
    first = changed.Poll(0).at(0);
    assert(changed.OnHeaders(first.id, Range(0, 3, 10)) == HeaderAction::kAccept);
    Complete(changed, first, 4);
    auto second = changed.Poll(1000).at(0);
    auto h = Range(4, 7, fault == 0 ? 11 : 10, fault == 1 ? "\"changed\"" : "\"stable\"");
    if (fault == 2) h = {200, 10, "", "\"stable\"", true};
    assert(changed.OnHeaders(second.id, h) == HeaderAction::kReject);
  }
  DownloadSchedule retry(4, 100, 1);
  first = retry.Poll(0).at(0);
  assert(retry.OnHeaders(first.id, Range(0, 3, 4)) == HeaderAction::kAccept);
  assert(retry.OnNetworkComplete(first.id, false, 2));
  assert(retry.Poll(0).empty());
  assert(retry.OnWriterComplete(first.id, true));
  auto again = retry.Poll(0).at(0);
  assert(again.id != first.id && again.offset == first.offset);
  assert(!retry.OnWriterComplete(first.id, true));
  assert(retry.OnHeaders(again.id, Range(0, 3, 4)) == HeaderAction::kAccept);
  assert(retry.OnNetworkComplete(again.id, false, 3));
  assert(!retry.OnWriterComplete(again.id, true));
  assert(retry.state() == DownloadState::kFailed);

  DownloadSchedule cancelled(4, 100);
  first = cancelled.Poll(0).at(0);
  assert(cancelled.OnHeaders(first.id, Range(0, 3, 4)) == HeaderAction::kAccept);
  cancelled.Cancel();
  assert(!cancelled.writers_drained());
  assert(!cancelled.OnNetworkComplete(first.id, true, 4));
  assert(!cancelled.OnWriterComplete(first.id, true));
  assert(cancelled.writers_drained() && cancelled.Poll(10000).empty());
  assert(cancelled.state() == DownloadState::kCancelled);
  std::cout << "Actual update model: strict versions/links, catalog, ramp, range, fallback, retries, write drain, cancel passed\n";
}
