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
// Exercise production ResumeFile and DownloadSchedule with real private files.
#include "pen_update_resume.h"
#include "pen_update_model.h"
#include <openssl/evp.h>
#include <cassert>
#include <filesystem>
#include <fcntl.h>
#include <iostream>
#include <sys/stat.h>
#include <sys/statvfs.h>
#include <sys/wait.h>
#include <unistd.h>

bool insufficient_space=false;
extern "C" int __real_fstatvfs(int,struct statvfs*);
extern "C" int __wrap_fstatvfs(int fd,struct statvfs* space) {
  int result=__real_fstatvfs(fd,space);
  if (!result && insufficient_space) space->f_bavail=0;
  return result;
}

namespace {
using pen::update::ResumeFile;
constexpr auto chunk=pen::update::kDownloadChunkBytes;
constexpr auto total=chunk*3+8;
constexpr char url[]="https://cdn.ls-jl.cn/chromium/1.0.7/browser.amr";
std::optional<ResumeFile::Digest> Hash(int fd,uint64_t at,uint64_t length) {
  auto* context=EVP_MD_CTX_new(); assert(context);
  assert(EVP_DigestInit_ex(context,EVP_sha256(),nullptr));
  std::array<uint8_t,65536> bytes{};
  bool ok=true;
  while (length) {
    auto size=std::min<uint64_t>(bytes.size(),length);
    auto read=pread(fd,bytes.data(),size,at);
    if (read<=0) { ok=false; break; }
    assert(EVP_DigestUpdate(context,bytes.data(),read)); at+=read; length-=read;
  }
  ResumeFile::Digest result{}; unsigned size=0;
  if(ok) assert(EVP_DigestFinal_ex(context,result.data(),&size) && size==result.size());
  EVP_MD_CTX_free(context); return ok ? std::optional(result) : std::nullopt;
}
void Fill(ResumeFile& file,uint64_t offset,uint64_t length,char byte) {
  std::string data(length,byte);
  assert(pwrite(file.fd(),data.data(),data.size(),offset)==static_cast<ssize_t>(length));
}
struct Directory {
  std::string root,path;
  Directory() {
    char pattern[]="/tmp/pen-update-resume-XXXXXX";
    root=mkdtemp(pattern); assert(!root.empty()); path=root+"/candidate.amr";
  }
  ~Directory() {std::filesystem::remove_all(root);}
};
void CrashResumeAndCorruption() {
  Directory d;
  pid_t child=fork(); assert(child>=0);
  if (!child) {
    ResumeFile file(d.path,url,Hash); assert(file.Open() && file.Prepare(total,"\"one\""));
    Fill(file,0,chunk,'A'); assert(file.Checkpoint(0,chunk));
    Fill(file,chunk,chunk,'B'); assert(file.Checkpoint(chunk,chunk));
    Fill(file,chunk*2,37,'X');  // Incomplete, never checkpointed.
    _exit(0);  // No destructor, exercising the real restart journal.
  }
  int status=0; assert(waitpid(child,&status,0)==child && WIFEXITED(status) && !WEXITSTATUS(status));
  {
    ResumeFile file(d.path,url,Hash); assert(file.Open());
    assert(file.snapshot().complete_offsets==std::vector<uint64_t>({0,chunk}));
    insufficient_space=true;assert(!file.Prepare(total,"\"one\""));insufficient_space=false;
    assert(file.Prepare(total,"\"one\""));
    pen::update::DownloadSchedule schedule(chunk,total);
    assert(schedule.Restore(total,file.snapshot().etag,file.snapshot().complete_offsets));
    auto initial=schedule.Poll(0).at(0);
    assert(initial.offset==0 && initial.if_range=="\"one\"");
    assert(schedule.completed_bytes()==chunk);  // First chunk always live-validated.
    Fill(file,chunk,1,'!');  // Same length, but corrupted payload.
  }
  {
    ResumeFile file(d.path,url,Hash); assert(file.Open());
    assert(file.snapshot().complete_offsets==std::vector<uint64_t>({0}));
    assert(file.Prepare(total,"\"two\""));
    assert(file.snapshot().complete_offsets.empty());
    assert(file.snapshot().etag=="\"two\"");
    Fill(file,chunk,chunk,'C'); assert(file.Checkpoint(chunk,chunk));
    assert(!file.Checkpoint(chunk+1,chunk));
    assert(!file.Checkpoint(chunk,chunk-1));
  }
  { ResumeFile other(d.path,std::string(url)+"different",Hash); assert(other.Open());
    assert(!other.snapshot().total); }
  { ResumeFile file(d.path,url,Hash); assert(file.Open());
    assert(file.snapshot().complete_offsets==std::vector<uint64_t>({chunk}));
    assert(file.Prepare(total,"W/\"weak\""));
    assert(file.snapshot().etag.empty()); }
  { ResumeFile file(d.path,url,Hash); assert(file.Open()); assert(!file.snapshot().total); }
}
void JournalAndOwnership() {
  Directory d;
  {
    ResumeFile file(d.path,url,Hash); assert(file.Open() && file.Prepare(total,"\"one\""));
    ResumeFile second(d.path,url,Hash); assert(!second.Open());
    Fill(file,chunk,chunk,'B'); assert(file.Checkpoint(chunk,chunk));
  }
  // Torn journal cannot restore data. Wrong-size data also invalidates all bits.
  assert(!truncate((d.path+".resume").c_str(),12));
  { ResumeFile file(d.path,url,Hash); assert(file.Open()); assert(!file.snapshot().total);
    assert(file.Prepare(total,"\"one\""));
    Fill(file,0,chunk,'A'); assert(file.Checkpoint(0,chunk)); }
  assert(!truncate((d.path+".part").c_str(),total-1));
  { ResumeFile file(d.path,url,Hash); assert(file.Open()); assert(!file.snapshot().total); }
  std::filesystem::remove(d.path+".part");
  assert(!symlink("foreign",(d.path+".part").c_str()));
  { ResumeFile file(d.path,url,Hash); assert(!file.Open()); }
  assert(std::filesystem::is_symlink(d.path+".part"));
}
void CommitAndLiveIdentity() {
  Directory d;
  {
    ResumeFile file(d.path,url,Hash); assert(file.Open() && file.Prepare(total,"\"one\""));
    for(uint64_t offset=0;offset<total;offset+=chunk) {
      auto size=std::min(chunk,total-offset); Fill(file,offset,size,'Z'); assert(file.Checkpoint(offset,size));
    }
    assert(!std::filesystem::exists(d.path)); assert(file.Commit());
  }
  {
    ResumeFile file(d.path,url,Hash); assert(file.Open());
    assert(file.snapshot().complete_offsets.size()==4);
    assert(file.Prepare(total,"\"one\"")); assert(!std::filesystem::exists(d.path));
    assert(file.Commit());
  }
  pen::update::DownloadSchedule resumed(chunk,total);
  assert(resumed.Restore(total,"\"one\"",{0,chunk,2*chunk,3*chunk}));
  auto request=resumed.Poll(0).at(0);
  assert(resumed.OnHeaders(request.id,{200,total,"","\"new\"",true})==pen::update::HeaderAction::kReject);
  assert(resumed.state()==pen::update::DownloadState::kFailed);
  for (int status:{206,416}) {
    pen::update::DownloadSchedule changed(chunk,total);
    assert(changed.Restore(total,"\"one\"",{chunk})); auto r=changed.Poll(0).at(0);
    assert(changed.OnHeaders(r.id,{status,chunk,"bytes 0-524287/1572872","\"two\"",true})==
        pen::update::HeaderAction::kReject);
  }
}
}
int main() {
  CrashResumeAndCorruption(); JournalAndOwnership(); CommitAndLiveIdentity();
  std::cout<<"Production resume: crash/reopen, real SHA-256, corrupt/truncated data, torn journal, entity change, full-file/416 rejection, locks and atomic candidate passed\n";
}
