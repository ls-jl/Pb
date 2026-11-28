// Copyright (c) 2026 ls-jl. SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#pragma once
#include <memory>
#include <utility>
#include "base/native_library.h"
#include "base/scoped_native_library.h"
#include "pen_browser/pen_mpp_encoder.h"

namespace pen::platform {
struct MppEncoderLibrary {
  base::ScopedNativeLibrary handle;
#define PEN_API(name) decltype(&pen_mpp_encoder_##name) name=nullptr;
  PEN_API(abi_version) PEN_API(create) PEN_API(capacity) PEN_API(encode)
  PEN_API(rates) PEN_API(error) PEN_API(destroy)
#undef PEN_API
  bool Open(const base::FilePath& path) {
    if (!path.IsAbsolute() || path.ReferencesParent()) return false;
    base::NativeLibraryLoadError load_error;
    base::ScopedNativeLibrary candidate(base::LoadNativeLibrary(path,&load_error));
    if (!candidate.is_valid()) return false;
#define PEN_API(name) name=reinterpret_cast<decltype(name)>(candidate.GetFunctionPointer("pen_mpp_encoder_" #name)); if (!name) return false;
    PEN_API(abi_version) PEN_API(create) PEN_API(capacity) PEN_API(encode)
    PEN_API(rates) PEN_API(error) PEN_API(destroy)
#undef PEN_API
    if (abi_version()!=2) return false;
    // Worker retry must not mistake a rejected ABI for an initialized library.
    handle=std::move(candidate);
    return true;
  }
};
inline bool ProbeMppEncoder(const MppEncoderLibrary& library) {
  const PenEncodeConfig probe{sizeof(probe),64,64,200000,30,30,31,0};
  const std::unique_ptr<PenMppEncoder,decltype(&pen_mpp_encoder_destroy)> context(
      library.create(&probe),library.destroy);
  return context != nullptr;
}
}  // namespace pen::platform
