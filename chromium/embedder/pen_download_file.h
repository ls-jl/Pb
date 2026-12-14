// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// Lease
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#ifndef PEN_BROWSER_DOWNLOAD_FILE_H_
#define PEN_BROWSER_DOWNLOAD_FILE_H_
#include <atomic>
#include <map>
#include <memory>
#include <string>
#include "pen_download_files.h"
#include "base/files/scoped_file.h"
#include "components/download/public/common/download_file_factory.h"
#include "crypto/secure_hash.h"

namespace pen::downloads {
struct Lease {
  Lease();
  ~Lease();
  std::shared_ptr<Directory> directory;
  FileIdentity identity;
  base::ScopedFD fd;
  std::string suggested;
  std::atomic_bool keep{false};
  // Download-sequence only. Avoid rereading large files during Home shutdown.
  std::unique_ptr<crypto::SecureHash> hash;
  int64_t bytes=0;
};
// UI-sequence registry; each DownloadFile retains its own shared lease.
using Leases=std::map<std::string,std::shared_ptr<Lease>>;
class FileFactory final : public download::DownloadFileFactory {
 public:
  explicit FileFactory(std::shared_ptr<Leases> leases);
  ~FileFactory() override;
  download::DownloadFile* CreateFile(std::unique_ptr<download::DownloadSaveInfo>,
      const base::FilePath&,std::unique_ptr<download::InputStream>,uint32_t,
      const base::FilePath&,base::WeakPtr<download::DownloadDestinationObserver>) override;
 private:
  std::shared_ptr<Leases> leases_;
};
} // namespace pen::downloads
#endif
