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
// Bounded native ABI/lifetime test, not Chromium browser acceptance.
#include "../media/pen_mpp.h"
#include <array>
#include <cerrno>
#include <chrono>
#include <cstdio>
#include <cstring>
#include <fcntl.h>
#include <fstream>
#include <linux/dma-buf.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <thread>
#include <unistd.h>

namespace {
bool Checksum(PenMppFrame* frame, uint64_t& value) {
  PenMppFrameInfo info{}; info.size = sizeof(info);
  if (!pen_mpp_frame_info(frame, &info)) return false;
  auto* mapped = static_cast<const uint8_t*>(mmap(nullptr, info.buffer_size, PROT_READ, MAP_SHARED, info.fd, 0));
  if (mapped == MAP_FAILED) return false;
  dma_buf_sync sync{}; sync.flags = DMA_BUF_SYNC_START | DMA_BUF_SYNC_READ;
  bool ok = !ioctl(info.fd, DMA_BUF_IOCTL_SYNC, &sync);
  uint64_t hash = 14695981039346656037ull;
  if (ok) {
    // Visible luma only: alignment/padding bytes are not image content.
    for (uint32_t y = 0; y < info.height; ++y)
      for (uint32_t x = 0; x < info.width; ++x)
        hash = (hash ^ mapped[uint64_t(y + info.offset_y) * info.stride + x + info.offset_x]) * 1099511628211ull;
    sync.flags = DMA_BUF_SYNC_END | DMA_BUF_SYNC_READ;
    ok = !ioctl(info.fd, DMA_BUF_IOCTL_SYNC, &sync);
  }
  munmap(const_cast<uint8_t*>(mapped), info.buffer_size);
  if (ok) value = hash;
  return ok;
}
}

int main(int argc, char** argv) {
  if (argc != 2 && (argc != 3 || std::strcmp(argv[2], "hevc"))) return 2;
  const bool hevc = argc == 3;
  std::ifstream input(argv[1], std::ios::binary);
  if (!input) return 2;
  PenMppConfig config{sizeof(config), 1};
  auto* decoder = hevc ? pen_mpp_create_codec(&config, PEN_MPP_CODEC_HEVC_MAIN) : pen_mpp_create(&config);
  if (!decoder) { std::fprintf(stderr, "direct_mpp: create failed\n"); return 1; }
  const auto start = std::chrono::steady_clock::now();
  const auto limit = start + std::chrono::seconds(20);
  std::array<char, 16384> bytes{};
  size_t size = 0;
  bool pending = false, sent_eos = false, ended = false, ok = true, backpressure = false;
  unsigned count = 0, dropped = 0;
  std::array<PenMppFrame*, 4> held{};
  uint64_t first_hash = 0;
  while (ok && !ended && std::chrono::steady_clock::now() < limit) {
    if (!sent_eos) {
      if (!pending) { input.read(bytes.data(), bytes.size()); size = input.gcount(); pending = true; }
      const auto result = pen_mpp_submit(decoder, bytes.data(), size, 0, !size);
      if (result == PEN_MPP_OK) { pending = false; sent_eos = !size; }
      else if (result != PEN_MPP_AGAIN) ok = false;
    }
    PenMppFrame* frame = nullptr;
    const auto result = pen_mpp_receive(decoder, &frame);
    if (result == PEN_MPP_OK) {
      ++count;
      if (count <= 4) {
        held[count - 1] = frame;
        if (count == 1) ok = Checksum(frame, first_hash);
        if (count == 4) {
          PenMppFrame* blocked = nullptr;
          backpressure = pen_mpp_receive(decoder, &blocked) == PEN_MPP_AGAIN && !blocked;
          ok = ok && backpressure;
          for (size_t i = 1; i < held.size(); ++i) { pen_mpp_release(held[i]); held[i] = nullptr; }
        }
      } else pen_mpp_release(frame);
    } else if (result == PEN_MPP_END) ended = true;
    else if (result == PEN_MPP_DROPPED) ++dropped;
    else if (result == PEN_MPP_ERROR) ok = false;
    else std::this_thread::sleep_for(std::chrono::milliseconds(1));
  }
  uint64_t held_hash = 0, reset_hash = 0, detached_hash = 0;
  PenMppFrameInfo info{}; info.size = sizeof(info);
  ok = ok && ended && count >= (hevc ? 12u : 30u) && !dropped && held[0] &&
       Checksum(held[0], held_hash) && first_hash == held_hash &&
       pen_mpp_reset(decoder) == PEN_MPP_OK && Checksum(held[0], reset_hash) &&
       first_hash == reset_hash && pen_mpp_frame_info(held[0], &info);
  std::fprintf(stderr, "direct_mpp: ended=%d frames=%u dropped=%u error=%s\n", ended, count, dropped, pen_mpp_error(decoder));
  pen_mpp_destroy(decoder);
  ok = ok && Checksum(held[0], detached_hash) && first_hash == detached_hash;
  for (auto* frame : held) pen_mpp_release(frame);
  const bool fd_closed = fcntl(info.fd, F_GETFD) == -1 && errno == EBADF;
  ok = ok && fd_closed;
  const double seconds = std::chrono::duration<double>(std::chrono::steady_clock::now() - start).count();
  std::printf("{\"kind\":\"native-direct-mpp-only\",\"passed\":%s,\"frames\":%u,\"dropped\":%u,\"seconds\":%.3f,"
              "\"backpressure\":%s,\"held_frame_stable\":%s,\"reset_stable\":%s,\"destroy_stable\":%s,\"fd_closed\":%s}\n",
              ok ? "true" : "false", count, dropped, seconds, backpressure ? "true" : "false",
              first_hash && first_hash == held_hash ? "true" : "false", first_hash && first_hash == reset_hash ? "true" : "false",
              first_hash && first_hash == detached_hash ? "true" : "false", fd_closed ? "true" : "false");
  return ok ? 0 : 1;
}
