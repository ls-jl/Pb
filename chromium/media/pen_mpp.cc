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
// Uses Rockchip's public Apache-2.0 MPP API; no libv4l-rkmpp implementation.
#include "pen_mpp.h"

#include <atomic>
#include <fcntl.h>
#include <new>
#include <unistd.h>
#include <mpp_buffer.h>
#include <mpp_frame.h>
#include <mpp_packet.h>
#include <rk_mpi.h>

extern "C" int pen_buffer_group_create(MppBufferGroup*, uint32_t);

namespace {
constexpr uint64_t kMaxBuffer = 12 * 1024 * 1024;
constexpr size_t kMaxPacket = 4 * 1024 * 1024;
struct Group {
  std::atomic<unsigned> references{1};
  MppBufferGroup value = nullptr;
};
void ReleaseGroup(Group* group) {
  if (group && group->references.fetch_sub(1) == 1) {
    if (group->value) mpp_buffer_group_put(group->value);
    delete group;
  }
}
}

struct PenMppDecoder {
  std::atomic<unsigned> references{1}, held{0};
  MppCtx context = nullptr;
  MppApi* api = nullptr;
  uint32_t codec = PEN_MPP_CODEC_H264;
  Group* group = nullptr;
  bool eos_sent = false, eos_received = false, failed = false;
  bool started = false;
  bool cacheable_output = false;
  const char* error = "";
  ~PenMppDecoder() {
    if (context) mpp_destroy(context);
    ReleaseGroup(group);
  }
};
struct PenMppFrame {
  PenMppDecoder* owner = nullptr;
  Group* group = nullptr;
  MppFrame value = nullptr;
  PenMppFrameInfo info{};
};

namespace {
void ReleaseDecoder(PenMppDecoder* decoder) {
  if (decoder && decoder->references.fetch_sub(1) == 1) delete decoder;
}
PenMppResult Fail(PenMppDecoder* decoder, const char* reason) {
  if (decoder) { decoder->error = reason; decoder->failed = true; }
  return PEN_MPP_ERROR;
}
bool Layout(uint32_t codec, MppFrame frame, PenMppFrameInfo& info, uint64_t size) {
  info = {};
  info.size = sizeof(info);
  info.width = mpp_frame_get_width(frame);
  info.height = mpp_frame_get_height(frame);
  info.stride = mpp_frame_get_hor_stride(frame);
  info.vertical_stride = mpp_frame_get_ver_stride(frame);
  info.offset_x = mpp_frame_get_offset_x(frame);
  info.offset_y = mpp_frame_get_offset_y(frame);
  if (mpp_frame_get_fmt(frame) != MPP_FMT_YUV420SP || mpp_frame_get_mode(frame) ||
      !info.width || !info.height ||
      info.width > (codec == PEN_MPP_CODEC_H264 ? 3840u : 1920u) || info.height > 1088 ||
      info.stride > 4096 || info.vertical_stride > 2176 ||
      (info.stride | info.vertical_stride | info.offset_x | info.offset_y) & 1 ||
      uint64_t(info.width) + info.offset_x > info.stride ||
      uint64_t(info.height) + info.offset_y > info.vertical_stride) return false;
  info.uv_offset = uint64_t(info.stride) * info.vertical_stride;
  info.buffer_size = size;
  return size <= kMaxBuffer && info.uv_offset + info.uv_offset / 2 <= size;
}
PenMppResult Configure(PenMppDecoder* decoder, MppFrame frame) {
  PenMppFrameInfo info{};
  const size_t size = mpp_frame_get_buf_size(frame);
  if (!Layout(decoder->codec, frame, info, size)) return Fail(decoder, "unsupported info-change layout");
  auto* group = new (std::nothrow) Group;
  if (!group) return Fail(decoder, "buffer group allocation failed");
  const uint32_t type = MPP_BUFFER_TYPE_DRM |
      (decoder->cacheable_output ? MPP_BUFFER_FLAGS_CACHABLE : 0);
  if (pen_buffer_group_create(&group->value, type) != MPP_OK) {
    ReleaseGroup(group);
    return Fail(decoder, "DRM DMA-BUF group unavailable");
  }
  if (mpp_buffer_group_limit_config(group->value, size, 24) != MPP_OK ||
      decoder->api->control(decoder->context, MPP_DEC_SET_EXT_BUF_GROUP, group->value) != MPP_OK) {
    ReleaseGroup(group);
    return Fail(decoder, "buffer group configuration failed");
  }
  auto* previous = decoder->group;
  decoder->group = group;
  ReleaseGroup(previous);
  if (decoder->api->control(decoder->context, MPP_DEC_SET_INFO_CHANGE_READY, nullptr) != MPP_OK)
    return Fail(decoder, "info-change acknowledgement failed");
  return PEN_MPP_AGAIN;
}
}

extern "C" uint32_t pen_mpp_abi_version(void) { return 1; }
extern "C" PenMppResult pen_mpp_set_output_cacheable(PenMppDecoder* decoder, int enabled) {
  if (!decoder || decoder->failed || decoder->started || decoder->group || enabled < 0 || enabled > 1)
    return PEN_MPP_ERROR;
  decoder->cacheable_output = enabled;
  return PEN_MPP_OK;
}
extern "C" PenMppDecoder* pen_mpp_create(const PenMppConfig* config) {
  return pen_mpp_create_codec(config, PEN_MPP_CODEC_H264);
}
extern "C" PenMppDecoder* pen_mpp_create_codec(const PenMppConfig* config, uint32_t codec) {
  if (!config || config->size != sizeof(*config) || config->split_annex_b > 1 ||
      (codec != PEN_MPP_CODEC_H264 && codec != PEN_MPP_CODEC_HEVC_MAIN)) return nullptr;
  auto* decoder = new (std::nothrow) PenMppDecoder;
  if (!decoder) return nullptr;
  decoder->codec = codec;
  RK_U32 split = config->split_annex_b;
  RK_S64 timeout = 0;
  MppFrameFormat format = MPP_FMT_YUV420SP;
  if (mpp_create(&decoder->context, &decoder->api) != MPP_OK || !decoder->api ||
      !decoder->api->control || !decoder->api->reset ||
      !decoder->api->decode_put_packet || !decoder->api->decode_get_frame ||
      decoder->api->control(decoder->context, MPP_DEC_SET_PARSER_SPLIT_MODE, &split) != MPP_OK ||
      mpp_init(decoder->context, MPP_CTX_DEC,
          codec == PEN_MPP_CODEC_H264 ? MPP_VIDEO_CodingAVC : MPP_VIDEO_CodingHEVC) != MPP_OK ||
      decoder->api->control(decoder->context, MPP_SET_INPUT_TIMEOUT, &timeout) != MPP_OK ||
      decoder->api->control(decoder->context, MPP_SET_OUTPUT_TIMEOUT, &timeout) != MPP_OK ||
      decoder->api->control(decoder->context, MPP_DEC_SET_OUTPUT_FORMAT, &format) != MPP_OK) {
    delete decoder;
    return nullptr;
  }
  return decoder;
}

extern "C" PenMppResult pen_mpp_set_low_delay(PenMppDecoder* decoder, int enabled) {
  if (!decoder || decoder->failed) return PEN_MPP_ERROR;
  if (decoder->started || (enabled != 0 && enabled != 1)) return Fail(decoder, "invalid low-delay state");
  // MPP HEVC fast_out emits decode order and bypasses SPS/POC reordering.
  // A Chromium latency hint does not exclude B frames. With zero SPS reorder
  // pictures, the regular HEVC output path already emits without that delay.
  RK_U32 immediate = enabled && decoder->codec == PEN_MPP_CODEC_H264;
  return decoder->api->control(decoder->context, MPP_DEC_SET_IMMEDIATE_OUT, &immediate) == MPP_OK ?
      PEN_MPP_OK : Fail(decoder, "low-delay configuration failed");
}
extern "C" PenMppResult pen_mpp_submit(PenMppDecoder* decoder, const void* bytes,
                                      size_t size, int64_t pts, int eos) {
  if (!decoder || decoder->failed) return PEN_MPP_ERROR;
  if (decoder->eos_sent || (eos != 0 && eos != 1) || size > kMaxPacket ||
      (size && !bytes) || (!size && !eos)) return Fail(decoder, "invalid packet state");
  MppPacket packet = nullptr;
  // MPP copies packets without an MppBuffer before reporting accepted input.
  // The caller retains the original bytes only until this call returns.
  if (mpp_packet_init(&packet, const_cast<void*>(bytes), size) != MPP_OK) {
    if (packet) mpp_packet_deinit(&packet);
    return Fail(decoder, "packet allocation failed");
  }
  mpp_packet_set_pts(packet, pts);
  if (eos && mpp_packet_set_eos(packet) != MPP_OK) {
    mpp_packet_deinit(&packet);
    return Fail(decoder, "packet EOS failed");
  }
  const auto result = decoder->api->decode_put_packet(decoder->context, packet);
  mpp_packet_deinit(&packet);
  if (result == MPP_ERR_BUFFER_FULL || result == MPP_ERR_TIMEOUT) return PEN_MPP_AGAIN;
  if (result != MPP_OK) return Fail(decoder, "packet submission failed");
  decoder->eos_sent = eos;
  decoder->started = true;
  return PEN_MPP_OK;
}

extern "C" PenMppResult pen_mpp_receive(PenMppDecoder* decoder, PenMppFrame** output) {
  if (!decoder || decoder->failed || !output || *output) return PEN_MPP_ERROR;
  if (decoder->eos_received) return PEN_MPP_END;
  if (decoder->held.load() >= 4) return PEN_MPP_AGAIN;
  MppFrame frame = nullptr;
  const auto result = decoder->api->decode_get_frame(decoder->context, &frame);
  if (result != MPP_OK && result != MPP_ERR_TIMEOUT) {
    if (frame) mpp_frame_deinit(&frame);
    return Fail(decoder, "frame receive failed");
  }
  if (!frame) return PEN_MPP_AGAIN;
  if (mpp_frame_get_info_change(frame)) {
    const auto configured = Configure(decoder, frame);
    mpp_frame_deinit(&frame);
    return configured;
  }
  auto buffer = mpp_frame_get_buffer(frame);
  const bool eos = mpp_frame_get_eos(frame);
  if (mpp_frame_get_errinfo(frame) || mpp_frame_get_discard(frame)) {
    mpp_frame_deinit(&frame);
    return eos ? Fail(decoder, "corrupt final frame") : PEN_MPP_DROPPED;
  }
  if (!buffer) {
    mpp_frame_deinit(&frame);
    if (!eos) return Fail(decoder, "frame has no buffer");
    decoder->eos_received = true;
    return PEN_MPP_END;
  }
  PenMppFrameInfo info{};
  if (!decoder->group || !Layout(decoder->codec, frame, info, mpp_buffer_get_size(buffer))) {
    mpp_frame_deinit(&frame);
    return Fail(decoder, "unsupported decoded layout");
  }
  const int fd = fcntl(mpp_buffer_get_fd(buffer), F_DUPFD_CLOEXEC, 3);
  auto* lease = new (std::nothrow) PenMppFrame;
  if (fd < 0 || !lease) {
    if (fd >= 0) close(fd);
    delete lease;
    mpp_frame_deinit(&frame);
    return Fail(decoder, "frame lease allocation failed");
  }
  info.fd = fd;
  info.pts_us = mpp_frame_get_pts(frame);
  info.color_range = mpp_frame_get_color_range(frame);
  info.color_primaries = mpp_frame_get_color_primaries(frame);
  info.color_transfer = mpp_frame_get_color_trc(frame);
  info.color_matrix = mpp_frame_get_colorspace(frame);
  decoder->references.fetch_add(1);
  decoder->held.fetch_add(1);
  decoder->group->references.fetch_add(1);
  lease->owner = decoder; lease->group = decoder->group;
  lease->value = frame; lease->info = info;
  decoder->eos_received = eos;
  *output = lease;
  return PEN_MPP_OK;
}
extern "C" int pen_mpp_frame_info(const PenMppFrame* frame, PenMppFrameInfo* info) {
  if (!frame || !info || info->size != sizeof(*info)) return 0;
  *info = frame->info;
  return 1;
}
extern "C" void pen_mpp_release(PenMppFrame* frame) {
  if (!frame) return;
  close(frame->info.fd);
  mpp_frame_deinit(&frame->value);
  ReleaseGroup(frame->group);
  frame->owner->held.fetch_sub(1);
  ReleaseDecoder(frame->owner);
  delete frame;
}
extern "C" PenMppResult pen_mpp_reset(PenMppDecoder* decoder) {
  if (!decoder || decoder->failed) return PEN_MPP_ERROR;
  if (decoder->api->reset(decoder->context) != MPP_OK) return Fail(decoder, "decoder reset failed");
  // MPP can retain the configured external group across reset. Keep it until
  // replacement succeeds or the context is destroyed, including same-size reuse.
  decoder->eos_sent = decoder->eos_received = false;
  decoder->started = false;
  return PEN_MPP_OK;
}
extern "C" const char* pen_mpp_error(const PenMppDecoder* decoder) {
  return decoder ? decoder->error : "decoder unavailable";
}
extern "C" void pen_mpp_destroy(PenMppDecoder* decoder) { ReleaseDecoder(decoder); }
