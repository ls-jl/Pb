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
#ifndef PEN_BROWSER_EXTENSION_PACKAGE_H_
#define PEN_BROWSER_EXTENSION_PACKAGE_H_

#include <map>
#include <memory>
#include <string>
#include <vector>
#include "base/files/file_path.h"
#include "base/files/scoped_temp_dir.h"
#include "base/task/sequenced_task_runner.h"
#include "base/types/expected.h"

namespace pen {
// File-sequence-only package preparation. This never activates an extension or
// grants permissions. The owning caller must obtain explicit consent first.
struct LocalExtensionPackage {
  LocalExtensionPackage();
  ~LocalExtensionPackage();
  LocalExtensionPackage(LocalExtensionPackage&&);
  LocalExtensionPackage& operator=(LocalExtensionPackage&&);
  std::unique_ptr<base::ScopedTempDir,base::OnTaskRunnerDeleter> directory;
  std::string signed_id;
  std::string archive_sha256;
  int64_t archive_size=0;
  std::map<base::FilePath,std::string> fingerprints;
};
base::expected<LocalExtensionPackage,std::string> PrepareLocalExtensionPackage(
    const base::FilePath& source,const base::FilePath& profile);
bool VerifyLocalExtensionPackage(const LocalExtensionPackage& package);
// Run once before restoring a Profile, on the extension file sequence. Keep all
// registered paths, including disabled extensions and invalid manifests.
bool CleanupLocalExtensionPackages(const base::FilePath& profile,
    const std::vector<base::FilePath>& registered);
} // namespace pen
#endif
