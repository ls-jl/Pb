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
}  // namespace pen
#endif
