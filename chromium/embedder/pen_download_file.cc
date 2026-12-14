// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// BoundInfo, ScopedDownloadFile::Cancel
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include "pen_download_file.h"
#include <unistd.h>
#include "base/check.h"
#include "base/functional/bind.h"
#include "base/strings/string_number_conversions.h"
#include "base/task/sequenced_task_runner.h"
#include "components/download/public/common/download_file_impl.h"

namespace pen::downloads {
Lease::Lease()=default;
Lease::~Lease()=default;
namespace {
class ScopedDownloadFile final : public download::DownloadFileImpl {
 public:
  ScopedDownloadFile(std::shared_ptr<Lease> lease,std::unique_ptr<download::DownloadSaveInfo> info,
      std::unique_ptr<download::InputStream> stream,uint32_t id,
      base::WeakPtr<download::DownloadDestinationObserver> observer);
  ~ScopedDownloadFile() override;
  void RenameAndUniquify(const base::FilePath&,RenameCompletionCallback) override;
  void RenameAndAnnotate(const base::FilePath&,const std::string&,const GURL&,const GURL&,
      const std::optional<url::Origin>&,mojo::PendingRemote<quarantine::mojom::Quarantine>,RenameCompletionCallback) override;
  void Detach() override;
  void Cancel() override;
  const base::FilePath& FullPath() const override;
 protected:
  download::DownloadInterruptReason ValidateAndWriteDataToFile(int64_t,base::span<const uint8_t>,base::span<const uint8_t>) override;
 private:
  std::shared_ptr<Lease> lease_;
  base::FilePath logical_path_;
  scoped_refptr<base::SequencedTaskRunner> ui_;
  bool retained_=false,terminal_=false;
};
std::unique_ptr<download::DownloadSaveInfo> BoundInfo(std::shared_ptr<Lease> lease,
    std::unique_ptr<download::DownloadSaveInfo> info) {
  CHECK(lease && lease->fd.is_valid() && info->file.IsValid());
  // BaseFile uses the already-open capability; its path-based deletion is
  // never used. All publication/removal is handled through Directory below.
  info->file_path=base::FilePath("/proc/self/fd/"+base::NumberToString(lease->fd.get()));
  return info;
}
ScopedDownloadFile::ScopedDownloadFile(std::shared_ptr<Lease> lease,
    std::unique_ptr<download::DownloadSaveInfo> info,std::unique_ptr<download::InputStream> stream,
    uint32_t id,base::WeakPtr<download::DownloadDestinationObserver> observer)
    :DownloadFileImpl(BoundInfo(lease,std::move(info)),{},std::move(stream),id,observer),
     lease_(std::move(lease)),logical_path_(lease_->directory->Path(lease_->identity.name)),
     ui_(base::SequencedTaskRunner::GetCurrentDefault()){}
ScopedDownloadFile::~ScopedDownloadFile() {
  DownloadFileImpl::Detach();
  if(!retained_ && !terminal_ && !lease_->keep)lease_->directory->Delete(lease_->identity);
}
const base::FilePath& ScopedDownloadFile::FullPath() const {return logical_path_;}
void ScopedDownloadFile::RenameAndUniquify(const base::FilePath& path,RenameCompletionCallback done) {
  const bool valid=path==logical_path_ && lease_->directory->Valid();
  ui_->PostTask(FROM_HERE,base::BindOnce(std::move(done),valid?download::DOWNLOAD_INTERRUPT_REASON_NONE:
      download::DOWNLOAD_INTERRUPT_REASON_FILE_ACCESS_DENIED,logical_path_));
}
void ScopedDownloadFile::RenameAndAnnotate(const base::FilePath& path,const std::string&,
    const GURL&,const GURL&,const std::optional<url::Origin>&,
    mojo::PendingRemote<quarantine::mojom::Quarantine>,RenameCompletionCallback done) {
  FileIdentity published;
  const bool allowed=path==base::FilePath(lease_->directory->Path(lease_->suggested));
  const bool ok=allowed && lease_->directory->Publish(lease_->identity,lease_->fd.get(),lease_->suggested,&published);
  if(!published.name.empty()) {
    logical_path_=base::FilePath(lease_->directory->Path(published.name));terminal_=true;
  }
  ui_->PostTask(FROM_HERE,base::BindOnce(std::move(done),ok?download::DOWNLOAD_INTERRUPT_REASON_NONE:
      download::DOWNLOAD_INTERRUPT_REASON_FILE_FAILED,logical_path_));
}
void ScopedDownloadFile::Detach() {retained_=true;DownloadFileImpl::Detach();}
void ScopedDownloadFile::Cancel() {
  DownloadFileImpl::Pause();DownloadFileImpl::Detach();
  retained_=lease_->keep;
  if(!retained_ && !terminal_)terminal_=lease_->directory->Delete(lease_->identity);
}
download::DownloadInterruptReason ScopedDownloadFile::ValidateAndWriteDataToFile(
    int64_t offset,base::span<const uint8_t> validate,base::span<const uint8_t> write) {
  if(!lease_->directory->Valid())return download::DOWNLOAD_INTERRUPT_REASON_FILE_ACCESS_DENIED;
  if(!lease_->directory->HasSpace(write.size()))return download::DOWNLOAD_INTERRUPT_REASON_FILE_NO_SPACE;
  const auto result=DownloadFileImpl::ValidateAndWriteDataToFile(offset,validate,write);
  if(result==download::DOWNLOAD_INTERRUPT_REASON_NONE && !write.empty() && lease_->hash) {
    if(offset+static_cast<int64_t>(validate.size())!=lease_->bytes)lease_->hash.reset();
    else {lease_->hash->Update(write);lease_->bytes+=static_cast<int64_t>(write.size());}
  }
  return result;
}
} // namespace
FileFactory::FileFactory(std::shared_ptr<Leases> leases):leases_(std::move(leases)){}
FileFactory::~FileFactory()=default;
download::DownloadFile* FileFactory::CreateFile(std::unique_ptr<download::DownloadSaveInfo> info,
    const base::FilePath&,std::unique_ptr<download::InputStream> stream,uint32_t id,
    const base::FilePath&,base::WeakPtr<download::DownloadDestinationObserver> observer) {
  const auto found=leases_->find(info->file_path.value());
  // Only the prior consent gate can populate this registry and provide the FD.
  CHECK(found!=leases_->end() && info->file.IsValid());
  return new ScopedDownloadFile(found->second,std::move(info),std::move(stream),id,observer);
}
} // namespace pen::downloads
