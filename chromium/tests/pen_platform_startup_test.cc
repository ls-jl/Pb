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
#include "../runtime/pen-platform-startup.h"
#include "../runtime/pen-firmware-mali.h"
#include <algorithm>
#include <cassert>

int main() {
  using namespace pen::platform;
  const std::string session(32, 'a');
  const StartupCapabilities capable{true, true, false, false};
  Startup cpu(session, 1, "off", capable);
  assert(!cpu.needs_owner() && !cpu.accelerated() && cpu.diagnostic_result() == PEN_GPU_OFF);
  Startup no_gpu(session, 1, "auto", {false, false, false, false});
  assert(!no_gpu.needs_owner() && no_gpu.diagnostic_result() == PEN_GPU_UNAVAILABLE);
  Startup pages(session, 1, "required", {true, false, false, false});
  assert(!pages.needs_owner() && pages.first_failure() == PEN_GPU_PAGE_LAYOUT && pages.failure_code() == 91);

  const auto identity = session + "\n2\n123\n";
  assert(OwnerRoute(identity + "borrowed", identity) == Ownership::Borrowed);
  assert(OwnerRoute(identity + "owned", identity) == Ownership::Owned);
  assert(OwnerRoute(session + "\n1\n123\nowned", identity) == Ownership::Unknown);
  assert(OwnerRoute(identity + "owned\n", identity) == Ownership::Unknown);
  assert(OwnerRoute("", identity) == Ownership::Unknown);

  using namespace pen::gpu;
  unsigned matched = 0;
  auto match = [&](const FirmwareLibrary&) { ++matched; return true; };
  assert(!SelectFirmwareMali(65536, match));
  assert(matched == 0);
  assert(SelectFirmwareMali(4096, match));
  assert(matched == std::size(kFirmwareMali));
  assert(!SelectFirmwareMali(4096,
      [](const FirmwareLibrary& library) { return std::string_view(library.soname) != "/usr/lib/libgbm.so.1"; }));
  assert(FirmwareMaliFromReceipt(identity + kFirmwareMaliReady, identity));
  assert(!FirmwareMaliFromReceipt(identity + "gpu", identity));
  assert(!FirmwareMaliFromReceipt(session + "\n1\n123\n" + kFirmwareMaliReady, identity));
  assert(!FirmwareMaliFromReceipt(identity + kFirmwareMaliReady + "\n", identity));
  const auto r25match = [](const FirmwareLibrary& library) {
    for(const auto& candidate:kFirmwareMaliR25)
      if(std::string_view(library.soname)==candidate.soname &&
          std::string_view(library.sha256)==candidate.sha256)return true;
    return false;
  };
  const auto* r25=SelectFirmwareMali(4096,r25match);
  assert(r25==&kFirmwareMaliStacks[1]);
  assert(!SelectFirmwareMali(65536,r25match));
  assert(FirmwareMaliFromReceipt(identity+r25->ready,identity)==r25);
  assert(!FirmwareMaliFromReceipt(identity+r25->ready+"\n",identity));
  assert(!FirmwareMaliFromReceipt(identity+"gpu-firmware-mali-r26",identity));
  assert(!FirmwareMaliFromReceipt(session+"\n1\n123\n"+r25->ready,identity));
  assert(FirmwareMaliPreload("/runtime",*r25)==
      "/runtime/gpu/mali/lib/libpen-mali-gbm-compat.so:/usr/lib/libmali.so.1:"
      "/usr/lib/libgbm.so.1:/usr/lib/libEGL.so.1:/usr/lib/libGLESv2.so.2");
  assert(!SelectFirmwareMali(4096,[&](const FirmwareLibrary& library) {
    return r25match(library) && std::string_view(library.soname)!="/usr/lib/libGLESv2.so.2";
  }));

  Startup gpu(session, 2, "auto", capable);
  assert(gpu.needs_owner() && !gpu.presented());
  gpu.OwnerResult("gpu", true, false, Ownership::Borrowed);
  assert(gpu.accelerated() && gpu.ownership() == Ownership::Borrowed);
  const auto receipt = pen::PresentationReceipt(session, 2, 123);
  assert(!gpu.AcceptsPresentation(receipt, 123)); // Probe success is not presentation.
  gpu.WestonReady();
  assert(!gpu.AcceptsPresentation(pen::PresentationReceipt(session, 1, 123), 123));
  assert(!gpu.AcceptsPresentation(pen::PresentationReceipt(std::string(32, 'b'), 2, 123), 123));
  assert(!gpu.AcceptsPresentation(receipt, 124));
  assert(gpu.AcceptsPresentation(receipt, 123) && gpu.RetryOnCpu(91, false, true));
  assert(!gpu.RetryOnCpu(91, false, false) && !gpu.RetryOnCpu(91, true, true));
  for(int code : {71, 72, 73, 74, 75, 76}) assert(!gpu.RetryOnCpu(code, false, true));
  gpu.Presented();
  assert(!gpu.AcceptsPresentation(receipt, 123) && !gpu.RetryOnCpu(93, false, true));

  for(const auto owner : {Ownership::Borrowed, Ownership::Owned}) {
    Startup failed(session, 1, "auto", capable);
    failed.OwnerResult(owner == Ownership::Borrowed ? "cpu-fallback" : "cpu-unavailable", true, false, owner);
    assert(failed.ownership() == owner && !failed.accelerated() && !failed.needs_owner());
    failed.Fail(PEN_GPU_WESTON, 93);
    assert(failed.first_failure() == PEN_GPU_PROBE_RESULT);
  }
  Startup timeout(session, 1, "auto", capable);
  timeout.OwnerResult("", false, true, Ownership::Unknown);
  assert(timeout.probe_timed_out() && timeout.RetryOnCpu(91, false, true));
  Startup retry(session, 2, "auto", {true, true, true, false});
  assert(!retry.needs_owner() && retry.diagnostic_result() == PEN_GPU_FALLBACK);

  const char* transforms[] = {"normal", "rotate-270", "rotate-180", "rotate-90"};
  for(int i=0;i<4;++i) {
    const auto args = cpu.WestonArguments("/root", "/work", "280", "936", i*90);
    for(const auto& value : {"--width=280", "--height=936", "--use-pixman"})
      assert(std::count(args.begin(), args.end(), value) == 1);
    assert(std::count(args.begin(), args.end(), "--transform=" + std::string(transforms[i])) == 1);
  }
}
