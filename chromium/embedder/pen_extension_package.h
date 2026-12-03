// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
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
