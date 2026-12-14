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
#ifndef PEN_BROWSER_MPP_VIDEO_DECODER_H_
#define PEN_BROWSER_MPP_VIDEO_DECODER_H_

#include <deque>
#include <memory>
#include "base/timer/timer.h"
#include "media/gpu/chromeos/video_decoder_pipeline.h"
#include "pen_browser/pen_mpp.h"
#include "pen_browser/pen_mpp_work.h"

namespace pen::platform { struct MppDecoderLibrary; }
namespace media {
class DecoderBuffer;
class PenMppVideoDecoder final : public VideoDecoderMixin {
 public:
  static bool Enabled();
  static bool CpuOutput();
  static SupportedVideoDecoderConfigs GetSupportedConfigs();
  static std::unique_ptr<VideoDecoderMixin> Create(
      std::unique_ptr<MediaLog>, scoped_refptr<base::SequencedTaskRunner>,
      base::WeakPtr<VideoDecoderMixin::Client>);
  ~PenMppVideoDecoder() override;
  void Initialize(const VideoDecoderConfig&, bool, CdmContext*, InitCB,
                  const PipelineOutputCB&, const WaitingCB&) override;
  void Decode(scoped_refptr<DecoderBuffer>, DecodeCB) override;
  void Reset(base::OnceClosure) override;
  void ApplyResolutionChange() override;
  bool NeedsBitstreamConversion() const override;
  bool CanReadWithoutStalling() const override;
  int GetMaxDecodeRequests() const override;
  VideoDecoderType GetDecoderType() const override;
  bool IsPlatformDecoder() const override;
  size_t GetMaxOutputFramePoolSize() const override;

 private:
  using Library = pen::platform::MppDecoderLibrary;
  struct Lease;
  struct Request { scoped_refptr<DecoderBuffer> buffer; DecodeCB callback; };
  PenMppVideoDecoder(std::unique_ptr<MediaLog>, scoped_refptr<base::SequencedTaskRunner>,
                    base::WeakPtr<VideoDecoderMixin::Client>);
  void Pump();
  void Schedule();
  void Publish();
  scoped_refptr<FrameResource> CopyCpuFrame();
  void Released();
  void Fail(const char*);
  void Abort(DecoderStatus);
  void Complete(DecodeCB, DecoderStatus);
  pen::MppWorkPlan WorkPlan() const;
  std::shared_ptr<Library> library_;
  std::unique_ptr<PenMppDecoder, decltype(&pen_mpp_destroy)> decoder_{nullptr, nullptr};
  std::deque<Request> requests_;
  DecodeCB flush_;
  PipelineOutputCB output_;
  VideoDecoderConfig config_;
  std::unique_ptr<Lease> pending_;
  PenMppFrameInfo pending_info_{};
  gfx::Size coded_;
  gfx::Rect visible_;
  unsigned leased_ = 0, expected_ = 0;
  uint64_t output_frames_ = 0, dropped_frames_ = 0;
  uint64_t cpu_samples_ = 0, cpu_total_us_ = 0, cpu_copy_us_ = 0, cpu_sync_us_ = 0, cpu_max_us_ = 0;
  bool failed_ = false, pumping_ = false, resolution_pending_ = false, low_delay_ = false;
  base::TimeTicks progress_;
  base::OneShotTimer poll_;
  base::WeakPtrFactory<PenMppVideoDecoder> weak_factory_{this};
};
}
#endif
