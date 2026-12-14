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
#pragma once
#include "jqutil_v2/jqutil.h"
#include "../../../chromium/shared/pen-update-bridge.h"
#include <atomic>
#include <chrono>
#include <memory>
#include <mutex>
#include <string>

namespace browser {
// Constructed only from Falcon application context, never renderer/JS paths.
class UpdateBridge : public std::enable_shared_from_this<UpdateBridge> {
 public:
  using Schedule=std::function<bool(std::function<void()>)>;
  UpdateBridge(std::string appid,std::string data,std::string workspace,Schedule schedule);
  ~UpdateBridge();
  void Invoke(JQUTIL_NS::JQAsyncInfo);
  void ReadStartupPreference(JQUTIL_NS::JQAsyncInfo);
  bool available() const { return available_.load(); }
  std::string CapabilityNote() const;
  const std::string& workdir() const { return workdir_; }
  bool OwnsWorkdir(const std::string&) const;
 private:
  JQUTIL_NS::Bson Status();
  bool Helper(const std::string& mode,const std::string& operation,bool saved,int* startup_result=nullptr);
  void Prepare(const std::string& operation);
  void Submit(JQUTIL_NS::JQAsyncInfo,const std::string& operation);
  void Reconcile(const std::string& operation);
  void CopyVerifier(const std::string& operation);
  std::string appid_,data_,workdir_,workspace_,runtime_,current_version_;
  Schedule schedule_;
  void* library_pin_=nullptr;
  std::atomic<bool> available_{false};
  std::atomic<int> capability_probe_{-1};
  bool capability_checked_=false;
  std::chrono::steady_clock::time_point capability_retry_{};
  std::mutex capability_mutex_;
};
}
