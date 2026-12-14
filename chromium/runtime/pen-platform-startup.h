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

#include "../shared/pen-gpu-diagnostics.h"
#include "../shared/pen-update-job.h"
#include "pen_exit.h"
#include <string_view>
#include <vector>

namespace pen::platform {

enum class Backend { Pending, CpuOff, CpuUnavailable, CpuFallback, Mali };
enum class Ownership { Unknown, Borrowed, Owned };

inline Ownership OwnerRoute(std::string_view receipt, std::string_view identity) {
  if (receipt.substr(0, identity.size()) != identity) return Ownership::Unknown;
  const auto route = receipt.substr(identity.size());
  if (route == "borrowed") return Ownership::Borrowed;
  if (route == "owned") return Ownership::Owned;
  return Ownership::Unknown;
}

struct StartupCapabilities {
  bool gpu_packaged;
  bool gpu_page_compatible;
  bool retrying_cpu;
  bool require_diagnostic_gpu;
};

// One instance per launch generation. It selects a backend, not a driver:
// admission, probes and module operations stay in the GPU owner.
class Startup {
 public:
  Startup(const std::string& session, unsigned generation, std::string_view preference,
          StartupCapabilities caps)
      : session_(session), generation_(generation), retrying_cpu_(caps.retrying_cpu),
        require_diagnostic_gpu_(caps.require_diagnostic_gpu) {
    mode_ = preference == "off" ? PEN_GPU_MODE_OFF : preference == "auto" ? PEN_GPU_MODE_AUTO :
        preference == "required" ? PEN_GPU_MODE_REQUIRED : PEN_GPU_MODE_UNKNOWN;
    if (mode_ == PEN_GPU_MODE_UNKNOWN) {
      Fail(PEN_GPU_CONFIG, 2);
    } else if (mode_ == PEN_GPU_MODE_OFF) {
      backend_ = Backend::CpuOff;
    } else if (!caps.gpu_packaged || !caps.gpu_page_compatible) {
      if (mode_ == PEN_GPU_MODE_REQUIRED) Fail(PEN_GPU_PAGE_LAYOUT, 91);
      else backend_ = Backend::CpuUnavailable;
    } else if (retrying_cpu_) {
      backend_ = Backend::CpuFallback;
    }
  }

  pen_gpu_mode mode() const { return mode_; }
  bool needs_owner() const { return backend_ == Backend::Pending && !failure_code_; }
  bool accelerated() const { return backend_ == Backend::Mali; }
  bool presented() const { return presented_; }
  bool probe_timed_out() const { return probe_timed_out_; }
  bool weston_ready() const { return weston_ready_; }
  int failure_code() const { return failure_code_; }
  pen_gpu_stage first_failure() const { return first_failure_; }
  Ownership ownership() const { return ownership_; }
  std::vector<std::string> WestonArguments(const std::string& root, const std::string&,
      const std::string& scanout_width, const std::string& scanout_height, int rotation) const {
    // Geometry has already been resolved and validated by the host. Weston
    // interprets transforms in the opposite direction to the host convention.
    const char* transforms[] = {"normal", "rotate-270", "rotate-180", "rotate-90"};
    return {"--backend=headless-backend.so", "--shell=" + root + "/modules/pen-shell.so",
        accelerated() ? "--use-gl" : "--use-pixman", "--width=" + scanout_width,
        "--height=" + scanout_height, "--transform=" + std::string(transforms[rotation / 90]),
        "--scale=1", "--idle-time=0", "--socket=pen-chromium", "--no-config", "--log=/dev/stderr"};
  }
  const char* profile() const {
    switch (backend_) {
      case Backend::CpuOff: return "cpu-off";
      case Backend::CpuUnavailable: return "cpu-unavailable";
      case Backend::CpuFallback: return "cpu-fallback";
      case Backend::Mali: return "gpu";
      default: return "";
    }
  }
  pen_gpu_result diagnostic_result() const {
    switch (backend_) {
      case Backend::CpuOff: return PEN_GPU_OFF;
      case Backend::CpuUnavailable: return PEN_GPU_UNAVAILABLE;
      case Backend::CpuFallback: return PEN_GPU_FALLBACK;
      case Backend::Mali: return PEN_GPU_ACTIVE;
      default: return PEN_GPU_PENDING;
    }
  }
  void OwnerResult(std::string_view profile, bool ready, bool timed_out, Ownership owner) {
    if (!needs_owner()) return;
    ownership_ = owner;
    probe_timed_out_ = timed_out;
    if (ready && !timed_out) {
      if (profile == "gpu") backend_ = Backend::Mali;
      else if (profile == "cpu-fallback") backend_ = Backend::CpuFallback;
      else if (profile == "cpu-unavailable") backend_ = Backend::CpuUnavailable;
    }
    if (backend_ == Backend::Pending || (mode_ == PEN_GPU_MODE_REQUIRED && !accelerated()))
      Fail(PEN_GPU_PROBE_RESULT, 91);
    else if (!accelerated())
      first_failure_ = PEN_GPU_PROBE_RESULT; // See owner/probe traces for the actual operation.
  }
  void WestonReady() { weston_ready_ = true; }
  bool AcceptsPresentation(std::string_view bytes, long browser_pid) const {
    return weston_ready_ && !presented_ && browser_pid > 1 &&
        bytes == PresentationReceipt(session_, generation_, browser_pid);
  }
  void Presented() { presented_ = true; }
  void Fail(pen_gpu_stage stage, int code) {
    if (first_failure_ == PEN_GPU_STAGES) first_failure_ = stage;
    if (!failure_code_) failure_code_ = code;
  }
  bool RetryOnCpu(int exit, bool stopping, bool released) const {
    return !stopping && released && (accelerated() || probe_timed_out_) && !presented_ &&
        !retrying_cpu_ && !require_diagnostic_gpu_ && mode_ == PEN_GPU_MODE_AUTO &&
        (exit < pen_update::kInstallExitCode || exit > 76);
  }

 private:
  std::string session_;
  unsigned generation_;
  bool retrying_cpu_;
  bool require_diagnostic_gpu_;
  pen_gpu_mode mode_;
  Backend backend_ = Backend::Pending;
  Ownership ownership_ = Ownership::Unknown;
  bool probe_timed_out_ = false;
  bool weston_ready_ = false;
  bool presented_ = false;
  int failure_code_ = 0;
  pen_gpu_stage first_failure_ = PEN_GPU_STAGES;
};
}  // namespace pen::platform
