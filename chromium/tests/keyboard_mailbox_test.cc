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
// Exercise the production mailbox and complete-text queue, not a copy/model.
#include "pen_keyboard_mailbox.h"
#include "pen_keyboard_queue.h"
#include "pen_keyboard_session.h"
#include <cassert>
#include <filesystem>
#include <fstream>
#include <string>
#include <sys/stat.h>
#include <unistd.h>
#include <vector>

namespace fs = std::filesystem;
static void Publish(const fs::path& file, const std::string& text) {
  auto temporary = file.string() + ".test";
  { std::ofstream stream(temporary); stream << text; }
  assert(chmod(temporary.c_str(), 0600) == 0);
  fs::rename(temporary, file);
}
static void PrepareRecovery() {
  char pattern[] = "/tmp/pen-keyboard-prepare-XXXXXX";
  auto* directory = mkdtemp(pattern);
  assert(directory);
  fs::path root(directory);
  fs::create_directory(root / "keyboard");
  assert(chmod((root / "keyboard").c_str(), 0700) == 0);
  Publish(root / "keyboard/responses", "temporary directory blocker");
  {
    pen::KeyboardMailbox mailbox(root.string());
    for (int i = 0; i < 16; ++i) assert(!mailbox.Open("first", "request"));
    for (const auto& fd : fs::directory_iterator("/proc/self/fd")) {
      std::error_code error;
      auto target = fs::read_symlink(fd.path(), error);
      assert(error || !target.string().starts_with(root.string()));
    }
    assert(fs::remove(root / "keyboard/responses"));
    assert(mailbox.Open("second", "request after IO recovery"));
    assert(mailbox.Complete("second", "confirmed"));
  }
  fs::remove_all(root);
}
static void CompletionRecovery() {
  char pattern[] = "/tmp/pen-keyboard-complete-XXXXXX";
  auto* directory = mkdtemp(pattern);
  assert(directory);
  fs::path root(directory);
  {
    pen::KeyboardMailbox mailbox(root.string());
    assert(mailbox.Open("first", "original request"));
    auto blocker = root / "keyboard/status/first.json.publish";
    Publish(blocker, "owned test blocker");
    assert(!mailbox.Complete("first", "confirmed"));
    assert(!mailbox.Complete("first", "must not change the pending terminal"));
    assert(!mailbox.Open("first", "duplicate"));
    assert(fs::exists(root / "keyboard/requests/current.json"));
    assert(!mailbox.Open("second", "must not overwrite pending request"));
    assert(fs::remove(blocker));
    assert(mailbox.Open("second", "request after IO recovery"));
    assert(fs::is_regular_file(root / "keyboard/status/first.json"));
    std::ifstream completed(root / "keyboard/status/first.json");
    assert(std::string(std::istreambuf_iterator<char>(completed), {}) == "confirmed");
    assert(mailbox.Complete("second", "confirmed"));

    assert(mailbox.Open("third", "cleanup retry"));
    auto response_blocker = root / "keyboard/responses/third.update";
    fs::create_directory(response_blocker);
    assert(!mailbox.Complete("third", "confirmed"));
    // Acknowledgement may happen before response-directory cleanup recovers.
    assert(fs::remove(root / "keyboard/status/third.json"));
    assert(!mailbox.Open("fourth", "must wait for cleanup"));
    assert(fs::remove(response_blocker));
    assert(mailbox.Open("fourth", "cleanup recovered"));
    assert(!fs::exists(root / "keyboard/status/third.json"));
    assert(!mailbox.Complete("fourth", std::string(131073, 'x')));
    assert(mailbox.Complete("fourth", "confirmed"));

    assert(mailbox.Open("fifth", "bounded retries"));
    auto retry_blocker = root / "keyboard/status/fifth.json.publish";
    Publish(retry_blocker, "owned retry blocker");
    std::vector<unsigned> pauses;
    assert(!mailbox.CompleteWithRetry("fifth", "confirmed", [&](unsigned delay) { pauses.push_back(delay); }));
    assert((pauses == std::vector<unsigned>{50, 200}));
    assert(fs::exists(root / "keyboard/requests/current.json"));
    assert(!mailbox.CompleteWithRetry("foreign", "confirmed", [&](unsigned) { assert(false); }));
    pauses.clear();
    assert(mailbox.CompleteWithRetry("fifth", "confirmed", [&](unsigned delay) {
      pauses.push_back(delay);
      assert(fs::remove(retry_blocker));
    }));
    assert((pauses == std::vector<unsigned>{50}));
    assert(mailbox.Open("sixth", "normal completion"));
    assert(mailbox.CompleteWithRetry("sixth", "confirmed", [&](unsigned) { assert(false); }));
  }
  fs::remove_all(root);
}
int main(int argc, char** argv) {
  if (argc == 2) {
    if (std::string(argv[1]) == "prepare") PrepareRecovery();
    else if (std::string(argv[1]) == "complete") CompletionRecovery();
    else return 2;
    return 0;
  }
  const std::string host(32, 'a');
  assert(pen::ResolveKeyboardSession(host,true,"legacy") == host);
  assert(pen::ResolveKeyboardSession("",true,"legacy").empty());
  assert(pen::ResolveKeyboardSession("wrong",true,"legacy").empty());
  assert(pen::ResolveKeyboardSession("",false,"legacy") == "legacy");
  assert(!pen::ValidKeyboardHostSession(std::string(32,'A')));
  assert(pen::KeyboardReplySessionMatches(host,host));
  assert(!pen::KeyboardReplySessionMatches(host,std::string(32,'b')));
  assert(!pen::KeyboardReplySessionMatches(host,""));
  assert(!pen::KeyboardReplySessionMatches("",""));
  char pattern[] = "/tmp/pen-keyboard-test-XXXXXX";
  auto* directory = mkdtemp(pattern);
  assert(directory);
  fs::path root(directory);
  {
    pen::KeyboardMailbox mailbox(root.string());
    assert(!mailbox.Open("../escape", "{}"));
    assert(mailbox.Open("session-request-1", "request"));
    auto response = root / "keyboard/responses";
    auto request = root / "keyboard/requests/current.json";
    assert(fs::is_regular_file(request));
    struct stat st;
    assert(stat(request.c_str(), &st) == 0 && (st.st_mode & 0777) == 0600);
    pen::KeyboardMailbox foreign(root.string());
    assert(!foreign.Open("foreign", "must-not-overwrite"));
    assert(!mailbox.Open("second", "{}"));
    assert(mailbox.Poll("old-request").kind == pen::KeyboardMailbox::Reply::kError);
    Publish(response / "session-request-1.update", "empty text is valid");
    auto update = mailbox.Poll("session-request-1");
    assert(update.kind == pen::KeyboardMailbox::Reply::kUpdate);
    assert(update.payload == "empty text is valid");
    assert(!fs::exists(response / "session-request-1.update"));
    Publish(response / "session-request-1.update", "older");
    Publish(response / "session-request-1.ok", "final");
    auto final = mailbox.Poll("session-request-1");
    assert(final.kind == pen::KeyboardMailbox::Reply::kConfirm && final.payload == "final");
    assert(mailbox.Complete("session-request-1", "confirmed"));
    assert(!fs::exists(request));
    assert(fs::is_empty(response));
    assert(stat((root / "keyboard/status/session-request-1.json").c_str(), &st) == 0);
    assert((st.st_mode & 0777) == 0600);
    assert(!mailbox.Complete("session-request-1", "duplicate"));
    assert(mailbox.Open("session-request-2", "request"));
    fs::create_symlink(request, response / "session-request-2.ok");
    assert(mailbox.Poll("session-request-2").kind == pen::KeyboardMailbox::Reply::kError);
    assert(fs::exists(request));
    assert(mkfifo((response / "session-request-2.update").c_str(), 0600) == 0);
    assert(mailbox.Poll("session-request-2").kind == pen::KeyboardMailbox::Reply::kError);
    Publish(response / "session-request-2.ok", std::string(131073, 'a'));
    assert(mailbox.Poll("session-request-2").kind == pen::KeyboardMailbox::Reply::kError);
    assert(mailbox.Complete("session-request-2", "failed"));
    // Existing public directories and symlink substitutions are never accepted.
    auto public_dir = root / "public";
    fs::create_directory(public_dir);
    chmod(public_dir.c_str(), 0755);
    pen::KeyboardMailbox public_mailbox(public_dir.string());
    assert(!public_mailbox.Open("request", "{}"));
    auto link = root / "link";
    fs::create_directory_symlink(root, link);
    pen::KeyboardMailbox linked(link.string());
    assert(!linked.Open("request", "{}"));
  }
  pen::KeyboardQueue queue;
  assert(queue.Offer(1, "12345", false));
  assert(!queue.Offer(1, "stale", false));
  assert(queue.Offer(2, "", false));
  auto empty = queue.Take();
  assert(empty && empty->text.empty() && !empty->terminal);
  assert(!queue.Take());
  assert(queue.Offer(3, "old", false));
  assert(queue.Offer(0, "123456", true));
  auto terminal = queue.Take();
  assert(terminal && terminal->text == "123456" && terminal->sequence == 4);
  assert(queue.terminal());
  assert(!queue.Offer(100, "late", false));
  assert(!queue.Offer(100, "duplicate", true));
  queue = pen::KeyboardQueue();
  assert(queue.Offer(7, "old", false));
  assert(queue.Offer(0, "", true));
  assert(queue.Take()->text.empty());
  fs::remove_all(root);
  PrepareRecovery();
  CompletionRecovery();
}
