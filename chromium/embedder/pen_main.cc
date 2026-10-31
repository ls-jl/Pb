// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#include "content/public/app/content_main.h"
#include "pen_browser/pen_main_delegate.h"
#include "pen_browser/pen_exit.h"

int main(int argc, const char** argv) {
  pen::MainDelegate delegate;
  content::ContentMainParams params(&delegate);
  params.argc = argc;
  params.argv = argv;
  int result = content::ContentMain(std::move(params));
  return result == 0 && pen::RequestedExitCode() ? pen::RequestedExitCode() : result;
}
