// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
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
// Independently rebuilt preferred sources; this binding is not hardware approval.
inline constexpr char kSourceManifestSha[] = "ed7490d1ec047da89258fbefe42e0bcfdc84774e2b91056a967fd077cf129b7c";
inline constexpr char kSourceArchiveSha[] = "1b089e57ffa96d6b5064dbdc0aecdeb6e847540ec448f356c85fb5bc4d8df2ae";
struct StockTarget { const char* compatible; const char* boot; bool enabled; };
inline constexpr StockTarget kTargets[] = {
  {"rockchip,rk3562-orange-v10","7a18773f0b319a9d67a5768ec04607b5d52976c27f6ad3b102a6fde8989c63c9",false},
  {"rockchip,rk3562-y02-v10","a168ae4d4ae635b45f35bf86bba747d8056c24bc1d964620daa10a19fcae3cf0",true},
};
}  // namespace pen::gpu
#endif
