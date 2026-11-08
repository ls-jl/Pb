// Copyright (c) 2026 ls-jl. SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#ifndef PEN_BROWSER_MPP_VIDEO_ENCODER_H_
#define PEN_BROWSER_MPP_VIDEO_ENCODER_H_
#include <deque>
#include <memory>
#include <optional>
#include <vector>
#include "base/memory/raw_ptr.h"
#include "base/memory/shared_memory_mapping.h"
#include "base/memory/weak_ptr.h"
#include "base/sequence_checker.h"
#include "base/threading/sequence_bound.h"
#include "media/video/video_encode_accelerator.h"
#include "pen_browser/pen_mpp_encoder.h"

namespace media {
class PenMppVideoEncoder final : public VideoEncodeAccelerator {
 public:
  PenMppVideoEncoder();
  static bool Enabled();
  SupportedProfiles GetSupportedProfiles() override;
  EncoderStatus Initialize(const Config&,Client*,std::unique_ptr<MediaLog>) override;
  void Encode(scoped_refptr<VideoFrame>,bool force_keyframe) override;
  void UseOutputBitstreamBuffer(BitstreamBuffer) override;
  void RequestEncodingParametersChange(const Bitrate&,uint32_t,const std::optional<gfx::Size>&) override;
  void Flush(FlushCallback) override;
  bool IsFlushSupported() override;
  void Destroy() override;

 private:
  ~PenMppVideoEncoder() override;
  struct Buffer { int32_t id=-1; base::WritableSharedMemoryMapping mapping; };
  struct Result {
    Buffer buffer;
    std::vector<uint8_t> bytes;
    PenEncodeOutput output{sizeof(PenEncodeOutput),0,0,0};
    gfx::ColorSpace color;
    std::string error;
  };
  struct Initialization { size_t capacity=0; std::string error; };
  struct Request { scoped_refptr<VideoFrame> frame; bool keyframe=false; };
  class Worker;
  struct Gate;
  static std::optional<PenEncodeConfig> NativeConfig(const Config&);
  void Initialized(Initialization);
  void Encoded(Result);
  void RateChanged(bool);
  void ApplyRates(const Config&);
  void Pump();
  void MaybeFlush();
  void Fail(const char*);
  void CancelWorkerAccess();
  raw_ptr<Client> client_=nullptr;
  Config config_;
  std::optional<Config> pending_rates_;
  std::optional<Config> applying_rates_,initializing_config_;
  size_t capacity_=0;
  bool failed_=false,ready_=false,busy_=false;
  int32_t active_buffer_=-1;
  uint64_t encoded_=0;
  unsigned controls_=0;
  std::deque<Request> requests_;
  std::deque<Buffer> buffers_;
  FlushCallback flush_;
  base::SequenceBound<Worker> worker_;
  std::shared_ptr<Gate> gate_;
  SEQUENCE_CHECKER(sequence_checker_);
  base::WeakPtrFactory<PenMppVideoEncoder> weak_{this};
};
}
#endif
