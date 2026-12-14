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
#include "pen_browser/pen_window.h"
#include "pen_browser/pen_exit.h"
#include "pen_browser/pen_renderer_evidence.h"
#include "pen_browser/pen-process-stamp.h"
#include <array>
#include <cstdlib>
#include <utility>
#include "base/command_line.h"
#include "base/containers/span.h"
#include "base/functional/bind.h"
#include "base/logging.h"
#include "base/strings/string_number_conversions.h"
#include "base/time/time.h"
#include "content/browser/gpu/compositor_util.h"
#include "content/public/browser/gpu_data_manager.h"
#include "gpu/config/gpu_info.h"
#include "ui/compositor/compositor.h"
#include "ui/views/widget/widget.h"

namespace pen {
uint32_t Window::RendererEvidenceFlags() const {
  const auto* command=base::CommandLine::ForCurrentProcess();
  auto* manager=content::GpuDataManager::GetInstance();
  auto information=manager->GetGPUInfo();
  auto features=content::GetFeatureStatus();
  const auto* feature=features.GetDict().FindString("gpu_compositing");
  uint32_t flags=RendererFlags(command->HasSwitch("disable-gpu"),
      command->GetSwitchValueASCII("pen-renderer-status"),manager->IsEssentialGpuInfoAvailable(),
      manager->HardwareAccelerationEnabled(),feature?*feature:"pending",information.gl_renderer);
  if(renderer_presentation_.presented())flags|=PEN_RENDERER_PRESENTED;
  if(renderer_presentation_.lost())flags|=PEN_RENDERER_CONTEXT_LOST;
  return flags;
}
std::string Window::Renderer() const {
  return pen_renderer_name(pen_renderer_classify(RendererEvidenceFlags()));
}
void Window::RequestRendererPresentation() {
  const auto* command=base::CommandLine::ForCurrentProcess();
  const std::string session=command->GetSwitchValueASCII("pen-session");
  const auto directory=command->GetSwitchValuePath("pen-workdir");
  if(directory.empty()||session.size()!=32||session.find_first_not_of("0123456789abcdef")!=std::string::npos)return;
  widget_->GetCompositor()->RequestSuccessfulPresentationTimeForNextFrame(base::BindOnce(
      [](base::WeakPtr<Window> window,uint32_t epoch,
          const viz::FrameTimingDetails&) {
        if(!window||window->closing_||window->exiting_)return;
        if(!window->renderer_presentation_.Presented(epoch))return;
        window->OnGpuInfoUpdate();
      },weak_factory_.GetWeakPtr(),renderer_presentation_.epoch()));
}
void Window::PublishRendererEvidence() {
  if(closing_||exiting_||!renderer_presentation_.presented())return;
  const auto* command=base::CommandLine::ForCurrentProcess();
  auto session=command->GetSwitchValueASCII("pen-session");
  auto directory=command->GetSwitchValuePath("pen-workdir");
  unsigned generation=0;
  if(directory.empty()||session.size()!=32||session.find_first_not_of("0123456789abcdef")!=std::string::npos||
      !base::StringToUint(command->GetSwitchValueASCII("pen-control-generation"),&generation)||!generation)return;
  uint32_t flags=RendererEvidenceFlags(),epoch=renderer_presentation_.epoch();
  if(flags==renderer_last_flags_&&epoch==renderer_last_epoch_)return;
  pen_renderer_state state{};
  state.kind=pen_renderer_classify(flags);state.flags=flags;state.generation=generation;
  state.browser_pid=getpid();state.supervisor_pid=getppid();state.presentation_epoch=epoch;
  state.sequence=++renderer_sequence_;state.observed_us=RendererMonotonicUs();
  base::span(state.session).copy_from(base::span(session));
  renderer_last_flags_=flags;renderer_last_epoch_=epoch;
  const bool include_ready=!renderer_ready_published_;
  const char* runtime_dir=std::getenv("XDG_RUNTIME_DIR");
  if(!io_->PostTaskAndReplyWithResult(FROM_HERE,base::BindOnce(
      [](base::FilePath directory,std::string ipc,std::string session,pen_renderer_state state,bool ready) {
        // Ready describes a presented UI, not successful optional telemetry.
        const bool ready_ok=!ready||(!ipc.empty() && ipc.front()=='/' &&
            WriteSessionFile(ipc,"browser-ready",PresentationReceipt(session,state.generation,state.browser_pid)));
        const bool evidence_ok=WriteRendererEvidence(directory.value(),state);
        return std::make_pair(evidence_ok,ready_ok);
      },directory,std::string(runtime_dir?runtime_dir:""),session,state,include_ready),
      base::BindOnce([](base::WeakPtr<Window> window,uint64_t sequence,bool ready,std::pair<bool,bool> result) {
        if(window)window->RendererEvidenceWritten(sequence,ready,result.first,result.second);
      },weak_factory_.GetWeakPtr(),state.sequence,include_ready)))
    RendererEvidenceWritten(state.sequence,include_ready,false,false);
}
void Window::RendererEvidenceWritten(uint64_t sequence,bool ready,bool evidence_ok,bool ready_ok) {
  if(closing_||exiting_)return;
  if(ready_ok&&ready&&!renderer_ready_published_) {
    renderer_ready_published_=true;
    auto self=weak_factory_.GetWeakPtr();
    NotifyUpdateBrowserReady();
    if(!self)return;
  }
  if(sequence!=renderer_sequence_)return;
  if(evidence_ok&&ready_ok) {
    renderer_publish_retries_=0;renderer_publish_retry_.Stop();return;
  }
  renderer_last_flags_=UINT32_MAX;
  LOG(ERROR)<<"Pen renderer publication failed sequence="<<sequence
      <<" evidence_ok="<<evidence_ok<<" ready_ok="<<ready_ok;
  constexpr std::array<int,3> retry_delays_ms={100,250,1000};
  if(renderer_publish_retries_>=retry_delays_ms.size()) {
    // A running page remains usable with unavailable evidence; never retain
    // a stale GPU claim or treat a filesystem failure as a graphics failure.
    if(!renderer_ready_published_)Exit(76);
    return;
  }
  renderer_publish_retry_.Start(FROM_HERE,base::Milliseconds(retry_delays_ms[renderer_publish_retries_++]),
      base::BindOnce([](base::WeakPtr<Window> window) {
        if(window)window->PublishRendererEvidence();
      },weak_factory_.GetWeakPtr()));
}
void Window::OnGpuInfoUpdate() {
  if(closing_||exiting_)return;
  PublishRendererEvidence();
  if(panel_==Panel::kAppearance||panel_==Panel::kAbout)RebuildPanel();
}
void Window::OnGpuExtraInfoUpdate() { OnGpuInfoUpdate(); }
void Window::OnGpuProcessCrashed() {
  if(closing_||exiting_)return;
  renderer_presentation_.Crash();
  OnGpuInfoUpdate();
  RequestRendererPresentation();
}
}  // namespace pen
