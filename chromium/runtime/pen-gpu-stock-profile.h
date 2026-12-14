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
// Measured stock targets only. Equal uname strings never authorize another ABI.
#ifndef PEN_GPU_STOCK_PROFILE_H_
#define PEN_GPU_STOCK_PROFILE_H_
namespace pen::gpu {
inline constexpr char kKernelPolicy[] = "stock-owned-development-v1";
struct ModulePin { const char* name; const char* sha; const char* note; };
inline constexpr ModulePin kModules[] = {
  {"pen_gpu_power","fca8cae862dc1992a3b9e9dd4102f6210bc87283ef71ddd63b8157d22f8fdd31",
    "091df77898116b3cb0d097a2e238bfc5c966828ecc26afb23156f2b60dcbb3cc"},
  {"pen_gpu_platform","f0b1d53bb1fffc14ba80dc3e8c860f8a84ead7ee2bbc5a2c94d39387e0d7562a",
    "eb39c69fbb5b217e0fb9530c022aaa5d127b72eb0b6d59b0d99c9a179e79eaa5"},
  {"bifrost_kbase","f7c960b7c201be3b7c84389dc63e3e16d40f8db50a765521d164c2400d169670",
    "62073683d2a7a17ddc8b4a13889ecd5ee1a0dcba715b6b26c9de9de438443045"},
};
// Fresh independent-root rebuild: all three module bytes match the pins above.
// Source/receipt qualification does not grant hardware or public-release approval.
inline constexpr char kSourceManifestSha[] = "c05227fd209db5c794f98cfa93355035f62c601dbfb059f972e65a0e9358828a";
inline constexpr char kSourceArchiveSha[] = "5de13b4a842d132fd2a1ab32ab6f2f52cb466213eaed6df2c4738a7489309281";
inline constexpr char kSourceProjectSha[] = "4352eb68fae067a65bcac711bf2a75b0d7f54dbd2d19ea4bc7c7781b0df5852a";
struct StockTarget { const char* compatible; const char* boot; bool enabled; };
inline constexpr StockTarget kTargets[] = {
  {"rockchip,rk3562-orange-v10","7a18773f0b319a9d67a5768ec04607b5d52976c27f6ad3b102a6fde8989c63c9",false},
  {"rockchip,rk3562-y02-v10","a168ae4d4ae635b45f35bf86bba747d8056c24bc1d964620daa10a19fcae3cf0",true},
};
}  // namespace pen::gpu
#endif
