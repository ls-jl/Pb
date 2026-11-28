// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#ifndef PEN_BROWSER_EXIT_H_
#define PEN_BROWSER_EXIT_H_
#include <string>
namespace pen {
void RequestExitCode(int);
int RequestedExitCode();
bool WriteSessionFile(const std::string& workdir, const std::string& name, const std::string& value);
// The browser publishes this only after Wayland reports successful presentation.
// The supervisor alone promotes it to the public, session-only ready marker.
inline std::string PresentationReceipt(const std::string& session, unsigned generation, long browser_pid) {
  return session + "\n" + std::to_string(generation) + "\n" + std::to_string(browser_pid);
}
}  // namespace pen
#endif
