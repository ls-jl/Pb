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
