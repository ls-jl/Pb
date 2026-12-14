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
#ifndef PEN_MEDIA_MPP_H_
#define PEN_MEDIA_MPP_H_

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef struct PenMppDecoder PenMppDecoder;
typedef struct PenMppFrame PenMppFrame;
typedef enum {
  PEN_MPP_OK = 0,
  PEN_MPP_AGAIN = 1,
  PEN_MPP_END = 2,
  PEN_MPP_DROPPED = 3,
  PEN_MPP_ERROR = -1
} PenMppResult;

typedef struct {
  uint32_t size;
  // Nonzero accepts arbitrary Annex-B chunks. Zero requires complete access units.
  uint32_t split_annex_b;
} PenMppConfig;

typedef enum {
  PEN_MPP_CODEC_H264 = 0,
  PEN_MPP_CODEC_HEVC_MAIN = 1
} PenMppCodec;

typedef struct {
  uint32_t size;
  uint32_t width, height, stride, vertical_stride, offset_x, offset_y;
  uint64_t buffer_size, uv_offset;
  int64_t pts_us;
  // Borrowed linear NV12 DMA-BUF. Keep the frame lease until all consumers finish.
  int32_t fd;
  int32_t color_range, color_primaries, color_transfer, color_matrix;
} PenMppFrameInfo;

// Decoder calls are sequenced by the caller, off the UI thread. Frame release
// may occur on another thread. Destroy does not revoke outstanding frame leases.
// Linear progressive NV12 only. The original create() remains H.264-only.
uint32_t pen_mpp_abi_version(void);
PenMppDecoder* pen_mpp_create(const PenMppConfig* config);
// Additive ABI-v1 entry; unknown codec or unavailable hardware returns null.
// HEVC Main admission is separate from Main10, AFBC and HEVC encoding.
PenMppDecoder* pen_mpp_create_codec(const PenMppConfig* config, uint32_t codec);
// Latency preference before the first accepted packet or after reset. HEVC
// always preserves SPS/POC display order; this hint cannot disable B reordering.
PenMppResult pen_mpp_set_low_delay(PenMppDecoder*, int enabled);
// Optional additive ABI-v1 entry: before any packet or buffer-group creation.
// Default remains uncached. Cacheable CPU readers must pair DMA-BUF START/END.
PenMppResult pen_mpp_set_output_cacheable(PenMppDecoder*, int enabled);
PenMppResult pen_mpp_submit(PenMppDecoder*, const void* bytes, size_t size,
                           int64_t pts_us, int end_of_stream);
// At most four consumer-held frames; the decoder DPB has its own 24-buffer pool.
// On AGAIN the caller retries without replacing or releasing held frames.
PenMppResult pen_mpp_receive(PenMppDecoder*, PenMppFrame** empty_output);
int pen_mpp_frame_info(const PenMppFrame*, PenMppFrameInfo*);
void pen_mpp_release(PenMppFrame*);
PenMppResult pen_mpp_reset(PenMppDecoder*);
const char* pen_mpp_error(const PenMppDecoder*);
void pen_mpp_destroy(PenMppDecoder*);

#ifdef __cplusplus
}
#endif
#endif
