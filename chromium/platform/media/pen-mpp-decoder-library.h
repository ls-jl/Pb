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
#pragma once
#include <memory>
#include "base/native_library.h"
#include "base/scoped_native_library.h"
#include "pen_browser/pen_mpp.h"

namespace pen::platform {
struct MppDecoderLibrary {
  base::ScopedNativeLibrary handle;
  decltype(&pen_mpp_set_output_cacheable) set_output_cacheable = nullptr;
  decltype(&pen_mpp_create_codec) create_codec = nullptr;
#define PEN_API(name) decltype(&pen_mpp_##name) name = nullptr;
  PEN_API(abi_version) PEN_API(create) PEN_API(submit) PEN_API(receive)
  PEN_API(frame_info) PEN_API(release) PEN_API(reset) PEN_API(error) PEN_API(destroy) PEN_API(set_low_delay)
#undef PEN_API
  bool Open(const base::FilePath& path) {
    if (!path.IsAbsolute() || path.ReferencesParent()) return false;
    base::NativeLibraryLoadError load_error;
    handle = base::ScopedNativeLibrary(base::LoadNativeLibrary(path, &load_error));
    if (!handle.is_valid()) return false;
#define PEN_API(name) name = reinterpret_cast<decltype(name)>(handle.GetFunctionPointer("pen_mpp_" #name)); if (!name) return false;
    PEN_API(abi_version) PEN_API(create) PEN_API(submit) PEN_API(receive)
    PEN_API(frame_info) PEN_API(release) PEN_API(reset) PEN_API(error) PEN_API(destroy) PEN_API(set_low_delay)
#undef PEN_API
    set_output_cacheable = reinterpret_cast<decltype(set_output_cacheable)>(
        handle.GetFunctionPointer("pen_mpp_set_output_cacheable"));
    create_codec = reinterpret_cast<decltype(create_codec)>(
        handle.GetFunctionPointer("pen_mpp_create_codec"));
    return abi_version() == 1;
  }
};

struct MppDecodeCapabilities { bool h264 = false, hevc = false; };

template <class Library>
MppDecodeCapabilities ProbeMppDecoder(const Library& library, bool allow_hevc) {
  const PenMppConfig probe{sizeof(probe), 0};
  MppDecodeCapabilities caps;
  // Release each context before opening the next; a library alone is not proof
  // of kernel support. Never cache failed probes as permanent absence.
  {
    std::unique_ptr<PenMppDecoder, decltype(&pen_mpp_destroy)> context(
        library.create(&probe), library.destroy);
    caps.h264 = context != nullptr;
  }
  if (allow_hevc && library.create_codec) {
    std::unique_ptr<PenMppDecoder, decltype(&pen_mpp_destroy)> context(
        library.create_codec(&probe, PEN_MPP_CODEC_HEVC_MAIN), library.destroy);
    caps.hevc = context != nullptr;
  }
  return caps;
}
}  // namespace pen::platform
