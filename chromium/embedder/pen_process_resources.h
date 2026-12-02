// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#ifndef PEN_BROWSER_PROCESS_RESOURCES_H_
#define PEN_BROWSER_PROCESS_RESOURCES_H_
#include "base/posix/global_descriptors.h"
#include "content/public/common/content_descriptors.h"
namespace pen::security {
inline constexpr int kEntropyDescriptor = kContentIPCDescriptorMax;
inline constexpr int kInheritedEntropyFd =
    kEntropyDescriptor + base::GlobalDescriptors::kBaseDescriptor;
}  // namespace pen::security
#endif
