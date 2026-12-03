// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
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
