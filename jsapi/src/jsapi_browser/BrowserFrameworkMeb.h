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
#include <cstddef>
#include <cstdint>
#include <cstring>
namespace browser { namespace framework {
// Verified MEB firmware ELF SHA256 2baaeac4c3cd6d6b990a5694431a367d8946d6ce7631a6929e92de5d64f0f4f4.
// Symbol metadata/fingerprints only; no vendor instruction bytes are bundled.
struct MebSymbol { const char* name; uintptr_t original, offset; size_t size; uint64_t digest; };
inline const MebSymbol* mebSymbol(const char* name, uintptr_t original) {
  static const MebSymbol symbols[] = {
    {"_ZN6falcon22TopSettingPanelGestureC1EPNS_12SettingPanelE",0x2fb0f0,0x2f9f60,0x40,UINT64_C(0x3eca86c14cec994b)},
    {"_ZN6falcon25BottomSettingPanelGestureC1Ev",0x2fb130,0x2f9fa0,0x38,UINT64_C(0x914d33bbb342dcd7)},
    {"_ZN7greenui13WindowManager14getDeviceWidthEv",0x666900,0x665300,0x18,UINT64_C(0xf028ebf7d1c4c00c)},
    {"_ZN7greenui13WindowManager15getDeviceHeightEv",0x666920,0x665320,0x18,UINT64_C(0x9b8e0db97e0c8ba0)},
    {"_ZN7greenui13WindowManager18dispatchTouchEventENS_11MotionEventE",0x666aa0,0x6654a0,0x300,UINT64_C(0x38533ed47128c33d)},
    {"_ZN7greenui13WindowManager20disableLeftSwipeBackEv",0x667400,0x665e00,0x30,UINT64_C(0x6f5b503f39457c5d)},
    {"_ZN7greenui13WindowManager8instanceEv",0x6664e0,0x664ee0,0x90,UINT64_C(0xb3cfc188cd5122f1)},
    {"_ZN7greenui15TopSwipeGesture12onTouchEventERNS_11MotionEventE",0x66b2d0,0x669cd0,0x334,UINT64_C(0x8e4b2e4b710e8af5)},
    {"_ZN7greenui16InputMethodProxy18getSoftInputHeightEv",0x46e710,0x46d110,0x80,UINT64_C(0x92eaf89b52f7fd3c)},
    {"_ZN7greenui16InputMethodProxy8instanceEv",0x46ebc0,0x46d5c0,0x90,UINT64_C(0x93e64f4f5279f3a8)},
    {"_ZN7greenui18BottomSwipeGesture12onTouchEventERNS_11MotionEventE",0x6682b0,0x666cb0,0x538,UINT64_C(0x95922e4188dbcd71)},
    {"_ZN7greenui18BottomSwipeGestureC1Eff",0x6687f0,0x6671f0,0x4e4,UINT64_C(0x33cc80bd6c50a6c9)},
    {"_ZN7greenui20LeftSwipeBackGesture12onTouchEventERNS_11MotionEventE",0x66ad50,0x669750,0x4f8,UINT64_C(0x9112dd18bcb9eff9)},
    {"_ZN7greenui7NWindow12getDecorViewEv",0x46f830,0x46e230,0x38,UINT64_C(0x2953223222420bab)},
    {"_ZNK7greenui13WindowManager16getFocusedWindowEv",0x666580,0x664f80,0x64,UINT64_C(0x4d07f81a4010908e)},
    {"_ZNK7greenui13WindowManager20getRenderableWindowsERSt6vectorIPNS_6WindowESaIS3_EEii",0x667b50,0x666550,0x164,UINT64_C(0xb1cd91cbf748d885)},
    {"_ZNK7greenui4View11isClickableEv",0x48a020,0x488a20,0xc,UINT64_C(0xdc0c90276aedd072)},
    {"_ZNK7greenui4View13getBackgroundEv",0x48a6a0,0x4890a0,0x8,UINT64_C(0xe95547a9bdbeb1da)},
    {"_ZNK7greenui4View15isLongClickableEv",0x48a1b0,0x488bb0,0xc,UINT64_C(0xed29272e7d55bd51)},
    {"_ZNK7greenui4View18getBackgroundColorEv",0x48a690,0x489090,0x8,UINT64_C(0x2941d63f89048cd2)},
    {"_ZNK7greenui4View6getTopEv",0x489a80,0x488480,0x8,UINT64_C(0xfc17079e1f329fb6)},
    {"_ZNK7greenui4View7getLeftEv",0x489a60,0x488460,0x8,UINT64_C(0x864851ddb18a80a2)},
    {"_ZNK7greenui4View8getAlphaEv",0x48a6b0,0x4890b0,0x8,UINT64_C(0x47c520e18783d8d2)},
    {"_ZNK7greenui4View8getWidthEv",0x489b70,0x488570,0x10,UINT64_C(0x380ed50c9d4e9680)},
    {"_ZNK7greenui4View9getHeightEv",0x489b80,0x488580,0x10,UINT64_C(0xc37414cd04023400)},
    {"_ZNK7greenui4View9isVisibleEv",0x489d00,0x488700,0x10,UINT64_C(0x7b3c202f5e416695)},
    {"_ZNK7greenui6Window6getTopEv",0x665de0,0x6647e0,0x8,UINT64_C(0xf5c266f4c5b36ebe)},
    {"_ZNK7greenui6Window7getLeftEv",0x665dd0,0x6647d0,0x8,UINT64_C(0x2ed55bb1a773262a)},
    {"_ZNK7greenui6Window8getFlagsEv",0x665e20,0x664820,0x8,UINT64_C(0x8962699488d3dfa6)},
    {"_ZNK7greenui6Window8getLayerEv",0x665df0,0x6647f0,0x8,UINT64_C(0xc2c65ecc48e64192)},
    {"_ZNK7greenui7NWindow8getWidthEv",0x46f6d0,0x46e0d0,0x8,UINT64_C(0x71d7c8a014d03d1e)},
    {"_ZNK7greenui7NWindow9getHeightEv",0x46f6e0,0x46e0e0,0x8,UINT64_C(0x47d12fcb2b1932f2)},
    {"_ZNK7greenui7NWindow9isShowingEv",0x46f6f0,0x46e0f0,0x8,UINT64_C(0x6c755b4a7021a01a)},
    {"_ZNK7greenui9ViewGroup10getChildAtEi",0x48fc50,0x48e650,0x2c,UINT64_C(0x545cf87f3ab3e577)},
    {"_ZNK7greenui9ViewGroup13getChildCountEv",0x48ed10,0x48d710,0x10,UINT64_C(0x1462854e475c607)},
    {"_ZTIN7greenui4ViewE",0x9fe3d0,0x9fb530,0,0},
    {"_ZTIN7greenui9ViewGroupE",0x9fe678,0x9fb7d8,0,0},
    {"falcon_entry",0x2c6700,0x2c5570,0xbd8,UINT64_C(0x597b9f0274ad0868)},
  };
  for (const auto& symbol : symbols)
    if (original == symbol.original && !std::strcmp(name, symbol.name)) return &symbol;
  return nullptr;
}
inline uint64_t frameworkCodeHash(const void* address, size_t size) {
  uint64_t hash = UINT64_C(0xcbf29ce484222325);
  const auto* bytes = static_cast<const uint8_t*>(address);
  for (size_t i = 0; i < size; ++i) hash = (hash ^ bytes[i]) * UINT64_C(0x100000001b3);
  return hash;
}
} }
