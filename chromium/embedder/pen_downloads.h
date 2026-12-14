// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// DownloadRow
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#ifndef PEN_BROWSER_DOWNLOADS_H_
#define PEN_BROWSER_DOWNLOADS_H_
#include <deque>
#include <map>
#include <memory>
#include <string>
#include <vector>
#include "pen_download_file.h"
#include "pen_catalog_transfer.h"
#include "base/memory/raw_ptr.h"
#include "base/memory/weak_ptr.h"
#include "base/task/sequenced_task_runner.h"
#include "base/timer/timer.h"
#include "content/public/browser/download_manager.h"
#include "content/public/browser/download_manager_delegate.h"
#include "content/public/browser/weak_document_ptr.h"

namespace pen {
struct DownloadRow {
  std::string id,name,origin,state,error;
  int64_t received=0,total=0,speed=0;
  bool resumable=false;
  uint64_t operation=0;
  bool operator==(const DownloadRow&) const = default;
};
class Downloads final : public content::DownloadManagerDelegate,
                        public content::DownloadManager::Observer,
                        public download::DownloadItem::Observer {
 public:
  using Prompt=base::RepeatingCallback<void(const DownloadRow&,base::OnceCallback<void(bool)>)>;
  Downloads(content::BrowserContext*,base::FilePath private_directory,bool guest);
  ~Downloads() override;
  void Attach(Prompt,base::RepeatingClosure changed,base::RepeatingClosure dismiss);
  void BindManager(content::DownloadManager*);
  const std::vector<DownloadRow>& rows() const {return rows_;}
  const std::vector<downloads::FileIdentity>& files() const {return files_;}
  bool ready() const {return ready_;}
  const std::string& error() const {return error_;}
  void RefreshFiles();
  void Pause(const std::string&);
  void Resume(const std::string&);
  void Cancel(const std::string&,uint64_t operation);
  bool CanForgetFinished() const;
  void ForgetFinished();
  void DeleteFile(downloads::FileIdentity);
  using StoreDone=base::OnceCallback<void(std::string,std::string)>;
  void DownloadStore(content::WeakDocumentPtr,const GURL&,catalog::Detail,StoreDone);
  void Stop(base::OnceCallback<void(bool)> done);
  void PrepareDownloadFile(std::unique_ptr<download::DownloadCreateInfo>,
      base::OnceCallback<void(std::unique_ptr<download::DownloadCreateInfo>)>) override;
  std::unique_ptr<download::DownloadFileFactory> CreateDownloadFileFactory() override;
  bool OwnsDownloadFileOperations() override;
  void GetNextId(content::DownloadIdCallback) override;
  bool DetermineDownloadTarget(download::DownloadItem*,download::DownloadTargetCallback*) override;
  void CheckDownloadAllowed(const content::WebContents::Getter&,const GURL&,const std::string&,
      std::optional<url::Origin>,bool,bool,const std::string&,std::optional<ui::PageTransition>,
      content::CheckDownloadAllowedCallback) override;
  void GetSaveDir(content::BrowserContext*,base::FilePath*,base::FilePath*) override;
  bool ShouldAutomaticallyOpenFile(const GURL&,const base::FilePath&) override;
  bool ShouldOpenDownload(download::DownloadItem*,content::DownloadOpenDelayedCallback) override;
  void Shutdown() override;
  void OnDownloadCreated(content::DownloadManager*,download::DownloadItem*) override;
  void OnDownloadUpdated(download::DownloadItem*) override;
  void OnDownloadDestroyed(download::DownloadItem*) override;
  void ManagerGoingDown(content::DownloadManager*) override;
 private:
  struct Job;
  struct Pending;
  struct Disk;
  Job* Find(const std::string&);
  Job* ByGuid(const std::string&);
  void AssignGuid(Job&);
  void ClearGuid(Job&);
  bool AtCapacity() const;
  bool AdmitResume(const download::DownloadCreateInfo&);
  void Pump();
  void ResolveConsent(std::string,bool);
  void Begin(std::string);
  void Opened(std::string,std::shared_ptr<downloads::Lease>);
  void Reject(std::string,std::string);
  void FailStart(Job&,std::string);
  void DiscardPartial(Job&);
  void Notify(bool files_changed=false);
  void Tick();
  void SampleItem(Job&);
  void Snapshot(Job&,bool progress=false);
  void Checkpoint(std::string);
  void StartStore(Job&,std::shared_ptr<downloads::Lease>);
  void StoreFinished(std::string,uint64_t,downloads::FileIdentity,std::string);
  void ReadPartial(Job&);
  void ResumePrepared(std::string,uint64_t,std::shared_ptr<downloads::Lease>,int64_t,std::string);
  raw_ptr<content::BrowserContext> context_;
  raw_ptr<content::DownloadManager> manager_=nullptr;
  const bool guest_;
  scoped_refptr<base::SequencedTaskRunner> io_;
  std::shared_ptr<Disk> disk_;
  std::shared_ptr<downloads::Leases> leases_;
  catalog::Network catalog_network_;
  std::map<std::string,std::unique_ptr<Job>> jobs_;
  std::map<std::string,std::string> guid_index_;
  std::map<std::string,std::unique_ptr<Pending>> pending_;
  std::deque<std::string> consent_queue_,start_queue_;
  std::string shown_,error_;
  std::vector<DownloadRow> rows_;
  std::vector<downloads::FileIdentity> files_;
  Prompt prompt_;
  base::RepeatingClosure changed_;
  base::RepeatingClosure dismiss_;
  base::RepeatingTimer timer_;
  uint32_t next_id_=1;
  bool ready_=false,stopping_=false,listing_=false,refresh_pending_=false;
  bool notified_ready_=false;
  std::string notified_error_;
  bool observing_=false;
  base::WeakPtrFactory<Downloads> weak_{this};
};
}
#endif
