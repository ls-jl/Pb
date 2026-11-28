// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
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
