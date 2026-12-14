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
#ifndef PEN_MPP_ENCODER_H_
#define PEN_MPP_ENCODER_H_
#include <stddef.h>
#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif

typedef struct PenMppEncoder PenMppEncoder;
typedef enum { PEN_ENCODE_OK=0, PEN_ENCODE_FAILED=-1, PEN_ENCODE_INVALID=-2 } PenEncodeStatus;
typedef struct {
  uint32_t size, width, height, bitrate, framerate, gop, level;
  // Zero selects CBR; nonzero selects VBR and must be >= bitrate.
  uint32_t peak_bitrate;
} PenEncodeConfig;
typedef struct {
  uint32_t size;
  const uint8_t* y;
  size_t y_bytes;
  uint32_t y_stride;
  const uint8_t* uv;
  size_t uv_bytes;
  uint32_t uv_stride;
  int64_t pts_us;
  uint32_t force_keyframe;
  // ISO color IDs; range is 0 unspecified, 1 limited, 2 full. No color
  // conversion is implied: these describe the supplied NV12 sample values.
  uint32_t color_range, color_primaries, color_transfer, color_matrix;
} PenEncodeInput;
typedef struct {
  uint32_t size;
  size_t bytes;
  int64_t pts_us;
  uint32_t keyframe;
} PenEncodeOutput;

// Versioned, independent of the decoder ABI. H264 baseline Annex-B only.
// All calls, including destruction, run on one caller-owned encoding sequence,
// never the browser UI thread. The normal MPP task API may wait for hardware.
// Failed/ambiguous submissions poison this context and are never retried.
uint32_t pen_mpp_encoder_abi_version(void);
PenMppEncoder* pen_mpp_encoder_create(const PenEncodeConfig*);
size_t pen_mpp_encoder_capacity(const PenMppEncoder*);
PenEncodeStatus pen_mpp_encoder_encode(PenMppEncoder*, const PenEncodeInput*,
    void* output, size_t capacity, PenEncodeOutput*);
// ABI 2: apply rates, GOP and effective H264 level together. Dimensions and
// rate-control mode stay fixed; recreate to change them. Failure poisons any
// partially applied native context, and does not accept the requested config.
PenEncodeStatus pen_mpp_encoder_rates(PenMppEncoder*, const PenEncodeConfig*);
const char* pen_mpp_encoder_error(const PenMppEncoder*);
void pen_mpp_encoder_destroy(PenMppEncoder*);

#ifdef __cplusplus
}
#endif
#endif
