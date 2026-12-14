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
// Exercises the production encoder C ABI, not Chromium's encoder factory.
#include "../encoder/pen_mpp_encoder.h"
#include "../media/pen_mpp.h"
#include <array>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <memory>
#include <stdexcept>
#include <thread>
#include <vector>
#include <linux/dma-buf.h>
#include <sys/ioctl.h>
#include <sys/mman.h>

namespace {
constexpr unsigned kWidth=640,kHeight=480,kFrames=36;
using Clock=std::chrono::steady_clock;
void Require(bool value,const char* reason) { if (!value) throw std::runtime_error(reason); }
struct Unit { std::vector<uint8_t> bytes; int64_t pts=0; bool key=false; };
bool Pixels(PenMppFrame* frame,unsigned index,unsigned cycle) {
  PenMppFrameInfo info{}; info.size=sizeof(info);
  if (!pen_mpp_frame_info(frame,&info) || info.width!=kWidth || info.height!=kHeight ||
      info.stride<kWidth || info.vertical_stride<kHeight || info.offset_x || info.offset_y ||
      info.buffer_size>12*1024*1024 || info.buffer_size<uint64_t{info.stride}*info.vertical_stride*3/2 ||
      info.color_range!=(cycle ? 2 : 1) || info.color_primaries!=(cycle ? 1 : 6) ||
      info.color_transfer!=(cycle ? 1 : 6) || info.color_matrix!=(cycle ? 1 : 6)) return false;
  auto* mapped=static_cast<uint8_t*>(mmap(nullptr,info.buffer_size,PROT_READ,MAP_SHARED,info.fd,0));
  if (mapped==MAP_FAILED) return false;
  dma_buf_sync sync{}; sync.flags=DMA_BUF_SYNC_START|DMA_BUF_SYNC_READ;
  bool ok=!ioctl(info.fd,DMA_BUF_IOCTL_SYNC,&sync);
  unsigned sum=0;
  if (ok) {
    for (unsigned y=8;y<24;++y) for (unsigned x=8;x<24;++x) sum+=mapped[y*info.stride+x];
    sync.flags=DMA_BUF_SYNC_END|DMA_BUF_SYNC_READ;
    ok=!ioctl(info.fd,DMA_BUF_IOCTL_SYNC,&sync);
  }
  munmap(mapped,info.buffer_size);
  return ok && std::abs(sum/256.0-(32+(index%12)*12))<=18;
}
}

int main() {
  unsigned encoded=0,decoded=0,keyframes=0,rate_changes=0,cycles=0;
  size_t bytes=0; bool passed=false;
  auto deadline=Clock::now()+std::chrono::seconds(20);
  try {
    Require(pen_mpp_encoder_abi_version()==2,"encoder-abi");
    PenEncodeConfig config{sizeof(config),kWidth,kHeight,1000000,15,30,31,0};
    std::vector<uint8_t> y(kWidth*kHeight),uv(kWidth*kHeight/2,128);
    for (unsigned cycle=0;cycle<2;++cycle) {
      config.peak_bitrate=cycle ? 2000000 : 0;
      std::unique_ptr<PenMppEncoder,decltype(&pen_mpp_encoder_destroy)> encoder(
          pen_mpp_encoder_create(&config),pen_mpp_encoder_destroy);
      Require(bool(encoder),"create");
      std::vector<uint8_t> output(pen_mpp_encoder_capacity(encoder.get()));
      Require(output.size()>=256*1024 && output.size()<4*1024*1024,"capacity");
      std::vector<Unit> units; units.reserve(kFrames);
      for (unsigned i=0;i<kFrames;++i) {
        Require(Clock::now()<deadline,"encode-deadline");
        for (unsigned row=0;row<kHeight;++row) for (unsigned col=0;col<kWidth;++col)
          y[row*kWidth+col]=col<32 && row<32 ? 32+(i%12)*12 : 32+((col/16+row/16+i)%10)*16;
        const bool key=i==0 || i==7 || i==19 || i==27;
        PenEncodeInput input{sizeof(input),y.data(),y.size(),kWidth,uv.data(),uv.size(),kWidth,
            static_cast<int64_t>(i)*66667,key ? 1u : 0u,cycle ? 2u : 1u,
            cycle ? 1u : 6u,cycle ? 1u : 6u,cycle ? 1u : 6u};
        PenEncodeOutput result{sizeof(result),0,0,0};
        if (!i) {
          auto invalid=input; invalid.y_bytes=0;
          Require(pen_mpp_encoder_encode(encoder.get(),&invalid,output.data(),output.size(),&result)==PEN_ENCODE_INVALID,"reject-short-input");
          auto invalid_rates=config;invalid_rates.bitrate=0;
          Require(pen_mpp_encoder_rates(encoder.get(),&invalid_rates)==PEN_ENCODE_INVALID,"reject-rates");
        }
        if (i==18) {
          auto next=config;next.bitrate=2000000;next.peak_bitrate=cycle ? 3000000 : 0;next.framerate=20;
          Require(pen_mpp_encoder_rates(encoder.get(),&next)==PEN_ENCODE_OK,"rates"); ++rate_changes;
        }
        const auto status=pen_mpp_encoder_encode(encoder.get(),&input,output.data(),output.size(),&result);
        if (status!=PEN_ENCODE_OK) std::fprintf(stderr,"ENCODER_STAGE %s\n",pen_mpp_encoder_error(encoder.get()));
        Require(status==PEN_ENCODE_OK && result.pts_us==input.pts_us && result.bytes &&
            result.bytes<=output.size() && (!key || result.keyframe),"encode");
        ++encoded; keyframes+=result.keyframe; bytes+=result.bytes;
        units.push_back({std::vector<uint8_t>(output.begin(),output.begin()+result.bytes),result.pts_us,bool(result.keyframe)});
      }
      encoder.reset();
      PenMppConfig dc{sizeof(dc),0};
      std::unique_ptr<PenMppDecoder,decltype(&pen_mpp_destroy)> decoder(pen_mpp_create(&dc),pen_mpp_destroy);
      Require(bool(decoder),"decoder-create");
      size_t sent=0; bool eos=false,ended=false; std::array<bool,kFrames> seen{}; unsigned count=0;
      while (!ended) {
        Require(Clock::now()<deadline,"decode-deadline");
        if (!eos) {
          const bool tail=sent==units.size();
          auto status=tail ? pen_mpp_submit(decoder.get(),nullptr,0,0,1) :
              pen_mpp_submit(decoder.get(),units[sent].bytes.data(),units[sent].bytes.size(),units[sent].pts,0);
          if (status==PEN_MPP_OK) { if (tail) eos=true; else ++sent; }
          else Require(status==PEN_MPP_AGAIN,"decode-submit");
        }
        PenMppFrame* raw=nullptr; auto status=pen_mpp_receive(decoder.get(),&raw);
        std::unique_ptr<PenMppFrame,decltype(&pen_mpp_release)> frame(raw,pen_mpp_release);
        if (status==PEN_MPP_END) ended=true;
        else if (status==PEN_MPP_AGAIN) std::this_thread::sleep_for(std::chrono::milliseconds(1));
        else {
          Require(status==PEN_MPP_OK && bool(frame),"decode-frame");
          PenMppFrameInfo info{}; info.size=sizeof(info);
          Require(pen_mpp_frame_info(frame.get(),&info) && info.pts_us>=0 && info.pts_us%66667==0 &&
              info.pts_us/66667<kFrames,"decode-pts");
          unsigned index=info.pts_us/66667;
          Require(!seen[index] && Pixels(frame.get(),index,cycle),"decode-pixels-or-color");
          seen[index]=true; ++count; ++decoded;
        }
      }
      Require(count==kFrames,"decode-count"); ++cycles;
    }
    passed=true;
  } catch (const std::exception& error) { std::fprintf(stderr,"ENCODER_TEST_FAILED %s\n",error.what()); }
  std::printf("{\"kind\":\"native-production-mpp-encoder\",\"encoder_abi_version\":2,\"passed\":%s,\"encoded\":%u,\"decoded\":%u,\"keyframes\":%u,\"rate_changes\":%u,\"cycles\":%u,\"bytes\":%zu,\"browser_accepted\":false}\n",
      passed ? "true" : "false",encoded,decoded,keyframes,rate_changes,cycles,bytes);
  return passed ? 0 : 1;
}
