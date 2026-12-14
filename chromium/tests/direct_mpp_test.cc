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
// Fault injection for the real adapter, using the pinned public MPP ABI.
#include "../media/pen_mpp.h"
#include <mpp_buffer.h>
#include <mpp_frame.h>
#include <mpp_packet.h>
#include <rk_mpi.h>

#include <cassert>
#include <cstring>
#include <deque>
#include <fcntl.h>
#include <thread>
#include <unistd.h>

namespace {
struct Packet { int64_t pts = 0; bool eos = false; };
struct Frame {
  uint32_t info = 0, eos = 0, error = 0, discard = 0, mode = 0;
  uint32_t width = 64, height = 64, stride = 64, vstride = 64, x = 0, y = 0;
  MppFrameFormat format = MPP_FMT_YUV420SP;
  bool buffer = true;
  size_t bytes = 64 * 64 * 3 / 2;
  int fd = open("/dev/zero", O_RDONLY | O_CLOEXEC);
  ~Frame() { close(fd); }
};
Frame& F(MppFrame value) { return *static_cast<Frame*>(value); }
std::deque<MppFrame> queued;
int contexts = 0, groups = 0, frames = 0, gets = 0;
bool queue_full = false, reset_failure = false, configure_failure = false;
bool partial_packet_failure = false, partial_group_failure = false;
bool low_delay_failure = false;
bool hevc_unavailable = false;
MppCodingType last_codec = MPP_VIDEO_CodingUnused;
RK_U32 last_immediate = 99;
uint32_t last_group_type = MPP_BUFFER_TYPE_NORMAL;
int packets = 0;
MPP_RET Put(MppCtx, MppPacket) { return queue_full ? MPP_ERR_BUFFER_FULL : MPP_OK; }
MPP_RET Get(MppCtx, MppFrame* result) {
  ++gets;
  if (queued.empty()) { *result = nullptr; return MPP_ERR_TIMEOUT; }
  *result = queued.front(); queued.pop_front(); return MPP_OK;
}
MPP_RET Control(MppCtx, MpiCmd command, MppParam parameter) {
  if (command == MPP_SET_INPUT_TIMEOUT || command == MPP_SET_OUTPUT_TIMEOUT)
    assert(*static_cast<RK_S64*>(parameter) == 0);
  if (configure_failure && command == MPP_DEC_SET_INFO_CHANGE_READY) return MPP_ERR_VALUE;
  if (command == MPP_DEC_SET_IMMEDIATE_OUT) {
    assert(*static_cast<RK_U32*>(parameter) <= 1);
    last_immediate = *static_cast<RK_U32*>(parameter);
    if (low_delay_failure) return MPP_ERR_VALUE;
  }
  return MPP_OK;
}
MPP_RET Reset(MppCtx) { return reset_failure ? MPP_ERR_VPUHW : MPP_OK; }
MppApi api{};
Frame* Enqueue(bool info = false) {
  auto* frame = new Frame; ++frames; frame->info = info; queued.push_back(frame); return frame;
}
PenMppDecoder* Create() {
  PenMppConfig config{sizeof(config), 0}; auto* decoder = pen_mpp_create(&config); assert(decoder); return decoder;
}
void Configure(PenMppDecoder* decoder) {
  Enqueue(true); PenMppFrame* frame = nullptr;
  assert(pen_mpp_receive(decoder, &frame) == PEN_MPP_AGAIN && !frame);
}
PenMppFrame* Receive(PenMppDecoder* decoder) {
  Enqueue(); PenMppFrame* frame = nullptr; assert(pen_mpp_receive(decoder, &frame) == PEN_MPP_OK); return frame;
}
}

extern "C" {
MPP_RET mpp_create(MppCtx* context, MppApi** result) {
  api.decode_put_packet = Put; api.decode_get_frame = Get; api.control = Control; api.reset = Reset;
  *context = new int(1); *result = &api; ++contexts; return MPP_OK;
}
MPP_RET mpp_init(MppCtx, MppCtxType type, MppCodingType codec) {
  assert(type == MPP_CTX_DEC && (codec == MPP_VIDEO_CodingAVC || codec == MPP_VIDEO_CodingHEVC));
  last_codec = codec;
  return codec == MPP_VIDEO_CodingHEVC && hevc_unavailable ? MPP_ERR_VPUHW : MPP_OK;
}
MPP_RET mpp_destroy(MppCtx context) { delete static_cast<int*>(context); --contexts; return MPP_OK; }
MPP_RET mpp_packet_init(MppPacket* result, void*, size_t) {
  *result = new Packet; ++packets; return partial_packet_failure ? MPP_ERR_MALLOC : MPP_OK;
}
MPP_RET mpp_packet_deinit(MppPacket* packet) { delete static_cast<Packet*>(*packet); *packet = nullptr; --packets; return MPP_OK; }
void mpp_packet_set_pts(MppPacket packet, RK_S64 pts) { static_cast<Packet*>(packet)->pts = pts; }
MPP_RET mpp_packet_set_eos(MppPacket packet) { static_cast<Packet*>(packet)->eos = true; return MPP_OK; }
MPP_RET mpp_buffer_group_get(MppBufferGroup* result, MppBufferType type, MppBufferMode mode, const char*, const char*) {
  static_assert(sizeof(type) == sizeof(last_group_type));
  std::memcpy(&last_group_type, &type, sizeof(type));
  assert((last_group_type & ~MPP_BUFFER_FLAGS_CACHABLE) == MPP_BUFFER_TYPE_DRM && mode == MPP_BUFFER_INTERNAL);
  *result = new int(1); ++groups; return partial_group_failure ? MPP_ERR_MALLOC : MPP_OK;
}
MPP_RET mpp_buffer_group_put(MppBufferGroup group) { delete static_cast<int*>(group); --groups; return MPP_OK; }
MPP_RET mpp_buffer_group_limit_config(MppBufferGroup, size_t size, RK_S32 count) {
  assert(size > 0 && count == 24); return MPP_OK;
}
MPP_RET mpp_frame_deinit(MppFrame* frame) { delete static_cast<Frame*>(*frame); *frame = nullptr; --frames; return MPP_OK; }
MppBuffer mpp_frame_get_buffer(const MppFrame frame) { return F(frame).buffer ? frame : nullptr; }
int mpp_buffer_get_fd_with_caller(MppBuffer buffer, const char*) { return F(buffer).fd; }
size_t mpp_buffer_get_size_with_caller(MppBuffer buffer, const char*) { return F(buffer).bytes; }
#define GET(name, member) RK_U32 mpp_frame_get_##name(const MppFrame frame) { return F(frame).member; }
GET(width, width) GET(height, height) GET(hor_stride, stride) GET(ver_stride, vstride)
GET(offset_x, x) GET(offset_y, y) GET(mode, mode) GET(eos, eos) GET(info_change, info)
GET(errinfo, error) GET(discard, discard)
#undef GET
size_t mpp_frame_get_buf_size(const MppFrame frame) { return F(frame).bytes; }
MppFrameFormat mpp_frame_get_fmt(MppFrame frame) { return F(frame).format; }
RK_S64 mpp_frame_get_pts(const MppFrame) { return 12345; }
MppFrameColorRange mpp_frame_get_color_range(const MppFrame) { return MPP_FRAME_RANGE_MPEG; }
MppFrameColorPrimaries mpp_frame_get_color_primaries(const MppFrame) { return MPP_FRAME_PRI_BT709; }
MppFrameColorTransferCharacteristic mpp_frame_get_color_trc(const MppFrame) { return MPP_FRAME_TRC_BT709; }
MppFrameColorSpace mpp_frame_get_colorspace(const MppFrame) { return MPP_FRAME_SPC_BT709; }
}

int main() {
  assert(pen_mpp_abi_version() == 1);
  for (bool hevc : {false, true}) for (uint32_t width : {1920u, 2856u, 3840u, 3841u}) {
    PenMppConfig config{sizeof(config), 0};
    auto* candidate=pen_mpp_create_codec(&config, hevc ? PEN_MPP_CODEC_HEVC_MAIN : PEN_MPP_CODEC_H264);
    assert(candidate);
    auto shape=[&](Frame* frame) {
      frame->width=width;frame->height=720;frame->stride=(width+63)&~63u;
      frame->vstride=720;frame->bytes=size_t(frame->stride)*720*3/2;
    };
    shape(Enqueue(true));PenMppFrame* output=nullptr;
    const bool supported=width<=(hevc ? 1920u : 3840u);
    assert(pen_mpp_receive(candidate,&output)==(supported ? PEN_MPP_AGAIN : PEN_MPP_ERROR));
    assert(!output);
    if(supported) {
      shape(Enqueue());assert(pen_mpp_receive(candidate,&output)==PEN_MPP_OK);
      PenMppFrameInfo info{};info.size=sizeof(info);assert(pen_mpp_frame_info(output,&info));
      assert(info.width==width && info.height==720);pen_mpp_release(output);
    }
    pen_mpp_destroy(candidate);assert(!contexts && !groups && !frames);
  }
  assert(!pen_mpp_create(nullptr)); PenMppConfig bad{0, 0}; assert(!pen_mpp_create(&bad));
  auto* decoder = Create(); Configure(decoder);
  assert(last_group_type == MPP_BUFFER_TYPE_DRM);
  assert(pen_mpp_set_low_delay(decoder, 1) == PEN_MPP_OK);
  assert(last_immediate == 1);
  const unsigned char bytes[] = {0, 0, 1, 0x65};
  queue_full = true; assert(pen_mpp_submit(decoder, bytes, sizeof(bytes), 10, 0) == PEN_MPP_AGAIN);
  queue_full = false; assert(pen_mpp_submit(decoder, bytes, sizeof(bytes), 10, 0) == PEN_MPP_OK);
  PenMppFrame* held[4]; for (auto& frame : held) frame = Receive(decoder);
  PenMppFrame* output = nullptr; int before = gets;
  assert(pen_mpp_receive(decoder, &output) == PEN_MPP_AGAIN && gets == before);
  PenMppFrameInfo info{}; info.size = sizeof(info); assert(pen_mpp_frame_info(held[0], &info));
  assert(info.uv_offset == 4096 && info.buffer_size == 6144 && info.pts_us == 12345);
  assert(fcntl(info.fd, F_GETFD) & FD_CLOEXEC);
  assert(pen_mpp_reset(decoder) == PEN_MPP_OK && groups == 1);
  assert(pen_mpp_set_low_delay(decoder, 0) == PEN_MPP_OK);
  assert(last_immediate == 0);
  for (auto& frame : held) { pen_mpp_release(frame); frame = nullptr; }
  assert(groups == 1 && contexts == 1);
  held[0] = Receive(decoder); Configure(decoder);
  assert(groups == 2); pen_mpp_release(held[0]); held[0] = nullptr; assert(groups == 1);
  Enqueue()->discard = 1; assert(pen_mpp_receive(decoder, &output) == PEN_MPP_DROPPED);
  held[0] = Receive(decoder); assert(pen_mpp_frame_info(held[0], &info)); int fd = info.fd;
  pen_mpp_destroy(decoder); assert(contexts == 1 && fcntl(fd, F_GETFD) >= 0);
  std::thread releaser([&] { pen_mpp_release(held[0]); }); releaser.join();
  assert(!contexts && !groups && !frames && fcntl(fd, F_GETFD) == -1);

  decoder = Create(); Configure(decoder);
  assert(pen_mpp_submit(decoder, nullptr, 0, 0, 1) == PEN_MPP_OK);
  auto* eof = Enqueue(); eof->buffer = false; eof->eos = 1;
  assert(pen_mpp_receive(decoder, &output) == PEN_MPP_END);
  assert(pen_mpp_receive(decoder, &output) == PEN_MPP_END);
  assert(pen_mpp_reset(decoder) == PEN_MPP_OK); Configure(decoder);
  Enqueue()->format = MPP_FMT_YUV420SP_10BIT;
  assert(pen_mpp_receive(decoder, &output) == PEN_MPP_ERROR && !output);
  assert(std::strstr(pen_mpp_error(decoder), "layout")); pen_mpp_destroy(decoder);

  decoder = Create(); configure_failure = true; Enqueue(true);
  assert(pen_mpp_receive(decoder, &output) == PEN_MPP_ERROR && groups == 1);
  pen_mpp_destroy(decoder); configure_failure = false;
  decoder = Create(); reset_failure = true;
  assert(pen_mpp_reset(decoder) == PEN_MPP_ERROR); pen_mpp_destroy(decoder); reset_failure = false;
  decoder = Create(); Enqueue(true)->stride = 32;
  assert(pen_mpp_receive(decoder, &output) == PEN_MPP_ERROR); pen_mpp_destroy(decoder);
  decoder = Create(); partial_group_failure = true; Enqueue(true);
  assert(pen_mpp_receive(decoder, &output) == PEN_MPP_ERROR && !groups); pen_mpp_destroy(decoder);
  partial_group_failure = false; decoder = Create(); partial_packet_failure = true;
  assert(pen_mpp_submit(decoder, bytes, sizeof(bytes), 0, 0) == PEN_MPP_ERROR && !packets);
  pen_mpp_destroy(decoder); partial_packet_failure = false;
  decoder = Create(); low_delay_failure = true;
  assert(pen_mpp_set_low_delay(decoder, 1) == PEN_MPP_ERROR); pen_mpp_destroy(decoder); low_delay_failure = false;
  decoder = Create(); assert(pen_mpp_submit(decoder, bytes, sizeof(bytes), 0, 0) == PEN_MPP_OK);
  assert(pen_mpp_set_low_delay(decoder, 1) == PEN_MPP_ERROR); pen_mpp_destroy(decoder);
  assert(pen_mpp_set_output_cacheable(nullptr, 1) == PEN_MPP_ERROR);
  decoder = Create();
  assert(pen_mpp_set_output_cacheable(decoder, -1) == PEN_MPP_ERROR);
  assert(pen_mpp_set_output_cacheable(decoder, 2) == PEN_MPP_ERROR);
  assert(pen_mpp_set_output_cacheable(decoder, 0) == PEN_MPP_OK);
  assert(pen_mpp_set_output_cacheable(decoder, 1) == PEN_MPP_OK);
  Configure(decoder);
  assert(last_group_type == (MPP_BUFFER_TYPE_DRM | MPP_BUFFER_FLAGS_CACHABLE));
  assert(pen_mpp_set_output_cacheable(decoder, 0) == PEN_MPP_ERROR);
  assert(pen_mpp_reset(decoder) == PEN_MPP_OK);
  assert(pen_mpp_set_output_cacheable(decoder, 0) == PEN_MPP_ERROR);
  pen_mpp_destroy(decoder);
  decoder = Create(); assert(pen_mpp_submit(decoder, bytes, sizeof(bytes), 0, 0) == PEN_MPP_OK);
  assert(pen_mpp_set_output_cacheable(decoder, 1) == PEN_MPP_ERROR);pen_mpp_destroy(decoder);
  decoder = Create(); Configure(decoder); close(Enqueue()->fd);
  assert(pen_mpp_receive(decoder, &output) == PEN_MPP_ERROR && !output); pen_mpp_destroy(decoder);
  assert(!contexts && !groups && !frames && !packets && queued.empty());
  PenMppConfig config{sizeof(config), 0};
  assert(!pen_mpp_create_codec(&config, 2));
  assert(!pen_mpp_create_codec(nullptr, PEN_MPP_CODEC_HEVC_MAIN));
  hevc_unavailable = true;
  assert(!pen_mpp_create_codec(&config, PEN_MPP_CODEC_HEVC_MAIN) && !contexts);
  decoder = Create(); assert(last_codec == MPP_VIDEO_CodingAVC); pen_mpp_destroy(decoder);
  hevc_unavailable = false;
  decoder = pen_mpp_create_codec(&config, PEN_MPP_CODEC_HEVC_MAIN);
  assert(decoder && last_codec == MPP_VIDEO_CodingHEVC); Configure(decoder);
  assert(pen_mpp_set_low_delay(decoder, 1) == PEN_MPP_OK);
  assert(last_immediate == 0);  // A latency hint must not bypass HEVC POC ordering.
  held[0] = Receive(decoder);
  pen_mpp_destroy(decoder); assert(contexts == 1);
  pen_mpp_release(held[0]); assert(!contexts && !groups);
  decoder = pen_mpp_create_codec(&config, PEN_MPP_CODEC_HEVC_MAIN); Configure(decoder);
  Enqueue()->format = MPP_FMT_YUV420SP_10BIT;
  assert(pen_mpp_receive(decoder, &output) == PEN_MPP_ERROR && !output);
  pen_mpp_destroy(decoder);
  assert(!contexts && !groups && !frames && !packets && queued.empty());
}
