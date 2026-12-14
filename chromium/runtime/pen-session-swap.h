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
#ifndef PEN_SESSION_SWAP_H_
#define PEN_SESSION_SWAP_H_

#include <atomic>
#include <cerrno>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fcntl.h>
#include <fstream>
#include <signal.h>
#include <spawn.h>
#include <sstream>
#include <string>
#include <sys/file.h>
#include <sys/resource.h>
#include <sys/stat.h>
#include <sys/statvfs.h>
#include <sys/wait.h>
#include <thread>
#include <unistd.h>
#include <vector>

namespace pen::memory {
enum class SwapPresence { Absent, Active, Unknown };

struct SwapOperations {
  virtual ~SwapOperations() = default;
  virtual void SetLeaseFd(int) {}
  virtual SwapPresence Presence(const std::string& path) = 0;
  virtual bool Initialize(const std::string& path) = 0;
  virtual bool Enable(const std::string& path) = 0;
  virtual bool Disable(const std::string& path) = 0;
  virtual bool CommandPending() const = 0;
};

inline std::string DecodeSwapPath(const std::string& value) {
  std::string result;
  for (size_t i=0;i<value.size();++i) {
    if (value[i]=='\\') {
      if (i+3>=value.size() || value[i+1]<'0' || value[i+1]>'7' ||
          value[i+2]<'0' || value[i+2]>'7' || value[i+3]<'0' || value[i+3]>'7') return {};
      const char c=static_cast<char>((value[i+1]-'0')*64+(value[i+2]-'0')*8+value[i+3]-'0');
      if (!c) return {};
      result+=c;i+=3;
    } else result+=value[i];
  }
  return result;
}

inline SwapPresence ReadSwapPresence(std::istream& input,const std::string& path) {
  std::string line;
  if (!std::getline(input,line) || line.find("Filename")==std::string::npos) return SwapPresence::Unknown;
  bool active=false;
  while (std::getline(input,line)) {
    std::istringstream row(line);
    std::string name,type,extra;unsigned long long size,used;int priority;
    if (!(row>>name>>type>>size>>used>>priority) || row>>extra || used>size) return SwapPresence::Unknown;
    name=DecodeSwapPath(name);
    if (name.empty()) return SwapPresence::Unknown;
    if (name==path) active=true;
  }
  if (input.bad()) return SwapPresence::Unknown;
  return active?SwapPresence::Active:SwapPresence::Absent;
}

// A privileged host task, never a renderer-selectable command runner.
class NativeSwapOperations final : public SwapOperations {
 public:
  void SetLeaseFd(int fd) override {lease_=fd;}
  SwapPresence Presence(const std::string& path) override {
    std::ifstream input("/proc/swaps");
    return ReadSwapPresence(input,path);
  }
  bool Initialize(const std::string& path) override {return Command("/sbin/mkswap",path);}
  bool Enable(const std::string& path) override {return Command("/sbin/swapon",path);}
  bool Disable(const std::string& path) override {return Command("/sbin/swapoff",path);}
  bool CommandPending() const override {return pending_;}
 private:
  bool Command(const char* program,const std::string& path) {
    if (pending_) {errno=EBUSY;return false;}
    char resolved[4096];struct stat executable{};
    if (!realpath(program,resolved) || stat(resolved,&executable) || !S_ISREG(executable.st_mode) ||
        executable.st_uid!=0 || (executable.st_mode&0022)) {errno=EPERM;return false;}
    posix_spawn_file_actions_t actions;
    int error=posix_spawn_file_actions_init(&actions);
    if (error) {errno=error;return false;}
    error=posix_spawn_file_actions_addopen(&actions,STDIN_FILENO,"/dev/null",O_RDONLY,0);
    if (!error) error=posix_spawn_file_actions_addopen(&actions,STDOUT_FILENO,"/dev/null",O_WRONLY,0);
    if (!error) error=posix_spawn_file_actions_addopen(&actions,STDERR_FILENO,"/dev/null",O_WRONLY,0);
    // A timed-out kernel operation must keep the lease even after its owner
    // exits, so the next session cannot reuse or format the same swap file.
    if (!error && lease_>=0)error=posix_spawn_file_actions_adddup2(&actions,lease_,198);
    std::string target=path;
    char* arguments[]={const_cast<char*>(program),target.data(),nullptr};
    char envPath[]="PATH=/usr/sbin:/usr/bin:/sbin:/bin",locale[]="LC_ALL=C";
    char* environment[]={envPath,locale,nullptr};
    pid_t child=-1;
    if (!error) error=posix_spawn(&child,program,&actions,nullptr,arguments,environment);
    posix_spawn_file_actions_destroy(&actions);
    if (error) {errno=error;return false;}
    auto end=std::chrono::steady_clock::now()+std::chrono::seconds(15);
    bool cancelled=false,killed=false;
    for (;;) {
      int status=0;pid_t returned=waitpid(child,&status,WNOHANG);
      if (returned==child) {
        if (WIFEXITED(status) && WEXITSTATUS(status)==0) return true;
        errno=cancelled?ETIMEDOUT:EIO;return false;
      }
      if (returned<0 && errno!=EINTR) {pending_=true;return false;}
      if (std::chrono::steady_clock::now()>=end) {
        if (!cancelled) {kill(child,SIGTERM);cancelled=true;end+=std::chrono::seconds(2);}
        else if (!killed) {kill(child,SIGKILL);killed=true;end+=std::chrono::seconds(2);}
        else {pending_=true;errno=ETIMEDOUT;return false;}
      }
      std::this_thread::sleep_for(std::chrono::milliseconds(25));
    }
  }
  bool pending_=false;
  int lease_=-1;
};

class SessionSwap {
 public:
  static constexpr off_t kBytes=1024LL*1024*1024;
  explicit SessionSwap(std::string work,SwapOperations& operations)
      : directory_(std::move(work)+"/platform-memory"),path_(directory_+"/session.swap"),ops_(operations) {}
  ~SessionSwap() {Finish();if (lock_>=0)close(lock_);if(dir_>=0)close(dir_);}
  SessionSwap(const SessionSwap&)=delete;
  SessionSwap& operator=(const SessionSwap&)=delete;
  void Start() {
    if (started_ || finished_) return;
    started_=true;
    worker_=std::thread([this] {setpriority(PRIO_PROCESS,0,10);Prepare();});
  }
  bool Finish() {
    cancel_=true;
    if(worker_.joinable())worker_.join();
    if (finished_) return clean_;
    finished_=true;
    if (!owned_) return clean_;
    clean_=Cleanup();
    if(clean_)Publish("removed",0);
    return clean_;
  }
 private:
  void Publish(const char* phase,int error) {
    std::fprintf(stderr,"Pen session swap: phase=%s errno=%d bytes=%lld\n",phase,error,static_cast<long long>(kBytes));
    if(error && first_failure_.empty()){first_failure_=phase;first_error_=error;}
    if(dir_<0 || !owned_)return;
    struct stat stale{};
    if(!fstatat(dir_,"status.new",&stale,AT_SYMLINK_NOFOLLOW)) {
      if(!S_ISREG(stale.st_mode) || stale.st_uid!=geteuid() ||
          (stale.st_mode&0777)!=0600 || stale.st_nlink!=1 || unlinkat(dir_,"status.new",0))return;
    } else if(errno!=ENOENT)return;
    int file=openat(dir_,"status.new",O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0600);
    if(file<0)return;
    const auto text=std::string("{\"version\":1,\"phase\":\"")+phase+"\",\"errno\":"+std::to_string(error)+
        ",\"bytes\":"+std::to_string(kBytes)+",\"first_failure\":\""+first_failure_+
        "\",\"first_errno\":"+std::to_string(first_error_)+"}";
    bool ok=write(file,text.data(),text.size())==static_cast<ssize_t>(text.size()) && fsync(file)==0;
    close(file);
    if(ok)ok=renameat(dir_,"status.new",dir_,"status")==0;
    if(ok)fsync(dir_);else unlinkat(dir_,"status.new",0);
  }
  bool SameFile(int file) const {
    struct stat held{},named{};
    return !fstat(file,&held) && !fstatat(dir_,"session.swap",&named,AT_SYMLINK_NOFOLLOW) &&
        S_ISREG(held.st_mode) && S_ISREG(named.st_mode) && held.st_nlink==1 &&
        held.st_uid==geteuid() && (held.st_mode&0777)==0600 &&
        held.st_dev==named.st_dev && held.st_ino==named.st_ino;
  }
  bool Lease(int file,bool create) {
    struct stat st{};
    if(!SameFile(file) || fstat(file,&st))return false;
    const std::string value=std::to_string(st.st_dev)+":"+std::to_string(st.st_ino)+"\n";
    const int flags=create?O_WRONLY|O_CREAT|O_EXCL:O_RDONLY;
    int fd=openat(dir_,"lease",flags|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC,0600);
    struct stat record{};bool ok=fd>=0 && !fstat(fd,&record) && S_ISREG(record.st_mode) &&
        record.st_uid==geteuid() && (record.st_mode&0777)==0600 && record.st_nlink==1;
    if(ok && create)ok=write(fd,value.data(),value.size())==static_cast<ssize_t>(value.size()) && fsync(fd)==0 && fsync(dir_)==0;
    else if(ok) {
      char bytes[128];ssize_t size=read(fd,bytes,sizeof(bytes));
      ok=size==static_cast<ssize_t>(value.size()) && std::string(bytes,size)==value;
    }
    if(fd>=0)close(fd);
    return ok;
  }
  bool Cleanup() {
    if(ops_.CommandPending()){Publish("command-pending",EBUSY);return false;}
    int file=openat(dir_,"session.swap",O_RDONLY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);
    if(file<0) {
      if(errno==ENOENT && ops_.Presence(path_)==SwapPresence::Absent) {
        struct stat stale{};
        if(fstatat(dir_,"lease",&stale,AT_SYMLINK_NOFOLLOW))return errno==ENOENT;
        return S_ISREG(stale.st_mode) && stale.st_uid==geteuid() &&
            (stale.st_mode&0777)==0600 && stale.st_nlink==1 && unlinkat(dir_,"lease",0)==0;
      }
      Publish("cleanup-failed",errno);return false;
    }
    bool ok=SameFile(file) && Lease(file,false);
    errno=0;
    const auto presence=ok?ops_.Presence(path_):SwapPresence::Unknown;
    if(presence==SwapPresence::Active)ok=ops_.Disable(path_);
    else if(presence==SwapPresence::Unknown)ok=false;
    if(ok)ok=!ops_.CommandPending() && ops_.Presence(path_)==SwapPresence::Absent && SameFile(file);
    if(ok)ok=unlinkat(dir_,"session.swap",0)==0 && unlinkat(dir_,"lease",0)==0 && fsync(dir_)==0;
    const int error=errno;close(file);
    if(!ok)Publish("cleanup-pending",error?error:EBUSY);
    return ok;
  }
  void Prepare() {
    if(mkdir(directory_.c_str(),0700) && errno!=EEXIST){Publish("directory-failed",errno);return;}
    char canonical[4096];
    if(!realpath(directory_.c_str(),canonical) || directory_!=canonical){Publish("directory-unsafe",EPERM);return;}
    dir_=open(directory_.c_str(),O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
    struct stat st{};
    if(dir_<0 || fstat(dir_,&st) || st.st_uid!=geteuid() || (st.st_mode&0777)!=0700) {
      Publish("directory-unsafe",EPERM);return;
    }
    lock_=openat(dir_,"lock",O_RDWR|O_CREAT|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC,0600);
    if(lock_<0 || fstat(lock_,&st) || !S_ISREG(st.st_mode) || st.st_uid!=geteuid() ||
        st.st_nlink!=1 || (st.st_mode&0777)!=0600 || flock(lock_,LOCK_EX|LOCK_NB)) {
      Publish("lock-busy",EBUSY);return;
    }
    owned_=true;
    ops_.SetLeaseFd(lock_);
    // Never overwrite an active file retained by a previous owner.
    if(!Cleanup()){clean_=false;return;}
    clean_=true;
    if(cancel_)return;
    struct statvfs space{};
    if(fstatvfs(dir_,&space) || space.f_bavail*static_cast<unsigned long long>(space.f_frsize)<
        static_cast<unsigned long long>(kBytes)+512ULL*1024*1024) {Publish("disk-space",ENOSPC);return;}
    int file=openat(dir_,"session.swap",O_RDWR|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0600);
    if(file<0){Publish("create-failed",errno);return;}
    if(!Lease(file,true)){Publish("lease-failed",errno?errno:EIO);close(file);clean_=false;return;}
    Publish("allocating",0);
    int error=posix_fallocate(file,0,kBytes);
    if(!error && !cancel_ && SameFile(file) && fsync(file)==0) {
      errno=0;
      bool ready=ops_.Initialize(path_) && !cancel_ && ops_.Enable(path_);
      if(!ready || ops_.Presence(path_)!=SwapPresence::Active)Publish("activation-failed",errno?errno:EIO);
      else Publish("active",0);
    } else Publish(cancel_?"cancelled":"allocation-failed",error?error:errno);
    close(file);
  }
  std::string directory_,path_;
  std::string first_failure_;
  int first_error_=0;
  SwapOperations& ops_;
  std::thread worker_;
  std::atomic<bool> cancel_{false};
  int dir_=-1,lock_=-1;
  bool started_=false,finished_=false,owned_=false,clean_=true;
};
} // namespace pen::memory
#endif
