// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#include "pen_exit.h"
#include <cstdio>
#include <span>
int main(int argc,char** argv) {
  if(argc!=4) return 2;
  // The C entry-point ABI supplies exactly argc pointers. Keep that one
  // trusted boundary explicit; subsequent indexing is checked through span.
#if defined(__clang__)
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wunsafe-buffer-usage"
#endif
  auto arguments=std::span<char*>(argv,static_cast<size_t>(argc));
#if defined(__clang__)
#pragma clang diagnostic pop
#endif
  return pen::WriteSessionFile(arguments[1],arguments[2],arguments[3])?0:1;
}
