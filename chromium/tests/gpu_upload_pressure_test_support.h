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
// Host-test environment only. Policy and policy test bodies stay upstream code.
#ifndef CHROMIUM_TESTS_GPU_UPLOAD_PRESSURE_TEST_SUPPORT_H_
#define CHROMIUM_TESTS_GPU_UPLOAD_PRESSURE_TEST_SUPPORT_H_

#include <memory>
#include <utility>

#include "base/feature_list.h"
#include "base/task/single_thread_task_executor.h"
#include "base/task/single_thread_task_runner.h"

class ScopedUploadFeatureList {
 public:
  explicit ScopedUploadFeatureList(const base::Feature& feature)
      : previous_(base::FeatureList::ClearInstanceForTesting()) {
    auto active = std::make_unique<base::FeatureList>();
    active->InitFromCommandLine(feature.name, "");
    base::FeatureList::SetInstance(std::move(active));
  }
  ~ScopedUploadFeatureList() {
    auto retired = base::FeatureList::ClearInstanceForTesting();
    if (previous_)
      base::FeatureList::SetInstance(std::move(previous_));
  }
  ScopedUploadFeatureList(const ScopedUploadFeatureList&) = delete;
  ScopedUploadFeatureList& operator=(const ScopedUploadFeatureList&) = delete;

 private:
  std::unique_ptr<base::FeatureList> previous_;
};

#endif  // CHROMIUM_TESTS_GPU_UPLOAD_PRESSURE_TEST_SUPPORT_H_
