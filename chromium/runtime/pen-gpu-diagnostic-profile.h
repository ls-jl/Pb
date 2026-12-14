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
// Closed diagnostic cohort; never used by the production runtime build.
#ifndef PEN_GPU_DIAGNOSTIC_PROFILE_H_
#define PEN_GPU_DIAGNOSTIC_PROFILE_H_
namespace pen::gpu {
inline constexpr char kKernelPolicy[] = "stock-owned-diagnostic-fault-v1";
struct ModulePin { const char* name; const char* sha; const char* note; };
inline constexpr ModulePin kModules[] = {
  {"pen_gpu_power","fca8cae862dc1992a3b9e9dd4102f6210bc87283ef71ddd63b8157d22f8fdd31",
    "091df77898116b3cb0d097a2e238bfc5c966828ecc26afb23156f2b60dcbb3cc"},
  {"pen_gpu_platform","f0b1d53bb1fffc14ba80dc3e8c860f8a84ead7ee2bbc5a2c94d39387e0d7562a",
    "eb39c69fbb5b217e0fb9530c022aaa5d127b72eb0b6d59b0d99c9a179e79eaa5"},
  {"bifrost_kbase","e9c380d4a8ae88b5547a5a37af2aaf7690b3ca513912ef0f6619a230a3a1f4b3",
    "3c7c1887bd337581d90dba8cec6facc4ee3284628bc273d534b85537bab6ac65"},
};
inline constexpr char kSourceManifestSha[] = "5dd3af9cb6f33f9ff791e26709c87eb462979c8878b0e3de76d8715cd1e1127d";
inline constexpr char kSourceArchiveSha[] = "83c38f3dd343d1f8f06e364616414953849d454b81dbdeceddabae3bb6ace130";
struct StockTarget { const char* compatible; const char* boot; bool enabled; };
inline constexpr StockTarget kTargets[] = {
  {"rockchip,rk3562-orange-v10","7a18773f0b319a9d67a5768ec04607b5d52976c27f6ad3b102a6fde8989c63c9",false},
  {"rockchip,rk3562-y02-v10","a168ae4d4ae635b45f35bf86bba747d8056c24bc1d964620daa10a19fcae3cf0",true},
};
}  // namespace pen::gpu
#endif
