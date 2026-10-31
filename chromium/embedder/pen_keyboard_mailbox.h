// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#ifndef PEN_BROWSER_KEYBOARD_MAILBOX_H_
#define PEN_BROWSER_KEYBOARD_MAILBOX_H_

#include <initializer_list>
#include <optional>
#include <string>

namespace pen {
// Used exclusively on one sequenced blocking task runner, never the UI thread.
class KeyboardMailbox {
 public:
  struct Reply {
    enum Kind { kNone, kUpdate, kConfirm, kCancel, kError } kind = kNone;
    std::string payload;
  };
  explicit KeyboardMailbox(std::string workdir);
  ~KeyboardMailbox();
  bool Open(const std::string& id, const std::string& payload);
  Reply Poll(const std::string& id);
  bool Complete(const std::string& id, const std::string& payload);
  // Called on the blocking IO sequence. Tests control only the wait boundary;
  // publication and recovery still execute this mailbox's real filesystem IO.
  template <typename Pause>
  bool CompleteWithRetry(const std::string& id, const std::string& payload, Pause pause) {
    if (id.empty() || id != current_id_ || payload.size() > 131072 ||
        (completion_ && *completion_ != payload)) return false;
    if (Complete(id, payload)) return true;
    for (unsigned delay : {50u, 200u}) {
      pause(delay);
      if (Complete(id, payload)) return true;
    }
    return false;
  }
  KeyboardMailbox(const KeyboardMailbox&) = delete;
  KeyboardMailbox& operator=(const KeyboardMailbox&) = delete;
 private:
  bool Prepare();
  bool FlushCompletion();
  bool Publish(int directory, const std::string& name, const std::string& payload);
  Reply Claim(const std::string& name, Reply::Kind kind);
  std::string workdir_;
  std::string current_id_;
  std::optional<std::string> completion_;
  bool completion_published_ = false;
  int root_ = -1;
  int requests_ = -1;
  int responses_ = -1;
  int status_ = -1;
};
}  // namespace pen
#endif
