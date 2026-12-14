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
// Native official-API diagnostic only. Not a browser encoder implementation.
#include "mpp_codec_probe_logic.h"
#include <rk_mpi.h>
#include <mpp_buffer.h>
#include <mpp_frame.h>
#include <mpp_packet.h>
#include <mpp_meta.h>
#include <rk_venc_cfg.h>
#include <rk_venc_rc.h>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <memory>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>
#include <unistd.h>

namespace {
constexpr unsigned kWidth = 320, kHeight = 240, kFrames = 12;
constexpr size_t kPacketSize = 512 * 1024;
using Clock = std::chrono::steady_clock;
struct Result {
  const char* stage = "initial";
  MPP_RET code = MPP_OK;
  unsigned encoded = 0, decoded = 0, parameters = 0;
  size_t bytes = 0;
  bool encoder_eos = false, decoder_eos = false, pixels = true;
  bool Check(MPP_RET value, const char* step) {
    stage = step; code = value;
    if (value != MPP_OK) throw std::runtime_error(step);
    return true;
  }
  void Require(bool value, const char* step) { Check(value ? MPP_OK : MPP_NOK, step); }
};
struct Context {
  MppCtx context = nullptr; MppApi* api = nullptr;
  void Close() { if (context) { mpp_destroy(context); context = nullptr; } }
  ~Context() { Close(); }
};
struct Group {
  MppBufferGroup value = nullptr;
  ~Group() { if (value) mpp_buffer_group_put(value); }
};
struct Job {
  MppFrame frame = nullptr; MppPacket packet = nullptr;
  MppBuffer input = nullptr, output = nullptr;
  ~Job() {
    if (frame) mpp_frame_deinit(&frame);
    if (packet) mpp_packet_deinit(&packet);
    if (input) mpp_buffer_put(input);
    if (output) mpp_buffer_put(output);
  }
};
struct Packet {
  MppPacket value = nullptr;
  ~Packet() { if (value) mpp_packet_deinit(&value); }
};
struct Frame {
  MppFrame value = nullptr;
  ~Frame() { if (value) mpp_frame_deinit(&value); }
};
struct Config {
  MppEncCfg value = nullptr;
  ~Config() { if (value) mpp_enc_cfg_deinit(value); }
};
struct ReadAccess {
  MppBuffer buffer = nullptr; bool active = false;
  ~ReadAccess() { if (active) mpp_buffer_sync_ro_end(buffer); }
  MPP_RET Begin(MppBuffer value) { buffer = value; auto result = mpp_buffer_sync_ro_begin(buffer); active = result == MPP_OK; return result; }
  MPP_RET End() { active = false; return mpp_buffer_sync_ro_end(buffer); }
};
struct AccessUnit { std::vector<uint8_t> bytes; int64_t pts = 0; };
std::vector<AccessUnit> LoadHEVC(Result& result, const char* path) {
  std::ifstream input(path, std::ios::binary | std::ios::ate);
  const auto length = input.tellg();
  result.Require(input && length > 12 && length <= 8 * 1024 * 1024, "fixture-length");
  input.seekg(0); std::vector<uint8_t> bytes(static_cast<size_t>(length));
  result.Require(bool(input.read(reinterpret_cast<char*>(bytes.data()), bytes.size())), "fixture-read");
  size_t offset = 0;
  auto take = [&](unsigned size) {
    result.Require(size <= bytes.size() - offset, "fixture-field-range");
    uint64_t value = 0; for (unsigned i = 0; i < size; ++i) value |= uint64_t{bytes[offset++]} << (8 * i);
    return value;
  };
  result.Require(!std::memcmp(bytes.data(), "PENCODE1", 8), "fixture-magic"); offset = 8;
  result.Require(take(4) == kFrames, "fixture-frame-count");
  std::vector<AccessUnit> result_units;
  for (unsigned i = 0; i < kFrames; ++i) {
    const uint64_t pts = take(8), size = take(4);
    result.Require(pts == uint64_t{i} * 100000 && size && size <= kPacketSize && size <= bytes.size() - offset, "fixture-access-unit");
    auto nals = pen::ProbeAnnexB(bytes.data() + offset, size, true);
    result.Require(nals.valid && nals.picture, "fixture-hevc-annex-b"); result.parameters |= nals.parameters;
    result_units.push_back({std::vector<uint8_t>(bytes.begin() + offset, bytes.begin() + offset + size), static_cast<int64_t>(pts)});
    offset += size; result.bytes += size;
  }
  result.Require(offset == bytes.size() && result.parameters == 7, "fixture-end-and-parameters");
  return result_units;
}
void Deadline(Result& result, Clock::time_point deadline) {
  result.Require(Clock::now() < deadline, "deadline");
}
void Snapshot(const char* name) {
  std::ifstream stream(std::string("/proc/mpp_service/") + name + "/sessions-info");
  std::string line; size_t bytes = 0;
  while (std::getline(stream, line) && bytes < 16384) {
    bytes += line.size();
    std::fprintf(stderr, "KERNEL_SESSION %s %s\n", name, line.c_str());
  }
}
std::vector<AccessUnit> Encode(Result& result, bool hevc, Clock::time_point deadline) {
  Group group;
  std::vector<std::unique_ptr<Job>> jobs;
  std::vector<std::unique_ptr<Packet>> unexpected;
  // Context closes before every caller-owned frame, packet and buffer below.
  Context encoder; Config cfg;
  result.Check(mpp_buffer_group_get_internal(&group.value, MPP_BUFFER_TYPE_DRM), "encoder-group");
  result.Check(mpp_create(&encoder.context, &encoder.api), "encoder-create");
  result.Require(encoder.api && encoder.api->control && encoder.api->encode_put_frame && encoder.api->encode_get_packet, "encoder-interface");
  result.Check(mpp_init(encoder.context, MPP_CTX_ENC, hevc ? MPP_VIDEO_CodingHEVC : MPP_VIDEO_CodingAVC), "encoder-init");
  // Zero input timeout selects MPP's distinct asynchronous frame-queue API.
  // Use the public normal task handoff here; the whole native diagnostic is
  // externally time-limited. Never resubmit a frame after an ambiguous timeout.
  RK_S64 input_timeout = -1, timeout = 0;
  result.Check(encoder.api->control(encoder.context, MPP_SET_INPUT_TIMEOUT, &input_timeout), "encoder-input-timeout");
  result.Check(encoder.api->control(encoder.context, MPP_SET_OUTPUT_TIMEOUT, &timeout), "encoder-output-timeout");
  result.Check(mpp_enc_cfg_init(&cfg.value), "encoder-config-create");
  result.Check(encoder.api->control(encoder.context, MPP_ENC_GET_CFG, cfg.value), "encoder-config-get");
  auto set = [&](const char* key, RK_S32 value) { result.Check(mpp_enc_cfg_set_s32(cfg.value, key, value), key); };
  set("prep:width", kWidth); set("prep:height", kHeight);
  set("prep:hor_stride", kWidth); set("prep:ver_stride", kHeight); set("prep:format", MPP_FMT_YUV420SP);
  set("codec:type", hevc ? MPP_VIDEO_CodingHEVC : MPP_VIDEO_CodingAVC);
  set("rc:mode", MPP_ENC_RC_MODE_FIXQP); set("rc:fps_in_num", 10); set("rc:fps_in_denom", 1);
  set("rc:fps_out_num", 10); set("rc:fps_out_denom", 1); set("rc:fps_in_flex", 0); set("rc:fps_out_flex", 0);
  set("rc:gop", 6); set("rc:bps_target", 500000); set("rc:bps_min", 250000); set("rc:bps_max", 750000);
  for (const char* key : {"rc:qp_init", "rc:qp_max", "rc:qp_min", "rc:qp_max_i", "rc:qp_min_i"}) set(key, 26);
  set("split:mode", 0);
  if (hevc) { set("h265:profile", 1); set("h265:tier", 0); set("h265:level", 93); }
  else { set("h264:profile", 66); set("h264:level", 31); set("h264:cabac_en", 0); set("h264:trans8x8", 0); }
  result.Check(encoder.api->control(encoder.context, MPP_ENC_SET_CFG, cfg.value), "encoder-config-set");
  MppEncHeaderMode mode = MPP_ENC_HEADER_MODE_EACH_IDR;
  result.Check(encoder.api->control(encoder.context, MPP_ENC_SET_HEADER_MODE, &mode), "encoder-header-mode");
  std::vector<AccessUnit> output;
  for (unsigned index = 0; index < kFrames; ++index) {
    Deadline(result, deadline); jobs.push_back(std::make_unique<Job>()); auto& job = *jobs.back();
    result.Check(mpp_buffer_get(group.value, &job.input, kWidth * kHeight * 3 / 2), "input-buffer");
    result.Check(mpp_buffer_get(group.value, &job.output, kPacketSize), "packet-buffer");
    result.Require(mpp_buffer_get_fd(job.input) >= 0 && mpp_buffer_get_size(job.input) >= kWidth * kHeight * 3 / 2, "input-dmabuf");
    auto* pixels = static_cast<uint8_t*>(mpp_buffer_get_ptr(job.input)); result.Require(pixels, "input-map");
    result.Check(mpp_buffer_sync_begin(job.input), "input-sync-begin");
    for (unsigned y = 0; y < kHeight; ++y) for (unsigned x = 0; x < kWidth; ++x)
      pixels[y * kWidth + x] = x < 32 && y < 32 ? pen::ProbeMarker(index) : 16 + ((x / 16 + y / 16 + index) % 12) * 16;
    for (size_t i = kWidth * kHeight; i < kWidth * kHeight * 3 / 2; i += 2) { pixels[i] = 96; pixels[i + 1] = 160; }
    result.Check(mpp_buffer_sync_end(job.input), "input-sync-end");
    result.Check(mpp_frame_init(&job.frame), "input-frame");
    mpp_frame_set_width(job.frame, kWidth); mpp_frame_set_height(job.frame, kHeight);
    mpp_frame_set_hor_stride(job.frame, kWidth); mpp_frame_set_ver_stride(job.frame, kHeight);
    mpp_frame_set_fmt(job.frame, MPP_FMT_YUV420SP); mpp_frame_set_buffer(job.frame, job.input);
    mpp_frame_set_pts(job.frame, index * 100000); mpp_frame_set_eos(job.frame, index + 1 == kFrames);
    result.Check(mpp_packet_init_with_buffer(&job.packet, job.output), "output-packet");
    mpp_packet_set_length(job.packet, 0);
    result.Check(mpp_meta_set_packet(mpp_frame_get_meta(job.frame), KEY_OUTPUT_PACKET, job.packet), "output-packet-metadata");
    result.Check(encoder.api->encode_put_frame(encoder.context, job.frame), "encode-input");
    MppPacket packet = nullptr;
    while (!packet) {
      auto status = encoder.api->encode_get_packet(encoder.context, &packet);
      result.Require(status == MPP_OK || status == MPP_ERR_TIMEOUT, "encode-output");
      Deadline(result, deadline); if (!packet) std::this_thread::sleep_for(std::chrono::milliseconds(1));
    }
    if (packet != job.packet) { unexpected.push_back(std::make_unique<Packet>()); unexpected.back()->value = packet; }
    result.Require(packet == job.packet && !mpp_packet_is_partition(packet), "packet-ownership");
    const size_t length = mpp_packet_get_length(packet);
    auto* bytes = static_cast<const uint8_t*>(mpp_packet_get_pos(packet));
    auto* base = static_cast<const uint8_t*>(mpp_buffer_get_ptr(job.output));
    const size_t capacity = mpp_buffer_get_size(job.output);
    const auto start = reinterpret_cast<uintptr_t>(bytes), origin = reinterpret_cast<uintptr_t>(base);
    result.Require(base && bytes && start >= origin && start - origin <= capacity && length &&
        length <= capacity - (start - origin) && length <= kPacketSize, "packet-range");
    ReadAccess access; result.Check(access.Begin(job.output), "packet-sync-begin");
    auto nals = pen::ProbeAnnexB(bytes, length, hevc);
    result.Require(nals.valid && nals.picture, "encoded-annex-b"); result.parameters |= nals.parameters;
    const int64_t pts = mpp_packet_get_pts(packet); result.Require(pts == index * 100000, "encoded-pts");
    output.push_back({std::vector<uint8_t>(bytes, bytes + length), pts});
    result.Check(access.End(), "packet-sync-end");
    result.bytes += length; ++result.encoded; result.encoder_eos |= mpp_packet_get_eos(packet) != 0;
    if (index == 0) Snapshot("rkvenc0");
  }
  result.Require(result.encoder_eos && result.parameters == (hevc ? 7u : 3u), "encoder-eos-and-headers");
  encoder.Close();
  return output;
}
void Decode(Result& result, const std::vector<AccessUnit>& units, bool hevc, Clock::time_point deadline) {
  Group group; Context decoder;
  result.Check(mpp_create(&decoder.context, &decoder.api), "decoder-create");
  RK_U32 split = 0; RK_S64 timeout = 0; MppFrameFormat format = MPP_FMT_YUV420SP;
  result.Check(decoder.api->control(decoder.context, MPP_DEC_SET_PARSER_SPLIT_MODE, &split), "decoder-split");
  result.Check(mpp_init(decoder.context, MPP_CTX_DEC, hevc ? MPP_VIDEO_CodingHEVC : MPP_VIDEO_CodingAVC), "decoder-init");
  result.Check(decoder.api->control(decoder.context, MPP_SET_INPUT_TIMEOUT, &timeout), "decoder-input-timeout");
  result.Check(decoder.api->control(decoder.context, MPP_SET_OUTPUT_TIMEOUT, &timeout), "decoder-output-timeout");
  result.Check(decoder.api->control(decoder.context, MPP_DEC_SET_OUTPUT_FORMAT, &format), "decoder-format");
  size_t submitted = 0; unsigned changes = 0; std::array<bool, kFrames> seen{};
  while (!result.decoder_eos) {
    Deadline(result, deadline);
    if (submitted < units.size()) {
      const auto& unit = units[submitted]; Packet packet;
      result.Check(mpp_packet_init(&packet.value, const_cast<uint8_t*>(unit.bytes.data()), unit.bytes.size()), "decode-packet");
      mpp_packet_set_pts(packet.value, unit.pts); if (submitted + 1 == units.size()) mpp_packet_set_eos(packet.value);
      auto status = decoder.api->decode_put_packet(decoder.context, packet.value);
      if (status == MPP_OK) ++submitted;
      else result.Require(status == MPP_ERR_BUFFER_FULL || status == MPP_ERR_TIMEOUT, "decode-input");
    }
    Frame frame;
    auto status = decoder.api->decode_get_frame(decoder.context, &frame.value);
    result.Require(status == MPP_OK || status == MPP_ERR_TIMEOUT, "decode-output");
    if (!frame.value) { std::this_thread::sleep_for(std::chrono::milliseconds(1)); continue; }
    auto buffer = mpp_frame_get_buffer(frame.value);
    if (!buffer && !mpp_frame_get_info_change(frame.value) && mpp_frame_get_eos(frame.value)) {
      result.decoder_eos = true; continue;
    }
    const unsigned width = mpp_frame_get_width(frame.value), height = mpp_frame_get_height(frame.value);
    const unsigned stride = mpp_frame_get_hor_stride(frame.value), rows = mpp_frame_get_ver_stride(frame.value);
    const size_t capacity = mpp_frame_get_info_change(frame.value) ? mpp_frame_get_buf_size(frame.value) :
        buffer ? mpp_buffer_get_size(buffer) : 0;
    result.Require(pen::ProbeNV12Layout(width, height, stride, rows, capacity) &&
        mpp_frame_get_fmt(frame.value) == MPP_FMT_YUV420SP, "decode-layout");
    if (mpp_frame_get_info_change(frame.value)) {
      result.Require(++changes <= 3 && !group.value, "decode-info-change");
      result.Check(mpp_buffer_group_get_internal(&group.value, MPP_BUFFER_TYPE_DRM), "decoder-group");
      result.Check(mpp_buffer_group_limit_config(group.value, capacity, 24), "decoder-group-bound");
      result.Check(decoder.api->control(decoder.context, MPP_DEC_SET_EXT_BUF_GROUP, group.value), "decoder-group-set");
      result.Check(decoder.api->control(decoder.context, MPP_DEC_SET_INFO_CHANGE_READY, nullptr), "decoder-info-ready");
      continue;
    }
    result.Require(!mpp_frame_get_errinfo(frame.value) && !mpp_frame_get_discard(frame.value), "decode-frame-error");
    result.Require(buffer && !mpp_frame_get_offset_x(frame.value) && !mpp_frame_get_offset_y(frame.value), "decode-frame-buffer");
    const int64_t pts = mpp_frame_get_pts(frame.value);
    result.Require(pts >= 0 && pts % 100000 == 0 && pts / 100000 < kFrames && !seen[pts / 100000], "decode-frame-pts");
    seen[pts / 100000] = true;
    result.Require(mpp_buffer_get_size(buffer) >= capacity, "decode-buffer-size");
    auto* pixels = static_cast<const uint8_t*>(mpp_buffer_get_ptr(buffer)); result.Require(pixels, "decode-map");
    ReadAccess access; result.Check(access.Begin(buffer), "decode-sync-begin");
    unsigned total = 0;
    for (unsigned y = 8; y < 24; ++y) for (unsigned x = 8; x < 24; ++x) total += pixels[y * stride + x];
    const double mean = total / 256.0, expected = pen::ProbeMarker(pts / 100000);
    result.pixels &= std::abs(mean - expected) <= 18;
    result.Check(access.End(), "decode-sync-end");
    ++result.decoded; result.decoder_eos = mpp_frame_get_eos(frame.value) != 0;
  }
  result.Require(result.decoded == kFrames && result.pixels, "decoded-frames-and-pixels");
}
}
int main(int argc, char** argv) {
  const bool decode_only = argc == 3 && !std::strcmp(argv[1], "decode-h265");
  if (!decode_only && (argc != 2 || (std::strcmp(argv[1], "h264") && std::strcmp(argv[1], "h265")))) return 2;
  const bool hevc = decode_only || !std::strcmp(argv[1], "h265"); Result result; bool passed = false;
  const auto started = Clock::now(), deadline = started + std::chrono::seconds(15);
  try { auto units = decode_only ? LoadHEVC(result, argv[2]) : Encode(result, hevc, deadline); Decode(result, units, hevc, deadline); passed = true; }
  catch (const std::exception& error) { std::fprintf(stderr, "MPP_CODEC_PROBE failed stage=%s code=%d detail=%s\n", result.stage, result.code, error.what()); }
  const double seconds = std::chrono::duration<double>(Clock::now() - started).count();
  std::printf("{\"kind\":\"native-official-mpp-codec-probe\",\"passed\":%s,\"codec\":\"%s\",\"mode\":\"%s\",\"pid\":%ld,\"stage\":\"%s\",\"code\":%d,\"encoded\":%u,\"decoded\":%u,\"bytes\":%zu,\"encoder_eos\":%s,\"decoder_eos\":%s,\"pixel_markers\":%s,\"seconds\":%.3f,\"browser_accepted\":false}\n",
      passed ? "true" : "false", hevc ? "h265" : "h264", decode_only ? "decode-only" : "encode-decode", static_cast<long>(getpid()), result.stage, result.code,
      result.encoded, result.decoded, result.bytes, result.encoder_eos ? "true" : "false", result.decoder_eos ? "true" : "false", result.pixels ? "true" : "false", seconds);
  return passed ? 0 : 1;
}
