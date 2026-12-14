// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 Pb 测试场景、预期结果及断言，不含提取方法和接口模拟。
// Only Pb scenarios, expected results and assertions; excludes extracted methods and interface mocks.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
// Actual production Disk, Finish, Cancel and destructor, supplied by runner.
// Syscalls use real private temp files; failure injection never fills a disk.
// Only Chromium callback/task/FilePath boundaries are host adapters.
#include "pen_update_model.h"
#include "pen_update_sources.h"
#include "pen_update_resume.h"
#include <openssl/sha.h>
#include <algorithm>
#include <atomic>
#include <cassert>
#include <cerrno>
#include <deque>
#include <filesystem>
#include <fcntl.h>
#include <fstream>
#include <functional>
#include <iostream>
#include <limits>
#include <map>
#include <memory>
#include <set>
#include <span>
#include <string>
#include <sys/stat.h>
#include <sys/statvfs.h>
#include <tuple>
#include <unistd.h>
#include <utility>

#define FROM_HERE 0
#define LOG(level) std::clog
template<class T> using scoped_refptr=std::shared_ptr<T>;
namespace base {
using std::span;
class FilePath {
 public:
  explicit FilePath(std::string value={}) : value_(std::move(value)) {}
  bool empty() const { return value_.empty(); }
  const std::string& value() const { return value_; }
  FilePath DirName() const { return FilePath(std::filesystem::path(value_).parent_path().string()); }
  FilePath BaseName() const { return FilePath(std::filesystem::path(value_).filename().string()); }
 private:
  std::string value_;
};
template<class F,class... Args> auto BindOnce(F f,Args... args) {
  return [f=std::move(f),args=std::make_tuple(std::move(args)...)](auto... remaining) mutable {
    return std::apply([&](auto&&... bound) {
      return std::invoke(f,std::move(bound)...,std::move(remaining)...);
    },std::move(args));
  };
}
class SequencedTaskRunner {
 public:
  bool accepting=true;
  std::deque<std::function<void()>> work,replies;
  template<class Work,class Reply> bool PostTaskAndReplyWithResult(int,Work task,Reply reply) {
    if(!accepting)return false;
    work.push_back([this,task=std::move(task),reply=std::move(reply)]() mutable {
      auto result=task();
      replies.push_back([reply=std::move(reply),result]() mutable {reply(result);});
    });
    return true;
  }
  void IO() {while(!work.empty()){auto next=std::move(work.front());work.pop_front();next();}}
  void Reply() {while(!replies.empty()){auto next=std::move(replies.front());replies.pop_front();next();}}
  void Drain() {while(!work.empty()||!replies.empty()){IO();Reply();}}
};
}
namespace {
bool low_space=false,truncate_error=false,sync_error=false;
int interrupted_writes=0,write_error_after=-1,write_calls=0,sync_calls=0;
size_t max_write=std::numeric_limits<size_t>::max();
uint64_t free_blocks=65536;
int DiskSpace(int,struct statvfs* out) {
  *out={};out->f_frsize=4096;out->f_bavail=low_space?0:free_blocks;
  return 0;
}
int Truncate(int fd,off_t size) {
  if(truncate_error){errno=ENOSPC;return -1;}return ftruncate(fd,size);
}
ssize_t Write(int fd,const void* data,size_t size,off_t offset) {
  ++write_calls;
  if(interrupted_writes>0){--interrupted_writes;errno=EINTR;return -1;}
  if(write_error_after>=0 && write_calls>write_error_after){errno=ENOSPC;return -1;}
  return pwrite(fd,data,std::min(size,max_write),offset);
}
int Sync(int fd) {++sync_calls;if(sync_error){errno=EIO;return -1;}return fsync(fd);}
}
namespace pen {
std::optional<update::ResumeFile::Digest> HashDownloadRange(int fd,uint64_t offset,uint64_t length) {
  std::string bytes(length,'\0');
  if(pread(fd,bytes.data(),bytes.size(),offset)!=static_cast<ssize_t>(length))return std::nullopt;
  update::ResumeFile::Digest result{};
  SHA256(reinterpret_cast<const unsigned char*>(bytes.data()),bytes.size(),result.data());
  return result;
}
struct ServiceNetwork {
  int releases=0;
  std::vector<uint64_t> cancelled;
  void Cancel(uint64_t id){cancelled.push_back(id);}
  void ReleaseUpdateServers(){++releases;}
};
class UpdateDownload {
 public:
  struct Disk;
  struct CompletionCallback {
    std::function<void(bool,std::string)> callback;
    explicit operator bool() const{return bool(callback);}
    void Run(bool ok,std::string error){auto next=std::move(callback);if(next)next(ok,std::move(error));}
  };
  struct Timer {int stops=0;void Stop(){++stops;}};
  explicit UpdateDownload(ServiceNetwork* network,std::shared_ptr<base::SequencedTaskRunner> io)
      :network_(network),io_(std::move(io)){}
  ~UpdateDownload();
  void Finish(bool,std::string);
  void Cancel();
  ServiceNetwork* network_;
  std::shared_ptr<base::SequencedTaskRunner> io_;
  std::shared_ptr<Disk> disk_;
  pen::update::DownloadSchedule schedule_{4,100,2};
  std::unique_ptr<pen::update::SourcePolicy> sources_;
  std::map<uint64_t,int> streams_;
  std::set<uint64_t> probe_requests_;
  CompletionCallback completed_;
  bool finishing_=false;
  bool trial_full_concurrency_=false;
  int64_t last_trial_log_ms_=0;
  void PublishProgress() {}
  Timer probe_deadline_,ramp_,progress_timer_;
};
#define fstatvfs DiskSpace
#define ftruncate Truncate
#define pwrite ::Write
#define fsync Sync
PRODUCTION_DISK
#undef fstatvfs
#undef ftruncate
#undef pwrite
#undef fsync
PRODUCTION_FINISH
PRODUCTION_CANCEL
PRODUCTION_DESTRUCTOR
}
namespace {
struct Directory {
  std::string root;
  Directory() {
    char pattern[]="/tmp/pen-update-disk-XXXXXX";
    root=mkdtemp(pattern);assert(!root.empty());
    low_space=truncate_error=sync_error=false;
    interrupted_writes=0;write_error_after=-1;write_calls=sync_calls=0;
    max_write=std::numeric_limits<size_t>::max();
    free_blocks=65536;
  }
  ~Directory(){std::filesystem::remove_all(root);}
  std::string Path() const{return root+"/candidate.amr";}
};
std::string Read(const std::string& path) {
  std::ifstream stream(path,std::ios::binary);
  return std::string(std::istreambuf_iterator<char>(stream),{});
}
std::shared_ptr<pen::UpdateDownload::Disk> Open(const std::string& path) {
  auto disk=std::make_shared<pen::UpdateDownload::Disk>();disk->path=base::FilePath(path);
  assert(disk->Open());return disk;
}
void DiskBoundaries() {
  Directory directory;
  auto disk=Open(directory.Path());
  struct stat st{};assert(!fstat(disk->fd,&st)&&((st.st_mode&0777)==0600));
  assert(!disk->Write(0,"x"));
  low_space=true;assert(!disk->Resize(16));assert(!disk->Write(0,"x"));
  assert(!fstat(disk->fd,&st)&&st.st_size==0);
  low_space=false;truncate_error=true;assert(!disk->Resize(16));assert(!disk->Write(0,"x"));
  truncate_error=false;
  free_blocks=std::numeric_limits<uint64_t>::max()/4096+1;  // Multiplication would wrap to zero.
  assert(disk->Resize(16));
  interrupted_writes=1;max_write=3;
  assert(disk->Write(0,"ABCDEFGHIJKLMNOP"));
  assert(write_calls>5);
  assert(!disk->Write(16,"x") && !disk->Write(UINT64_MAX,"x"));
  assert(Read(directory.Path())=="ABCDEFGHIJKLMNOP");
  assert(disk->Close(true));assert(sync_calls==1);
  disk->retained=true;disk.reset();assert(std::filesystem::exists(directory.Path()));
}
void FailuresAndOwnership() {
  Directory directory;
  auto disk=Open(directory.Path());assert(disk->Resize(8));
  write_error_after=0;assert(!disk->Write(0,"payload"));
  sync_error=true;assert(!disk->Close(true));assert(!std::filesystem::exists(directory.Path()));
  disk.reset();
  {std::ofstream(directory.Path())<<"foreign";}
  auto rejected=std::make_shared<pen::UpdateDownload::Disk>();rejected->path=base::FilePath(directory.Path());
  assert(!rejected->Open());rejected.reset();assert(Read(directory.Path())=="foreign");
  unlink(directory.Path().c_str());
  disk=Open(directory.Path());
  unlink(directory.Path().c_str());{std::ofstream(directory.Path())<<"replacement";}
  disk->Close(false);disk.reset();assert(Read(directory.Path())=="replacement");
}
void AnchoredDirectory() {
  Directory directory;
  auto sub=directory.root+"/owned";assert(!mkdir(sub.c_str(),0700));
  auto disk=Open(sub+"/candidate.amr");
  auto moved=directory.root+"/moved";assert(!rename(sub.c_str(),moved.c_str()));
  assert(!mkdir(sub.c_str(),0700));{std::ofstream(sub+"/candidate.amr")<<"foreign";}
  disk->Close(false);disk.reset();
  assert(!std::filesystem::exists(moved+"/candidate.amr"));
  assert(Read(sub+"/candidate.amr")=="foreign");
}
void FinishWindow(bool cancel,bool destroy) {
  Directory directory;
  pen::ServiceNetwork network;
  auto io=std::make_shared<base::SequencedTaskRunner>();
  auto owner=std::make_unique<pen::UpdateDownload>(&network,io);
  owner->disk_=Open(directory.Path());assert(owner->disk_->Resize(8));assert(owner->disk_->Write(0,"payload!"));
  int callbacks=0;bool succeeded=false;std::string error;
  owner->completed_.callback=[&](bool ok,std::string reason){++callbacks;succeeded=ok;error=reason;};
  owner->probe_requests_={1,2};
  owner->Finish(true,"");owner->Finish(true,"");
  assert(callbacks==0 && network.releases==1 && network.cancelled.size()==2);
  assert(owner->probe_deadline_.stops==1 && owner->ramp_.stops==1 && owner->progress_timer_.stops==1);
  io->IO();assert(callbacks==0 && std::filesystem::exists(directory.Path()));
  if(cancel)owner->Cancel();
  if(destroy)owner.reset();
  io->Reply();
  if(cancel||destroy)assert(callbacks==0);  // Discard still requires an IO fence.
  io->Drain();assert(callbacks==1 && succeeded==!(cancel||destroy));
  if(cancel||destroy)assert(error=="download_cancelled");
  if(owner){owner->Cancel();owner.reset();}
  assert(std::filesystem::exists(directory.Path())==!(cancel||destroy));
}
void QueuedCancel() {
  Directory directory;
  pen::ServiceNetwork network;auto io=std::make_shared<base::SequencedTaskRunner>();
  pen::UpdateDownload owner(&network,io);
  owner.disk_=Open(directory.Path());assert(owner.disk_->Resize(8));
  auto disk=owner.disk_;
  bool write_replied=false,completed=false;
  io->PostTaskAndReplyWithResult(0,[disk]{return disk->Write(0,"payload!");},[&](bool ok){assert(!ok);write_replied=true;});
  owner.completed_.callback=[&](bool ok,std::string reason){assert(!ok&&reason=="download_cancelled"&&write_replied);completed=true;};
  owner.Cancel();assert(!completed);io->Drain();
  assert(completed && write_calls==0 && !std::filesystem::exists(directory.Path()));
}
void CancelBeforeOpen() {
  Directory directory;
  pen::ServiceNetwork network;auto io=std::make_shared<base::SequencedTaskRunner>();
  pen::UpdateDownload owner(&network,io);owner.disk_=std::make_shared<pen::UpdateDownload::Disk>();
  owner.disk_->path=base::FilePath(directory.Path());
  io->PostTaskAndReplyWithResult(0,[disk=owner.disk_]{return disk->Open();},[](bool ok){assert(!ok);});
  int callbacks=0;owner.completed_.callback=[&](bool ok,std::string reason){assert(!ok&&reason=="download_cancelled");++callbacks;};
  owner.Cancel();owner.Cancel();io->Drain();
  assert(callbacks==1 && !std::filesystem::exists(directory.Path()));
}
void CancelRetainsResume() {
  Directory directory;
  pen::ServiceNetwork network;auto io=std::make_shared<base::SequencedTaskRunner>();
  pen::UpdateDownload owner(&network,io);
  owner.disk_=std::make_shared<pen::UpdateDownload::Disk>();
  owner.disk_->path=base::FilePath(directory.Path());
  owner.disk_->resume_url="https://cdn.ls-jl.cn/chromium/2.0.0/a.amr";
  assert(owner.disk_->Open());
  const auto chunk=pen::update::kDownloadChunkBytes;
  assert(owner.disk_->Resize(chunk*2,"\"entity\""));
  assert(owner.disk_->Write(0,std::string(chunk,'x')));
  assert(owner.disk_->resume->Checkpoint(0,chunk));
  owner.Cancel();io->Drain();
  assert(std::filesystem::exists(directory.Path()+".part"));
  pen::update::ResumeFile reopened(directory.Path(),owner.disk_->resume_url,pen::HashDownloadRange);
  assert(reopened.Open() && reopened.snapshot().complete_offsets==std::vector<uint64_t>{0});
  pen::update::DownloadSchedule schedule(chunk,chunk*2);
  assert(schedule.Restore(reopened.snapshot().total,reopened.snapshot().etag,reopened.snapshot().complete_offsets));
  assert(schedule.Poll(0).at(0).offset==0); // Remote identity must be established again.
}
}
int main() {
  DiskBoundaries();FailuresAndOwnership();AnchoredDirectory();
  FinishWindow(false,false);FinishWindow(true,false);FinishWindow(false,true);
  QueuedCancel();CancelBeforeOpen();CancelRetainsResume();
  std::cout<<"Production Disk/Finish/Cancel: bounded positional IO, low space, short/EINTR writes, fsync, owned unlink, queued drain and late cancellation passed\n";
}
