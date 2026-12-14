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
// Single-threaded native owner of the Chromium/Weston session. No run.sh.
#include "pen_exit.h"
#include "../shared/pen-drm-device.h"
#include "../shared/pen-device-tree.h"
#include "../shared/pen-gpu-diagnostics.h"
#include "pen_control.h"
#include "pen_capture_audio_config.h"
#include "../platform/media/pen-capture-discovery.h"
#include "../platform/media/pen-media-launch.h"
#include "../platform/pen-display-profile.h"
#include "../shared/pen-capture-route.h"
#include "../shared/pen-webgl-sync-policy.h"
#include "../shared/pen-code-cache-policy.h"
#include "../shared/pen-gpu-upload-reclaim-policy.h"
#include "../shared/pen-run-evidence.h"
#include "../shared/pen-update-bridge.h"
#include "pen-shared-memory.h"
#include "pen-memory-safety.h"
#include "pen-session-swap.h"
#include "pen-system-heap-profile.h"
#include "pen-elf-page.h"
#include "pen-firmware-mali.h"
#include "pen-platform-startup.h"
#include "../../jsapi/src/jsapi_browser/BrowserSessionPolicy.h"
#ifdef PEN_BROWSER_PM_DIAGNOSTIC
#include "../tests/pm_browser_binding.h"
#endif
#include <cerrno>
#include <chrono>
#include <climits>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <dirent.h>
#include <fcntl.h>
#include <map>
#include <signal.h>
#include <spawn.h>
#include <sqlite3.h>
#include <string>
#include <sys/file.h>
#include <sys/prctl.h>
#include <sys/stat.h>
#include <sys/utsname.h>
#include <sys/vfs.h>
#include <sys/wait.h>
#include <thread>
#include <utility>
#include <unistd.h>
#include <vector>

extern char** environ;
namespace {
using Environment = std::map<std::string, std::string>;
using Clock = std::chrono::steady_clock;
volatile sig_atomic_t stopping = 0;
void stopSignal(int) { stopping = 1; }
std::string env(const char* key, const char* fallback = "") { const char* value = getenv(key); return value ? value : fallback; }
void fail(const char* message) { std::fprintf(stderr, "Pen supervisor: %s\n", message); }
struct GpuStartupTrace {
  pen_gpu_trace value{};
  ~GpuStartupTrace(){pen_gpu_trace_close(&value);}
  void Event(unsigned stage,unsigned status=PEN_GPU_OK,unsigned type=0,int code=0) {
    pen_gpu_trace_event(&value,stage,status,type,code);
  }
};
bool maliExperimentSessionAllowed(bool marked, bool diagnostics, bool capture, bool input,
    int timeout, bool gpuDisabled, bool override, const std::string& preset, const std::string& work) {
  if (!marked) return preset != "driver-default";
  const auto slash = work.find_last_of('/');
  const auto name = work.substr(slash == std::string::npos ? 0 : slash + 1);
  const std::string prefix = "chromium-lab-";
  return diagnostics && capture && input && timeout >= 15 && timeout <= 900 && !gpuDisabled && !override
      && (preset == "baseline" || preset == "driver-default")
      && name.size() > prefix.size() && name.size() <= prefix.size() + 48
      && name.compare(0, prefix.size(), prefix) == 0
      && name.find_first_of("abcdefghijklmnopqrstuvwxyz0123456789", prefix.size()) == prefix.size()
      && name.find_first_not_of("abcdefghijklmnopqrstuvwxyz0123456789-", prefix.size()) == std::string::npos;
}
bool number(const char* key, int minimum, int maximum, int& value) {
  const std::string raw = env(key);
  char* end = nullptr;
  errno = 0;
  long parsed = std::strtol(raw.c_str(), &end, 10);
  if (raw.empty() || errno || !end || *end || parsed < minimum || parsed > maximum) return false;
  value = static_cast<int>(parsed); return true;
}
std::string readPrivate(const std::string& directory, const char* name) {
  int fd = open((directory + "/" + name).c_str(), O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC);
  struct stat st;
  std::string value;
  if (fd >= 0 && !fstat(fd, &st) && S_ISREG(st.st_mode) && st.st_uid == geteuid()
      && (st.st_mode & 0777) == 0600 && st.st_size > 0 && st.st_size < 4096) {
    value.resize(static_cast<size_t>(st.st_size));
    ssize_t size = read(fd, &value[0], value.size());
    if (size != static_cast<ssize_t>(value.size())) value.clear();
  }
  if (fd >= 0) close(fd);
  return value;
}
bool directory(const std::string& path) {
  if (mkdir(path.c_str(), 0700) && errno != EEXIST) return false;
  struct stat st;
  return !lstat(path.c_str(), &st) && S_ISDIR(st.st_mode) && st.st_uid == geteuid()
      && (st.st_mode & 0777) == 0700;
}
struct StartupReceipt {
  std::string var;
  std::string session;
  int lock;
  const char* phase = "preflight";
  bool completed = false;
  ~StartupReceipt() {
    if (!completed) {
      const std::string receipt = "{\"reason\":\"start_failed\",\"code\":2,\"session\":\"" + session +
          "\",\"everReady\":false,\"phase\":\"" + phase + "\"}";
      fail(phase);
      if (readPrivate(var, "browser-session") != session ||
          !pen::WriteSessionFile(var, "browser-exit.json", receipt))
        fail("startup failure receipt publication failed");
    }
    close(lock);
  }
};
bool launchScheme(const std::string& url) {
  const auto colon = url.find(':');
  if (colon == std::string::npos) return false;
  std::string scheme = url.substr(0, colon);
  for (char& c : scheme) if (c >= 'A' && c <= 'Z') c += 'a' - 'A';
  if (scheme == "about") return url.substr(colon + 1) == "blank";
  return (scheme == "http" || scheme == "https" || scheme == "file") &&
      url.compare(colon + 1, 2, "//") == 0;
}
bool runtimeCpuOnly(const std::string& root, bool& cpu) {
  cpu=false;
  int fd=open((root+"/runtime-capabilities").c_str(),O_RDONLY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);
  if(fd<0) return errno==ENOENT;  // Existing private development runtimes.
  struct stat st;char bytes[64];
  bool ok=!fstat(fd,&st) && S_ISREG(st.st_mode) && !(st.st_mode&0022) && st.st_size>0 && st.st_size<64;
  ssize_t size=ok?read(fd,bytes,sizeof(bytes)):-1;
  close(fd);
  if(!ok || size!=st.st_size) return false;
  const std::string value(bytes,static_cast<size_t>(size));
  cpu=value=="cpu-clean\n";
  return cpu || value=="gpu-private\n";
}
bool runtimeMarker(const std::string& root, const char* name, const std::string& expected, bool& enabled) {
  enabled=false;
  char bytes[64];
  if (expected.empty() || expected.size() > sizeof(bytes)) return false;
  int fd=open((root+"/"+name).c_str(),O_RDONLY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);
  if(fd<0) return errno==ENOENT;
  struct stat st;
  bool ok=!fstat(fd,&st) && S_ISREG(st.st_mode) && !(st.st_mode&0022) && st.st_size==static_cast<off_t>(expected.size());
  ssize_t size=ok?read(fd,bytes,sizeof(bytes)):-1;
  close(fd);
  enabled=ok && size==static_cast<ssize_t>(expected.size()) && std::string(bytes,static_cast<size_t>(size))==expected;
  return enabled;
}
bool runtimePreferences(const std::string& path, std::string& mode, bool& guest, bool& prefer60) {
  guest=false;
  prefer60=true;
  if (path.empty()) return true;
  struct stat st;
  if (lstat(path.c_str(), &st)) return errno == ENOENT;
  if (!S_ISREG(st.st_mode)) return false;
  sqlite3* database = nullptr;
  int code = sqlite3_open_v2(path.c_str(), &database, SQLITE_OPEN_READONLY | SQLITE_OPEN_NOFOLLOW, nullptr);
  sqlite3_stmt* statement = nullptr;
  if (code == SQLITE_OK) sqlite3_busy_timeout(database, 2000);
  if (code == SQLITE_OK) code = sqlite3_exec(database, "PRAGMA locking_mode=NORMAL", nullptr, nullptr, nullptr);
  if (code == SQLITE_OK) code = sqlite3_prepare_v2(database, "PRAGMA user_version", -1, &statement, nullptr);
  if (code == SQLITE_OK) {
    const int row = sqlite3_step(statement);
    code = row == SQLITE_ROW ? (sqlite3_column_int(statement, 0) == 1 ? SQLITE_OK : SQLITE_SCHEMA) :
        row == SQLITE_DONE ? SQLITE_SCHEMA : row;
  }
  if (statement) { sqlite3_finalize(statement); statement = nullptr; }
  if (code == SQLITE_OK) code = sqlite3_prepare_v2(database,
      "SELECT key,value FROM meta WHERE key IN ('gpu_acceleration','session_profile_mode','prefer_60hz')", -1, &statement, nullptr);
  if (code == SQLITE_OK) {
    while((code=sqlite3_step(statement))==SQLITE_ROW) {
      if(sqlite3_column_type(statement,1)!=SQLITE_TEXT){code=SQLITE_MISMATCH;break;}
      const auto* key=sqlite3_column_text(statement,0);
      const auto* text=sqlite3_column_text(statement,1);
      if(!key || !text){code=SQLITE_MISMATCH;break;}
      const std::string value(reinterpret_cast<const char*>(text),sqlite3_column_bytes(statement,1));
      if(!std::strcmp(reinterpret_cast<const char*>(key),"gpu_acceleration")) {
        if(value!="0" && value!="1"){code=SQLITE_MISMATCH;break;}
        mode=value=="0"?"off":"auto";
      } else if(!std::strcmp(reinterpret_cast<const char*>(key),"prefer_60hz")) {
        // Unlike startup-critical Profile state, a bad preference must not stop launch.
        prefer60=value!="0";
      } else {
        if(value!="guest" && value!="persistent"){code=SQLITE_MISMATCH;break;}
        guest=value=="guest";
      }
    }
  }
  if (statement) sqlite3_finalize(statement);
  if (database) sqlite3_close(database);
  return code == SQLITE_DONE;
}
Environment inherited() {
  Environment result;
  for (char** entry = environ; entry && *entry; ++entry) {
    const std::string line(*entry);
    auto separator = line.find('=');
    if (separator != std::string::npos) result[line.substr(0, separator)] = line.substr(separator + 1);
  }
  for (const char* key : {"LD_PRELOAD", "LD_AUDIT", "GBM_BACKEND",
       "GALLIUM_DRIVER", "MESA_LOADER_DRIVER_OVERRIDE", "LIBGL_ALWAYS_SOFTWARE", "GBM_ALWAYS_SOFTWARE",
       "CHROMIUM_VISIBILITY_COPY_ROOT", "CHROMIUM_VISIBILITY_READER_ROOT", "CHROMIUM_RGA_OUTPUT_ROOT"}) result.erase(key);
  return result;
}
struct Child {
  pid_t pid = -1;
  int code = -1;
  int waitStatus = -1;
  int waitError = 0;
  bool exited() {
    if (pid <= 1 || code >= 0) return true;
    siginfo_t info = {};
    int result;
    do { result = waitid(P_PID, pid, &info, WEXITED | WNOHANG | WNOWAIT); } while (result < 0 && errno == EINTR);
    waitError = result < 0 ? errno : 0;
    if (result != 0) {
      // No waitable child is not an observed exit status.
      return waitError == ECHILD;
    }
    if (info.si_pid) code = info.si_code == CLD_EXITED ? info.si_status : 128 + info.si_status;
    return code >= 0;
  }
};
bool spawn(Child& child, const std::string& executable, std::vector<std::string> args,
    const Environment& values, int input = -1, int control = -1) {
  args.insert(args.begin(), executable);
  std::vector<char*> argv;
  for (auto& arg : args) argv.push_back(&arg[0]);
  argv.push_back(nullptr);
  std::vector<std::string> entries;
  for (const auto& item : values) entries.push_back(item.first + "=" + item.second);
  std::vector<char*> envp;
  for (auto& item : entries) envp.push_back(&item[0]);
  envp.push_back(nullptr);
  posix_spawnattr_t attributes;
  posix_spawn_file_actions_t actions;
  int result = posix_spawnattr_init(&attributes);
  if (result) return false;
  result = posix_spawn_file_actions_init(&actions);
  if (result) { posix_spawnattr_destroy(&attributes); return false; }
  sigset_t empty, defaults;
  sigemptyset(&empty); sigemptyset(&defaults);
  // Preserve the log producer's ignored SIGPIPE across owned execs. EPIPE is
  // an output failure, not authority to kill a renderer or lose GPU cleanup.
  for (int signal : {SIGTERM, SIGINT, SIGHUP, SIGCHLD}) sigaddset(&defaults, signal);
  if (!result) result = posix_spawnattr_setsigmask(&attributes, &empty);
  if (!result) result = posix_spawnattr_setsigdefault(&attributes, &defaults);
  if (!result) result = posix_spawnattr_setpgroup(&attributes, 0);
  if (!result) result = posix_spawnattr_setflags(&attributes, POSIX_SPAWN_SETPGROUP | POSIX_SPAWN_SETSIGMASK | POSIX_SPAWN_SETSIGDEF);
  if (!result && input >= 0) result = posix_spawn_file_actions_adddup2(&actions, input, STDIN_FILENO);
  if (!result && input < 0) result = posix_spawn_file_actions_addopen(&actions, STDIN_FILENO, "/dev/null", O_RDONLY, 0);
  if (!result && control >= 0) result = posix_spawn_file_actions_adddup2(&actions, control, pen::kControlDescriptor);
  if (!result) result = posix_spawn(&child.pid, executable.c_str(), &actions, &attributes, argv.data(), envp.data());
  posix_spawn_file_actions_destroy(&actions); posix_spawnattr_destroy(&attributes);
  if (result) { errno = result; std::perror("Pen spawn"); return false; }
  child.code = -1;
  child.waitStatus = -1;
  child.waitError = 0;
  return true;
}
struct GroupObservation {
  pid_t pid = -1;
  const char* stage = "none";
  int error = 0;
  ssize_t count = -1;
};
void reportGroupFailure(pid_t group, const GroupObservation& observation) {
  std::fprintf(stderr, "Pen process group blocked: group=%ld pid=%ld stage=%s errno=%d count=%ld\n",
      static_cast<long>(group), static_cast<long>(observation.pid), observation.stage,
      observation.error, static_cast<long>(observation.count));
}
bool groupBusy(pid_t group, GroupObservation* observation = nullptr) {
  GroupObservation failure;
  bool busy = false;
  auto blocked = [&](pid_t pid, const char* stage, int error, ssize_t count = -1) {
    if (!busy) failure = {pid, stage, error, count};
    busy = true;
  };
  if (group <= 1) {
    if (observation) *observation = {-1, "group", EINVAL, -1};
    return true;
  }
  DIR* directory = opendir("/proc");
  if (!directory) {
    if (observation) *observation = {-1, "opendir", errno, -1};
    return true;
  }
  for (;;) {
    errno=0;dirent* entry=readdir(directory);
    if(!entry) {if(errno)blocked(-1, "readdir", errno);break;}
    char* end = nullptr;
    errno = 0;
    long pid = std::strtol(entry->d_name, &end, 10);
    if (!end || *end || pid <= 1) continue;
    if (errno == ERANGE || pid > INT_MAX) {blocked(-1, "pid", ERANGE);break;}
    pid_t membership;
    do {membership = getpgid(static_cast<pid_t>(pid));} while (membership < 0 && errno == EINTR);
    if (membership < 0) {
      if (errno == ESRCH) continue;
      blocked(static_cast<pid_t>(pid), "getpgid", errno);break;
    }
    // Do not open proc-stat for a task already proved outside the owned group.
    // Kernel threads can legitimately have PGID 0; that is not a failed query.
    if (membership != group) continue;
    int fd = open((std::string("/proc/") + entry->d_name + "/stat").c_str(), O_RDONLY | O_CLOEXEC);
    if(fd<0) {
      if(errno==ENOENT || errno==ESRCH)continue;
      blocked(static_cast<pid_t>(pid), "open", errno);break;
    }
    char text[4096];
    ssize_t count;
    do {count=read(fd,text,sizeof(text)-1);}while(count<0 && errno==EINTR);
    const int readError = count < 0 ? errno : 0;
    const bool closed=close(fd)==0;
    if (!closed) {blocked(static_cast<pid_t>(pid), "close", errno, count);break;}
    if (count < 0 && readError == ESRCH) continue;
    if (count < 1 || count>=static_cast<ssize_t>(sizeof(text)-1)) {
      blocked(static_cast<pid_t>(pid), "read", count < 0 ? readError : (count ? EOVERFLOW : EIO), count);break;
    }
    text[count] = 0;
    char* command = std::strrchr(text, ')');
    char state = 0; long parent = 0, pgid = 0;
    if (!command || std::sscanf(command + 1, " %c %ld %ld", &state, &parent, &pgid) != 3 || pgid <= 0 || pgid > INT_MAX) {
      blocked(static_cast<pid_t>(pid), "parse", EINVAL, count);break;
    }
    if (pgid == group && state != 'Z' && state != 'X') {blocked(static_cast<pid_t>(pid), "member", 0, count);break;}
  }
  if(closedir(directory))blocked(-1, "closedir", errno);
  if (observation) *observation = failure;
  return busy;
}
bool finish(Child& child) {
  if (child.pid <= 1) return true;
  // Keep the leader waitable until its entire group is gone. Its PID cannot
  // be reused while group cleanup is making ownership-sensitive decisions.
  kill(-child.pid, SIGTERM);
  GroupObservation observation;
  auto deadline = Clock::now() + std::chrono::seconds(5);
  bool busy = groupBusy(child.pid, &observation);
  while (busy && Clock::now() < deadline) {
    std::this_thread::sleep_for(std::chrono::milliseconds(25));
    busy = groupBusy(child.pid, &observation);
  }
  if (busy) {
    kill(-child.pid, SIGKILL);
    deadline = Clock::now() + std::chrono::seconds(2);
    while (busy && Clock::now() < deadline) {
      std::this_thread::sleep_for(std::chrono::milliseconds(25));
      busy = groupBusy(child.pid, &observation);
    }
  }
  // Once a complete scan proves the pinned group empty, do not replace that
  // proof with redundant scans which can introduce unrelated observation errors.
  if (busy) {reportGroupFailure(child.pid, observation);return false;}
  int status = 0;
  const pid_t group = child.pid;
  pid_t reaped;
  do { reaped = waitpid(group, &status, 0); } while (reaped < 0 && errno == EINTR);
  child.waitError = reaped < 0 ? errno : 0;
  if (reaped != group) return false;
  // Capture the leader before descendant reaping can overwrite status.
  child.waitStatus = status;
  child.code = WIFEXITED(status) ? WEXITSTATUS(status) : 128 + WTERMSIG(status);
  child.pid = -1;
  // Subreaper-owned exited descendants are also reaped; no live child is
  // killed based on a recycled numeric PID.
  while (waitpid(-group, &status, WNOHANG) > 0) {}
  return true;
}
bool finishConsumer(Child& child, const char* name, const std::string& session, unsigned generation) {
  const pid_t leader = child.pid;
  const bool gone = finish(child);
  std::fprintf(stderr, "Pen consumer finished: session=%s generation=%u consumer=%s pid=%ld gone=%d code=%d wait_status=%d wait_errno=%d\n",
      session.c_str(), generation, name, static_cast<long>(leader), gone, child.code, child.waitStatus, child.waitError);
  return gone;
}
std::string gpuOwnerAck(const std::string& session, unsigned generation, pid_t pid, const std::string& value) {
  return session + "\n" + std::to_string(generation) + "\n" + std::to_string(pid) + "\n" + value;
}
bool finishGpuOwner(Child& child, int& control, const std::string& var,
    const std::string& session, unsigned generation, bool consumersGone) {
  const char* command = consumersGone ? "stop\n" : "retain\n";
  std::fprintf(stderr, "Pen GPU owner command: session=%s generation=%u pid=%ld owner=native consumers_gone=%d action=%s",
      session.c_str(), generation, static_cast<long>(child.pid), consumersGone, command);
  ssize_t size;
  do { size = write(control, command, std::strlen(command)); } while (size < 0 && errno == EINTR);
  if (size != static_cast<ssize_t>(std::strlen(command))) fail("Native GPU owner control closed; awaiting its actual exit");
  close(control); control = -1;
  // Module init/exit can be uninterruptible. Neither an observation deadline
  // nor host stop authorizes killing this owner or starting another generation.
  auto diagnostic = Clock::now() + std::chrono::seconds(8);
  while (!child.exited() || groupBusy(child.pid)) {
    if (Clock::now() >= diagnostic) {
      std::fprintf(stderr, "Pen GPU ownership pending: session=%s generation=%u pid=%ld action=%s",
          session.c_str(), generation, static_cast<long>(child.pid), command);
      diagnostic = Clock::now() + std::chrono::seconds(30);
    }
    std::this_thread::sleep_for(std::chrono::milliseconds(25));
  }
  const bool released = consumersGone && child.code == 0 &&
      readPrivate(var, "gpu-owner-exit") == gpuOwnerAck(session, generation, child.pid, "released");
  int status = 0; pid_t reaped;
  do { reaped = waitpid(child.pid, &status, 0); } while (reaped < 0 && errno == EINTR);
  const pid_t group = child.pid;
  child.pid = -1;
  while (waitpid(-group, &status, WNOHANG) > 0) {}
  if (!released || reaped != group) fail("Native GPU release unproven; retaining journal and refusing restart");
  return released && reaped == group;
}
bool socketReady(const std::string& path) { struct stat st; return !lstat(path.c_str(), &st) && S_ISSOCK(st.st_mode); }
std::string requestBrowserStop(Child& browser,int control,const std::string& session,unsigned generation) {
  if(browser.exited()) return "already_exited";
  if(control<0) return "channel_error";
  const auto message=pen::StopMessage(session,generation);
  ssize_t count;
  do { count=write(control,message.data(),message.size()); } while(count<0 && errno==EINTR);
  if(count!=static_cast<ssize_t>(message.size())) { fail("graceful stop channel failed");return "channel_error"; }
  const auto deadline=Clock::now()+std::chrono::seconds(3);
  while(!browser.exited() && Clock::now()<deadline) std::this_thread::sleep_for(std::chrono::milliseconds(10));
  fail(browser.exited() ? "graceful browser exit completed" : "graceful stop timed out; escalating owned termination");
  return !browser.exited() ? "timeout" : browser.code==0 || (browser.code>=72 && browser.code<=75) ? "orderly" : "exited_with_error";
}
#ifdef PEN_BROWSER_PM_DIAGNOSTIC
struct BrowserPmRequest { std::string session,generation,operation,mode; };
bool parseBrowserPmFields(const std::string& raw,std::map<std::string,std::string>& fields,size_t maximum) {
  if(raw.empty() || raw.size()>maximum || raw.back()!='\n' || raw.find_first_of("\r\0",0,2)!=std::string::npos)return false;
  fields.clear();std::istringstream lines(raw);std::string line;
  while(std::getline(lines,line)) {
    const auto at=line.find('=');
    if(at==std::string::npos || !fields.emplace(line.substr(0,at),line.substr(at+1)).second)return false;
  }
  return true;
}
bool parseBrowserPmRequest(const std::string& raw,BrowserPmRequest& request) {
  std::map<std::string,std::string> fields;
  if(!parseBrowserPmFields(raw,fields,512))return false;
  if(fields.size()!=5 || fields["version"]!="1" || !pen::diagnostic::BrowserHex(fields["session"],32) ||
      !pen::diagnostic::BrowserNumber(fields["generation"],UINT_MAX) ||
      !pen::diagnostic::BrowserHex(fields["operation"],32) ||
      (fields["mode"]!="devices" && fields["mode"]!="deep"))return false;
  request={fields["session"],fields["generation"],fields["operation"],fields["mode"]};return true;
}
class BrowserPmChild {
 public:
  BrowserPmChild(std::string root,std::string work,std::string session,unsigned generation)
      :root_(std::move(root)),work_(std::move(work)),session_(std::move(session)),generation_(generation) {}
  ~BrowserPmChild() {if(control_>=0)close(control_);if(operationDirectory_>=0)close(operationDirectory_);}
  BrowserPmChild(const BrowserPmChild&)=delete;
  BrowserPmChild& operator=(const BrowserPmChild&)=delete;
  bool Poll(Child& owner,const Environment& environment) {
    if(used_) {
      if(joined_)return !failed_ && actor_.code==0;
      if(actor_.pid>1 && actor_.exited()) {
        if(actor_.waitError)return Reject("actor-wait");
        // Collect a completed transaction while its browser is still alive.
        // Home/teardown must not be needed to prove PM/probe return.
        Join();
        return actor_.code==0 && !failed_;
      }
      ObserveControl();
      return !failed_;
    }
    struct stat st{};
    if(lstat((work_+"/browser-pm.request").c_str(),&st))return errno==ENOENT || Reject("request-stat");
    BrowserPmRequest request;
    if(!parseBrowserPmRequest(readPrivate(work_,"browser-pm.request"),request)) {used_=true;return Reject("request-invalid");}
    if(request.session!=session_ || request.generation!=std::to_string(generation_))return true;
    used_=true;operation_=request.operation;mode_=request.mode;
    operationPath_=work_+"/pm-"+operation_;
    std::map<std::string,std::string> journal;pen::ProcessStamp stamp;
    if(owner.pid<=1 || owner.exited() || !pen::ReadProcessStamp(owner.pid,stamp) || stamp.parent!=static_cast<uint32_t>(getpid()) ||
        pen::diagnostic::BrowserExecutable(std::to_string(owner.pid))!=root_+"/libexec/pen-gpu-owner" ||
        !pen::diagnostic::BrowserJournal(readPrivate(work_,"gpu-owner-state"),journal) ||
        journal["version"]!="1" || journal["session"]!=session_ || journal["generation"]!=std::to_string(generation_) ||
        journal["pid"]!=std::to_string(owner.pid) || journal["birth"]!=std::to_string(stamp.birth) ||
        journal["phase"]!="ready" || journal["borrowed"]!="0" || journal["uncertain"]!="0" || journal["operation"]!="-1" ||
        readPrivate(work_,"gpu-owner-ready")!=gpuOwnerAck(session_,generation_,owner.pid,"gpu"))return Reject("owner-unready");
    std::vector<std::string> module;std::istringstream parts(journal["module2"]);std::string part;
    while(std::getline(parts,part,':'))module.push_back(part);
    if(module.size()!=4 || module[0]!=pen::gpu::kModules[2].sha || module[3]!=pen::gpu::kModules[2].note)return Reject("owner-module");
    std::vector<std::string> args={"--browser-operation","--runtime-root",root_,"--browser-work",work_,
      "--operation-dir",operationPath_,"--session",session_,"--generation",std::to_string(generation_),
      "--owner-pid",journal["pid"],"--owner-birth",journal["birth"],"--boot",journal["boot"],
      "--trial",journal["trial"],"--module-inode",module[2],"--pm-mode",mode_};
    auto check=args;check.insert(check.begin(),root_+"/libexec/pm-device-test");std::vector<char*> words;
    for(auto& word:check)words.push_back(word.data());
    pen::diagnostic::BrowserOptions options;
    if(!pen::diagnostic::ParseBrowserOptions(static_cast<int>(words.size()),words.data(),options))return Reject("owner-parameters");
    if(!spawn(actor_,root_+"/libexec/pm-device-test",args,environment))return Reject("spawn");
    actorPid_=actor_.pid;
    if(pen::ReadProcessStamp(actor_.pid,stamp))actorBirth_=std::to_string(stamp.birth);
    if(actorBirth_.empty()) {
      // A direct child can already be a zombie before its first live stamp.
      // Zero never authorizes Go/cancel; the actual wait can still prove its
      // terminal return without losing the spawned PID/operation identity.
      actorBirth_="0";Publish("spawned");return Reject("actor-identity");
    }
    return Publish("spawned");
  }
  bool Join() {
    if(actor_.pid<=1)return true;
    bool cancelled=false;auto report=Clock::now()+std::chrono::seconds(8);
    for(;;) {
      siginfo_t info{};int observed;
      do {observed=waitid(P_PID,actor_.pid,&info,WEXITED|WNOHANG|WNOWAIT);}while(observed<0 && errno==EINTR);
      // A lost observation is not a returned kernel operation. Keep this
      // generation and consumers alive; never kill or reuse an uncertain PID.
      if(observed<0) {
        if(!waitUnproven_) {waitUnproven_=true;Reject("wait-unproven");}
      } else if(info.si_pid==actor_.pid && !groupBusy(actor_.pid)) {
        int status=0;pid_t returned;
        do {returned=waitpid(actor_.pid,&status,0);}while(returned<0 && errno==EINTR);
        if(returned==actor_.pid) {
          const pid_t group=actor_.pid;
          actor_.waitStatus=status;actor_.code=WIFEXITED(status)?WEXITSTATUS(status):128+WTERMSIG(status);
          actor_.pid=-1;
          while(waitpid(-group,&status,WNOHANG)>0) {}
          joined_=true;return Publish("joined");
        }
        if(!waitUnproven_) {waitUnproven_=true;Reject("reap-unproven");}
      }
      if(!cancelled) {
        ObserveControl();
        if(control_>=0 && OwnedActor()) {
          ssize_t count;do {count=write(control_,"cancel\n",7);}while(count<0 && errno==EINTR);
          cancelled=count==7;
        }
      }
      if(Clock::now()>=report) {
        std::fprintf(stderr,"Pen PM child pending: session=%s generation=%u actor=%ld operation=%s\n",
            session_.c_str(),generation_,static_cast<long>(actor_.pid),operation_.c_str());
        report=Clock::now()+std::chrono::seconds(30);
      }
      std::this_thread::sleep_for(std::chrono::milliseconds(25));
    }
  }
 private:
  bool OwnedActor() const {
    pen::ProcessStamp actor;
    return actor_.pid>1 && pen::ReadProcessStamp(actor_.pid,actor) &&
      std::to_string(actor.birth)==actorBirth_ && actor.parent==static_cast<uint32_t>(getpid()) &&
      actor.group==static_cast<uint32_t>(actor_.pid) &&
      pen::diagnostic::BrowserExecutable(std::to_string(actor_.pid))==root_+"/libexec/pm-device-test";
  }
  void ObserveControl() {
    if(control_>=0 || !OwnedActor())return;
    int directory=open(operationPath_.c_str(),O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
    if(directory<0)return;
    std::map<std::string,std::string> fields;
    const bool valid=pen::diagnostic::BrowserSameDirectory(directory,operationPath_,true) &&
      parseBrowserPmFields(pen::diagnostic::BrowserPrivateRead(directory,"pm-device-test-ready"),fields,4096) &&
      fields["session"]==session_ && fields["generation"]==std::to_string(generation_) &&
      fields["operation_dir"]==operationPath_ && fields["actor_pid"]==std::to_string(actor_.pid) &&
      fields["actor_birth"]==actorBirth_ && fields["supervisor_pid"]==std::to_string(getpid()) && fields["phase"]=="ready";
    if(!valid) {close(directory);return;}
    int control=openat(directory,"pm-device-control",O_WRONLY|O_NONBLOCK|O_NOFOLLOW|O_CLOEXEC);struct stat st{};
    if(control<0 || fstat(control,&st) || !S_ISFIFO(st.st_mode) || st.st_nlink!=1 ||
        st.st_uid!=geteuid() || (st.st_mode&0777)!=0600 ||
        fields["control_device"]!=std::to_string(st.st_dev) || fields["control_inode"]!=std::to_string(st.st_ino)) {
      if(control>=0)close(control);
      close(directory);return;
    }
    operationDirectory_=directory;control_=control;
  }
  bool Publish(const std::string& phase) {
    std::fprintf(stderr,"Pen PM child: session=%s generation=%u operation=%s mode=%s actor=%ld birth=%s phase=%s code=%d joined=%d wait_unproven=%d\n",
        session_.c_str(),generation_,operation_.c_str(),mode_.c_str(),static_cast<long>(actorPid_),
        actorBirth_.c_str(),phase.c_str(),actor_.code,joined_,waitUnproven_);
    // Logging is diagnostic, never the authority for resource return. Only
    // the actual wait status and empty child group authorize cleanup.
    return true;
  }
  bool Reject(const char* reason) {
    failed_=true;std::fprintf(stderr,"Pen PM diagnostic rejected: session=%s generation=%u reason=%s\n",session_.c_str(),generation_,reason);
    Publish(std::string("failed-")+reason);return false;
  }
  std::string root_,work_,session_,operation_,operationPath_,mode_,actorBirth_;
  unsigned generation_;Child actor_;pid_t actorPid_=-1;bool used_=false,failed_=false,joined_=false,waitUnproven_=false;
  int operationDirectory_=-1,control_=-1;
};
#endif
bool clearIpcDirectory(const std::string& path, int fd) {
  if (fd < 0) return true;
  struct stat owned, current;
  if (fstat(fd, &owned) || lstat(path.c_str(), &current) || owned.st_dev != current.st_dev || owned.st_ino != current.st_ino) return false;
  for (const char* name : {"capture.sock", "pen-chromium", "pen-chromium.lock"}) {
    struct stat entry;
    if (!fstatat(fd, name, &entry, AT_SYMLINK_NOFOLLOW)) {
      if (entry.st_uid != geteuid() || (!S_ISREG(entry.st_mode) && !S_ISSOCK(entry.st_mode)) || unlinkat(fd, name, 0)) return false;
    } else if (errno != ENOENT) return false;
  }
  for (const char* name : {"browser-ready", "prefer-60hz", "display-rate-millihz", "navigation-dpi", "plane-release", "display-capability", "keyboard-input-region",
       "orientation-state.v1", "orientation-request.v1", "orientation-ui-ready.v1", "orientation-keyboard.v1",
       "web-sensor-demand.v1", "web-sensor-sample.v1"}) {
    struct stat receipt;
    if (!fstatat(fd, name, &receipt, AT_SYMLINK_NOFOLLOW)) {
      if (!S_ISREG(receipt.st_mode) || receipt.st_uid != geteuid() ||
          (receipt.st_mode & 0777) != 0600 || unlinkat(fd, name, 0)) return false;
    } else if (errno != ENOENT) return false;
  }
  // A killed sampler/service may leave its unfinished atomic write. Only the
  // two fixed sensor records with a decimal writer PID belong to this path.
  int inspection=openat(fd,".",O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
  DIR* temporary=inspection<0?nullptr:fdopendir(inspection);
  if(!temporary){if(inspection>=0)close(inspection);return false;}
  for(;;) {
    errno=0;dirent* entry=readdir(temporary);
    if(!entry){const bool ok=errno==0;closedir(temporary);if(!ok)return false;break;}
    const std::string name(entry->d_name);
    bool recognized=false;
    for(const char* prefix:{".web-sensor-demand.v1.",".web-sensor-sample.v1."}) {
      const size_t length=std::strlen(prefix);
      if(name.compare(0,length,prefix) || name.size()<=length+4 || name.compare(name.size()-4,4,".tmp"))continue;
      const auto pid=name.substr(length,name.size()-length-4);
      recognized=pid.size()<=10 && pid.front()!='0' && pid.find_first_not_of("0123456789")==std::string::npos;
      if(recognized)break;
    }
    if(!recognized)continue;
    struct stat receipt;
    if(fstatat(fd,name.c_str(),&receipt,AT_SYMLINK_NOFOLLOW) || !S_ISREG(receipt.st_mode) ||
       receipt.st_uid!=geteuid() || receipt.st_nlink!=1 || (receipt.st_mode&0777)!=0600 || unlinkat(fd,name.c_str(),0)) {
      closedir(temporary);return false;
    }
  }
  // libpulse can create an empty private runtime directory before the ALSA
  // backend is selected. Never recurse into it or follow a substituted link.
  struct stat pulse;
  if (!fstatat(fd, "pulse", &pulse, AT_SYMLINK_NOFOLLOW)) {
    if (!S_ISDIR(pulse.st_mode) || pulse.st_uid != geteuid() || (pulse.st_mode & 0777) != 0700
        || unlinkat(fd, "pulse", AT_REMOVEDIR)) return false;
  } else if (errno != ENOENT) return false;
  return rmdir(path.c_str()) == 0;
}
} // namespace

int main(int argc, char** argv) {
  umask(0077);
  const std::string var = env("CHROMIUM_VAR_DIR");
  const std::string session = env("CHROMIUM_SESSION_ID");
  if (var.empty() || var[0] != '/' || !directory(var) || session.size() != 32
      || session.find_first_not_of("0123456789abcdef") != std::string::npos
      || readPrivate(var, "browser-session") != session) {
    fail("invalid session identity; no safe exit receipt destination"); return 2;
  }
  int lock = open((var + "/session.lock").c_str(), O_RDWR | O_CREAT | O_NOFOLLOW | O_CLOEXEC, 0600);
  struct stat lockStat;
  if (lock < 0 || fstat(lock, &lockStat) || !S_ISREG(lockStat.st_mode) || lockStat.st_uid != geteuid()
      || (lockStat.st_mode & 0777) != 0600 || flock(lock, LOCK_EX | LOCK_NB)) {
    if (lock >= 0) close(lock);
    fail("session lock unavailable; refusing to overwrite owner receipt"); return 2;
  }
  StartupReceipt startup{var, session, lock};
  if (argc != 2) return 2;
  struct utsname system;
  if (uname(&system)) return 2;
#ifndef PEN_SUPERVISOR_HOST_TEST
  if (std::strcmp(system.machine, "aarch64")) return 2;
#endif
  const auto hardware=pen::hardware::probe();
  std::fprintf(stderr,"Pen hardware identity: family=%s soc=%s source=%s proc=%s sysfs=%s\n",
      hardware.identity.name(),hardware.identity.soc.empty()?"unknown":hardware.identity.soc.c_str(),
      hardware.source,hardware.proc.compatible.status,hardware.sysfs.compatible.status);
  if (env("CHROMIUM_DIAGNOSTIC_NO_SANDBOX") != "1" || env("CHROMIUM_OUTPUT_MODE") != "cooperative"
      || env("CHROMIUM_PAUSE_MINIAPP", "0") != "0" || env("CHROMIUM_PEN_GPU_LIBRARY_SCOPE") != "scoped") {
    fail("development-only cooperative/scoped launch required"); return 2;
  }
  char executable[4096]; ssize_t length = readlink("/proc/self/exe", executable, sizeof(executable) - 1);
  if (length < 1) return 2;
  executable[length] = 0;
  const std::string path(executable);
  const std::string root = path.substr(0, path.rfind('/'));
  startup.phase = "runtime_capabilities";
  bool cpuOnly=false;
  if(!runtimeCpuOnly(root,cpuOnly)) {fail("invalid runtime capability file");return 2;}
  bool nativeGpuOwner=false;
  bool sessionSwapEnabled=false;
  if (!runtimeMarker(root,"session-swap-policy","private-1g-v1\n",sessionSwapEnabled)) {
    fail("invalid session swap capability");return 2;
  }
  if (!runtimeMarker(root, "gpu-owner-protocol", "native-v1\n", nativeGpuOwner) || (nativeGpuOwner && cpuOnly)) {
    fail("invalid native GPU owner capability"); return 2;
  }
  const std::string gpuOwnerPath = root + "/libexec/pen-gpu-owner";
  if (nativeGpuOwner) {
    // Restore only this declared helper's execute bit after HaasUI extraction.
    int fd = open(gpuOwnerPath.c_str(), O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC);
    struct stat st;
    const bool valid = fd >= 0 && !fstat(fd, &st) && S_ISREG(st.st_mode) && !(st.st_mode & 0022)
        && (!st.st_uid || st.st_uid == geteuid()) && ((st.st_mode & 0111) || !fchmod(fd, 0755));
    if (fd >= 0) close(fd);
    if (!valid) { fail("unsafe or missing native GPU owner executable"); return 2; }
  } else {
    struct stat st;
    if (!lstat(gpuOwnerPath.c_str(), &st) || errno != ENOENT) {
      fail("unmarked native GPU owner executable"); return 2;
    }
  }
  bool browserPmDiagnostic=false;
  if(!runtimeMarker(root,"browser-pm-protocol","pm-child-v1\n",browserPmDiagnostic)) {
    fail("invalid browser PM capability");return 2;
  }
#ifndef PEN_BROWSER_PM_DIAGNOSTIC
  if(browserPmDiagnostic) {fail("browser PM was not compiled in this supervisor");return 2;}
#endif
  const std::string pmActorPath=root+"/libexec/pm-device-test";
  if(browserPmDiagnostic) {
#ifdef PEN_BROWSER_PM_DIAGNOSTIC
    if(cpuOnly || !nativeGpuOwner || pen::diagnostic::BrowserRead(root+"/gpu-kernel-policy")!=
        std::string(pen::gpu::kKernelPolicy)+"\n") {fail("browser PM needs normal owned GPU policy");return 2;}
#endif
    int fd=open(pmActorPath.c_str(),O_RDONLY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);struct stat st{};
    const bool valid=fd>=0 && !fstat(fd,&st) && S_ISREG(st.st_mode) && !(st.st_mode&0022) &&
      (!st.st_uid || st.st_uid==geteuid()) && ((st.st_mode&0111) || !fchmod(fd,0755));
    if(fd>=0)close(fd);
    if(!valid) {fail("unsafe or missing browser PM actor");return 2;}
  } else {
    struct stat st{};
    if(!lstat(pmActorPath.c_str(),&st) || errno!=ENOENT) {fail("unmarked browser PM actor");return 2;}
  }
  bool visibilityCopy=false;
  bool rgaOutput=false;
  if(!runtimeMarker(root,"rga-output","rga-copy-v1\n",rgaOutput) || (rgaOutput && cpuOnly)) {
    fail("invalid RGA output capability");return 2;
  }
#ifndef PEN_WAYLAND_SYNC_FILE_EXPERIMENT
  if(rgaOutput){fail("RGA output requires the explicit acquire/release protocol");return 2;}
#endif
  if(!runtimeMarker(root,"visibility-transfer","worker-v1\n",visibilityCopy) || (visibilityCopy && cpuOnly)) {
    fail("invalid visibility transfer capability");return 2;
  }
  bool visibilityReader=false;
  if(!runtimeMarker(root,"visibility-reader","alpha-v2\n",visibilityReader) ||
      (visibilityReader && (cpuOnly || visibilityCopy))) {fail("invalid visibility reader capability");return 2;}
  const std::string readerPath=root+"/libexec/pen-alpha-reader";
  if(visibilityReader){
    // HaasUI drops ZIP execute bits. Restore only the declared fixed helper,
    // by descriptor; never follow a link or alter its bytes/a shared library.
    int fd=open(readerPath.c_str(),O_RDONLY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);struct stat info;
    bool valid=fd>=0 && !fstat(fd,&info) && S_ISREG(info.st_mode) && !(info.st_mode&0022) &&
        (!info.st_uid || info.st_uid==geteuid()) && ((info.st_mode&0111) || !fchmod(fd,0755));
    if(fd>=0)close(fd);
    if(!valid){fail("unsafe or missing visibility reader executable");return 2;}
  }else{
    struct stat info;
    if(!lstat(readerPath.c_str(),&info) || errno!=ENOENT){fail("unmarked visibility reader executable");return 2;}
  }
  bool directMpp=false;
  bool cpuTileRaster=false;
  bool generatedCodeCacheTrial=false;
  bool gpuUploadReclaimTrial=false;
  if(!runtimeMarker(root,"gpu-upload-reclaim-policy",pen::kGpuUploadReclaimMarker,gpuUploadReclaimTrial)) {
    fail("invalid GPU upload reclamation capability");return 2;
  }
  if(!runtimeMarker(root,"generated-code-cache-policy","profile-v1\n",generatedCodeCacheTrial)) {
    fail("invalid generated code-cache capability");return 2;
  }
  if(!runtimeMarker(root,"tile-raster-policy","cpu-tiles-v1\n",cpuTileRaster) || (cpuTileRaster && cpuOnly)) {
    fail("invalid tile raster capability");return 2;
  }
  bool visibilityGpu=false;
  if(!runtimeMarker(root,"visibility-gpu","gpu-v1\n",visibilityGpu) ||
      (visibilityGpu && (cpuOnly || visibilityCopy || visibilityReader))) {fail("invalid GPU visibility capability");return 2;}
  {
    struct stat info;
    const std::string module=root+"/libexec/pen-gpu-reader.so";
    if(visibilityGpu) {
      if(lstat(module.c_str(),&info) || !S_ISREG(info.st_mode) || (info.st_mode&0022) ||
          (info.st_uid && info.st_uid!=geteuid())) {fail("unsafe GPU visibility module");return 2;}
    } else if(!lstat(module.c_str(),&info) || errno!=ENOENT) {fail("unmarked GPU visibility module");return 2;}
  }
  if(!runtimeMarker(root,"mpp-backend","direct\n",directMpp)) {fail("invalid MPP backend capability");return 2;}
  bool mppCpuOutput=false;
  if(!runtimeMarker(root,"mpp-cpu-output","shm\n",mppCpuOutput) || (mppCpuOutput && !directMpp) || (cpuOnly && directMpp && !mppCpuOutput)) {fail("invalid MPP CPU output capability");return 2;}
  bool mppCpuCacheable=false;
  if(!runtimeMarker(root,"mpp-cpu-cacheable","cached\n",mppCpuCacheable) || (mppCpuCacheable && !mppCpuOutput)) {fail("invalid MPP CPU cache capability");return 2;}
  bool mppEncoder=false;
  if(!runtimeMarker(root,"mpp-encoder","h264\n",mppEncoder) || (mppEncoder && !directMpp)) {fail("invalid MPP encoder capability");return 2;}
  if(mppEncoder) {
    struct stat info;
    if(lstat((root+"/lib/libpen_mpp_encoder.so.2").c_str(),&info) || !S_ISREG(info.st_mode) ||
        (info.st_mode&0022) || (info.st_uid && info.st_uid!=geteuid())) {fail("invalid MPP encoder ABI 2 library");return 2;}
    if(!lstat((root+"/lib/libpen_mpp_encoder.so.1").c_str(),&info) || errno!=ENOENT) {fail("mixed MPP encoder ABIs");return 2;}
  }
  bool mppHevc=false;
  if(!runtimeMarker(root,"mpp-hevc","main8\n",mppHevc) || (mppHevc && !directMpp)) {fail("invalid HEVC decoder capability");return 2;}
  bool systemCapture=false;
  if(!runtimeMarker(root,"capture-policy","system-ask-v1\n",systemCapture)) {fail("invalid native capture policy");return 2;}
  const std::string mppMode=env("CHROMIUM_MPP_MODE","auto");
  if(mppMode!="auto" && mppMode!="off") return 2;
  // HaasUI may publish dataDir with repeated separators. Keep its original
  // process/IPC identity, but give the strict native owner a canonical path.
  std::string gpuWorkdir = var;
  if (nativeGpuOwner) {
    char canonical[4096];
    if (!realpath(var.c_str(), canonical)) return 2;
    gpuWorkdir = canonical;
  }
  startup.phase = "display_or_timeout_configuration";
  int width, height, rotation, x, y, timeout;
  if (!number("CHROMIUM_PANEL_WIDTH", 64, 4096, width) || !number("CHROMIUM_PANEL_HEIGHT", 64, 4096, height)
      || !number("CHROMIUM_PANEL_ROTATION", 0, 270, rotation) || rotation % 90
      || !number("CHROMIUM_SCANOUT_X", 0, 4096, x) || !number("CHROMIUM_SCANOUT_Y", 0, 4096, y)
      || !pen::ParseSessionTimeout(getenv("CHROMIUM_TEST_TIMEOUT"), timeout)) return 2;
  if (cpuTileRaster && (env("CHROMIUM_PEN_DIAGNOSTICS") != "1" || timeout < 15)) {
    fail("tile raster trial requires bounded Mali diagnostics");return 2;
  }
  if(browserPmDiagnostic && (env("CHROMIUM_PEN_DIAGNOSTICS")!="1" || timeout<15 || timeout>600 ||
      !env("CHROMIUM_GPU_STARTUP_OVERRIDE").empty())) {
    fail("browser PM needs explicit bounded diagnostics without overrides");return 2;
  }
  int parentDeathSignal = 0;
  const auto webglTimingOption = env("CHROMIUM_PEN_WEBGL_SYNC_TIMING", "0");
  const bool webglSyncTiming = webglTimingOption == "1";
  const auto webglSyncExperiment = env("CHROMIUM_PEN_WEBGL_SYNC_EXPERIMENT");
  if (!pen::WebGLSyncEnvironmentAllowed(webglSyncExperiment,
          getenv("ANGLE_FEATURE_OVERRIDES_ENABLED"), getenv("ANGLE_FEATURE_OVERRIDES_DISABLED"))) {
    fail("Driver-default diagnostics cannot inherit ANGLE overrides"); return 2;
  }
  bool maliExperiment = false;
  bool developmentG29 = false;
  if (!runtimeMarker(root, "mali-driver-profile", pen::gpu::kMaliDevelopmentProfile, developmentG29) ||
      (developmentG29 && (cpuOnly || !nativeGpuOwner))) {
    fail("invalid development Mali profile"); return 2;
  }
  if (!runtimeMarker(root, "mali-driver-experiment", "g29p1-gles-browser-experiment-v1\n", maliExperiment)
      || (developmentG29 && maliExperiment)
      || !maliExperimentSessionAllowed(maliExperiment, env("CHROMIUM_PEN_DIAGNOSTICS") == "1",
          !env("CHROMIUM_CAPTURE_SOCKET").empty(), env("CHROMIUM_INPUT_BRINGUP") == "1", timeout,
          cpuOnly || env("CHROMIUM_GPU_MODE", "auto") != "auto", !env("CHROMIUM_GPU_STARTUP_OVERRIDE").empty(),
          webglSyncExperiment, gpuWorkdir)) {
    fail("Mali experiment requires isolated bounded diagnostics with conservative sync"); return 2;
  }
  bool nativeSystemHeap=false;
  if(!runtimeMarker(root,"gpu-system-heap-owner",pen::gpu::kSystemHeapMarker,nativeSystemHeap)) {
    fail("invalid native system heap capability");return 2;
  }
  if(nativeSystemHeap) {
    bool stockOwner=false;
    if(!runtimeMarker(root,"gpu-kernel-policy","stock-owned-development-v1\n",stockOwner) ||
        !pen::gpu::SystemHeapSessionAllowed(true,nativeGpuOwner,maliExperiment,stockOwner,
            env("CHROMIUM_PEN_DIAGNOSTICS")=="1",timeout,browserPmDiagnostic,developmentG29)) {
      fail("native system heap requires the source-bound g29 stock owner");return 2;
    }
  }
  if (maliExperiment && !nativeSystemHeap) {
    struct stat heap;
    if (lstat("/dev/dma_heap/system", &heap) || !S_ISCHR(heap.st_mode)) {
      fail("Mali experiment requires a separately qualified real system heap"); return 2;
    }
  }
  if (!pen::WebGLSyncExperimentAllowed(webglSyncExperiment, env("CHROMIUM_PEN_DIAGNOSTICS") == "1",
          !env("CHROMIUM_CAPTURE_SOCKET").empty(), env("CHROMIUM_INPUT_BRINGUP") == "1", timeout,
          cpuOnly || env("CHROMIUM_GPU_MODE", "auto") == "off",
          !env("CHROMIUM_GPU_STARTUP_OVERRIDE").empty())) {
    fail("WebGL sync experiment requires bounded diagnostics and an available preset"); return 2;
  }
  if ((webglTimingOption != "0" && webglTimingOption != "1") ||
      !pen::WebGLSyncTimingAllowed(webglSyncTiming, env("CHROMIUM_PEN_DIAGNOSTICS") == "1",
          !env("CHROMIUM_CAPTURE_SOCKET").empty(), env("CHROMIUM_INPUT_BRINGUP") == "1", timeout,
          cpuOnly || env("CHROMIUM_GPU_MODE", "auto") == "off",
          !env("CHROMIUM_GPU_STARTUP_OVERRIDE").empty())) {
    fail("WebGL sync timing requires bounded GPU diagnostics, capture and input"); return 2;
  }
  startup.phase = "parent_death_guard";
  const auto memoryPolicy=env("CHROMIUM_PEN_MEMORY_POLICY","auto");
  bool experimentalGpuProtocol=false;
#if defined(PEN_WAYLAND_SYNC_FILE_EXPERIMENT) || defined(PEN_MONOTONIC_WAYLAND_CLOCK_TRIAL)
  experimentalGpuProtocol=true;
#endif
  if(!pen::GpuUploadReclaimLaunchAllowed(gpuUploadReclaimTrial,env("CHROMIUM_PEN_DIAGNOSTICS")=="1",
      !env("CHROMIUM_CAPTURE_SOCKET").empty(),env("CHROMIUM_INPUT_BRINGUP")=="1",timeout,gpuWorkdir,
      generatedCodeCacheTrial || maliExperiment || cpuTileRaster || webglSyncTiming || browserPmDiagnostic ||
      experimentalGpuProtocol || rgaOutput || visibilityCopy || visibilityReader || visibilityGpu ||
      (!webglSyncExperiment.empty() && webglSyncExperiment!="baseline") ||
      (memoryPolicy!="auto" && memoryPolicy!="baseline"),
      !cpuOnly && env("CHROMIUM_GPU_MODE","auto")=="auto" && env("CHROMIUM_GPU_STARTUP_OVERRIDE").empty())) {
    fail("GPU upload reclamation requires isolated bounded GPU baseline diagnostics");return 2;
  }
  if(!pen::GeneratedCodeCacheLaunchAllowed(generatedCodeCacheTrial,env("CHROMIUM_PEN_DIAGNOSTICS")=="1",
      !env("CHROMIUM_CAPTURE_SOCKET").empty(),env("CHROMIUM_INPUT_BRINGUP")=="1",timeout,gpuWorkdir,
      maliExperiment || cpuTileRaster || webglSyncTiming || browserPmDiagnostic ||
      rgaOutput || visibilityCopy || visibilityReader || visibilityGpu ||
      (!webglSyncExperiment.empty() && webglSyncExperiment!="baseline") ||
      (memoryPolicy!="auto" && memoryPolicy!="baseline"))) {
    fail("generated code-cache trial requires isolated bounded baseline diagnostics");return 2;
  }
  if (!timeout && (prctl(PR_GET_PDEATHSIG, &parentDeathSignal) || parentDeathSignal != SIGTERM)) {
    fail("untimed sessions require the native helper parent-death guard"); return 2;
  }
  bool captureProbe = false;
  startup.phase = "capture_configuration";
  std::string captureAudio;
  std::string captureCamera;
  if (!systemCapture && env("CHROMIUM_PEN_DIAGNOSTICS") == "1" && timeout > 0) {
    captureProbe = readPrivate(var, "capture-consent-probe") == "consent-only\n";
    captureAudio = readPrivate(var, "capture-audio-device");
    if (!captureAudio.empty()) {
      if (captureAudio.back() != '\n') return 2;
      captureAudio.pop_back();
      if (!pen::CaptureAudioDevice(captureAudio) || captureProbe) return 2;
    }
    captureCamera = readPrivate(var, "capture-camera-device");
    if (!captureCamera.empty()) {
      if (captureCamera.back() != '\n') return 2;
      captureCamera.pop_back();
      if (!pen::CaptureCameraDevice(captureCamera) || captureProbe) return 2;
    }
  }
  // The firmware default PCM includes its volume/effects chain. At 48kHz,
  // upstream's 2048-frame request creates an unsupported 85.333ms latency;
  // 960 frames produce an exact 40ms buffer. Zero restores upstream sizing.
  int audioBufferFrames = 960;
  startup.phase = "audio_or_gpu_configuration";
  if (getenv("CHROMIUM_AUDIO_BUFFER_FRAMES") &&
      !number("CHROMIUM_AUDIO_BUFFER_FRAMES", 0, 8192, audioBufferFrames)) return 2;
  const std::string audioMixer=env("CHROMIUM_AUDIO_MIXER","single");
  if (audioMixer!="single" && audioMixer!="upstream") return 2;
  const std::string gpuStartupOverride = env("CHROMIUM_GPU_STARTUP_OVERRIDE");
  if (!gpuStartupOverride.empty() && (env("CHROMIUM_PEN_DIAGNOSTICS") != "1" ||
      (gpuStartupOverride != "off" && gpuStartupOverride != "auto" && gpuStartupOverride != "required"))) return 2;
  const std::string url(argv[1]);
  startup.phase = "launch_url_scheme";
  // Only gate the launch scheme here; the engine's GURL validates the URL.
  if (!launchScheme(url)) return 2;
  startup.phase = "runtime_directories_or_shared_memory";
  for (const char* name : {"home", "cache", "tmp", "xdg"}) if (!directory(var + "/" + name)) return 2;
  struct statfs sharedFs;
  if (statfs("/dev/shm", &sharedFs) ||
      !pen::SharedMemoryTmpfsUsable(sharedFs.f_type, sharedFs.f_bsize, sharedFs.f_bavail,
          !access("/dev/shm", W_OK | X_OK))) {
    fail("shared-memory tmpfs unavailable or below 32MiB; refusing flash-backed frame storage");
    return 2;
  }
  Environment common = inherited();
  const auto parentSocket=env("CHROMIUM_PARENT_SOCKET"),parentRotation=env("CHROMIUM_PARENT_ROTATION");
  common.erase("CHROMIUM_PARENT_SOCKET");common.erase("CHROMIUM_PARENT_ROTATION");
  bool parentTrial=false;
  if(!runtimeMarker(root,"parent-surface-policy","trial-v3\n",parentTrial) || parentTrial!=!parentSocket.empty())return 2;
  if(!parentSocket.empty() && (env("CHROMIUM_PEN_DIAGNOSTICS")!="1" || timeout<15 || timeout>3600 ||
      parentSocket!="/run/pen-parent-"+session+"/display.sock" ||
      (parentRotation!="0" && parentRotation!="90" && parentRotation!="180" && parentRotation!="270")))return 2;
  common["CHROMIUM_RUNTIME_ROOT"] = root;
  std::string displayPreset;
  if(env("CHROMIUM_PEN_DIAGNOSTICS")=="1" && timeout>0)displayPreset=readPrivate(var,"display-preset");
  if(displayPreset.empty())displayPreset="auto";
  if(displayPreset!="auto" && displayPreset!="upper-atomic" && displayPreset!="upper-legacy") {
    fail("Invalid diagnostic display preset");return 2;
  }
  common["CHROMIUM_DISPLAY_PRESET"]=displayPreset;
  const auto drmDevice=env("CHROMIUM_DRM_DEVICE");
  if (!pen_drm_device_valid(drmDevice.c_str())) {
    fail("missing or invalid selected primary DRM device"); return 2;
  }
  std::fprintf(stderr,"Pen display route: device=%s connector=%s\n",
      drmDevice.c_str(),env("CHROMIUM_DRM_CONNECTOR","unspecified").c_str());
  common["LD_LIBRARY_PATH"] = root + "/lib";
  // Neutral GBM/GLVND must not discover firmware drivers. /dev/null is an
  // intentionally non-directory search root, not an empty path/CWD fallback.
  // Scoped Mali uses its explicit libraries, not Mesa's plugin loader.
  for (const char* key : {"GBM_DRIVERS_PATH", "LIBGL_DRIVERS_PATH", "GBM_BACKENDS_PATH",
       "__EGL_VENDOR_LIBRARY_DIRS"}) common[key] = "/dev/null";
  common["__EGL_VENDOR_LIBRARY_FILENAMES"] = "";
  common["HOME"] = var + "/home"; common["XDG_CACHE_HOME"] = var + "/cache";
  common["TMPDIR"] = var + "/tmp";
  common["WAYLAND_DISPLAY"] = "pen-chromium";
  common["FONTCONFIG_FILE"] = root + "/fonts.conf"; common["FONTCONFIG_PATH"] = root;
  common["XKB_CONFIG_ROOT"] = root + "/share/X11/xkb";
  common["SSL_CERT_FILE"] = root + "/etc/ssl/certs/ca-certificates.crt";
  common["ALSA_PLUGIN_DIR"] = "/usr/lib/alsa-lib";
  if((cpuOnly || directMpp) && !directory(var+"/disabled-video-plugins")) return 2;
  common["LIBV4L2_PLUGIN_DIR"] = cpuOnly || directMpp ? var+"/disabled-video-plugins" : root + "/lib/libv4l/plugins";
  common["CHROMIUM_SCANOUT_WIDTH"] = std::to_string(rotation % 180 ? height : width);
  common["CHROMIUM_SCANOUT_HEIGHT"] = std::to_string(rotation % 180 ? width : height);
  common["CHROMIUM_CONTENT_X"] = "0"; common["CHROMIUM_CONTENT_Y"] = "0";
  common["CHROMIUM_PLATFORM_BRINGUP"] = "1";
  common["WESTON_MODULE_MAP"] = "headless-backend.so=" + root + "/modules/pen-backend.so;gl-renderer.so=" + root + "/modules/gl-renderer.so";
  for (const char* module : {"pen-shell.so", "pen-backend.so", "gl-renderer.so"}) {
    if (access((root + "/modules/" + module).c_str(), R_OK)) {
      std::fprintf(stderr, "Pen supervisor: missing bundled Weston module %s\n", module);
      return 2;
    }
  }
  const long pageSize = sysconf(_SC_PAGESIZE);
  bool gpuPageCompatible = !cpuOnly && pageSize > 0;
  if (gpuPageCompatible) {
    for (const char* name : {"libmali.so.1", "libpen-mali-gbm-compat.so", "libEGL.so.1", "libGLESv2.so.2", "libgbm.so.1"}) {
      const int fd = open((root + "/gpu/mali/lib/" + name).c_str(), O_RDONLY | O_CLOEXEC | O_NOFOLLOW);
      const bool compatible = fd >= 0 && pen::elfPageCompatible(fd, pageSize);
      if (fd >= 0) close(fd);
      if (!compatible) {
        std::fprintf(stderr, "Pen GPU admission: page compatibility failed library=%s page_size=%ld\n", name, pageSize);
        gpuPageCompatible = false;
        break;
      }
    }
  }
  std::fprintf(stderr, "Pen native supervisor: security=development-no-sandbox input=%s\n", env("CHROMIUM_INPUT_BRINGUP", "0").c_str());
  std::fprintf(stderr, "Pen native supervisor: alsa_device=default audio_buffer_frames=%d\n", audioBufferFrames);
  std::fprintf(stderr, "Pen native supervisor: audio_mixer=%s\n", audioMixer.c_str());
  std::fprintf(stderr, "Pen native supervisor: shared_memory=tmpfs path=/dev/shm\n");
  std::fprintf(stderr, "Pen native supervisor: driver_search=explicit-scoped firmware_plugins=disabled\n");
  std::fprintf(stderr, "Pen native supervisor: session_timeout_seconds=%d policy=lifetime-v1\n", timeout);
  std::fprintf(stderr,"Pen distribution: variant=%s hardware_video=%s\n",cpuOnly?"cpu-clean":"gpu-private",
      directMpp?"direct-mpp-candidate":cpuOnly?"software-only; official MPP pending":"experimental-private-mpp");
  struct sigaction action = {}; action.sa_handler = stopSignal; sigemptyset(&action.sa_mask);
  for (int signal : {SIGTERM, SIGINT, SIGHUP})
    if (sigaction(signal, &action, nullptr)) return 2;
  struct sigaction childAction = {}; childAction.sa_handler = SIG_DFL; sigemptyset(&childAction.sa_mask);
  if (sigaction(SIGCHLD, &childAction, nullptr)) return 2;
  signal(SIGPIPE, SIG_IGN);
  if (prctl(PR_SET_CHILD_SUBREAPER, 1)) return 2;
  Child compositor, browser, gpu;
  const std::string restoration = env("CHROMIUM_RESUME_SESSION", "0");
  startup.phase = "restore_configuration";
  if (restoration != "0" && restoration != "1") return 2;
  const bool restoreLaunch = restoration == "1";
  int gpuControl = -1, decoder = -1;
  const pen::BrowserSessionLifetime lifetime(timeout, Clock::now());
  pen::memory::NativeSwapOperations swapOperations;
  pen::memory::SessionSwap sessionSwap(var,swapOperations);
  if(sessionSwapEnabled)sessionSwap.Start();
  bool timedOut = false;
  auto nextStopCheck = Clock::time_point::min();
  const auto stopRequested = [&]() {
    if (stopping) return true;
    const auto now = Clock::now();
    if (lifetime.expired(now)) { timedOut = true; stopping = 1; }
    else if (now >= nextStopCheck) {
      nextStopCheck = now + std::chrono::milliseconds(100);
      if (readPrivate(var, "browser-stop.request") == session &&
          readPrivate(var, "browser-session") == session) stopping = 1;
    }
    return stopping != 0;
  };
  int result = 0;
  bool resume = false;
  bool restoreTabs = restoreLaunch;
  bool forceCpu = false;
  std::string gpuUserland="packaged";
  bool retryStartup = false;
  bool everReady = false;
  bool memoryStopped = false;
  bool memoryReadWarning = false;
  pen::MemoryEmergency memoryEmergency;
  auto nextMemoryCheck = Clock::time_point::min();
  bool evidenceFailed = false;
  unsigned epoch = 0;
  std::string shutdown="not_requested";
  do {
    if (stopRequested()) { result = timedOut ? 124 : 143; shutdown = "orderly"; break; }
    result = 0;
#ifdef PEN_BROWSER_PM_DIAGNOSTIC
    BrowserPmChild pmChild(root,gpuWorkdir,session,epoch+1);
#endif
    if (systemCapture) {
      const auto sources = pen::SystemCaptureSources();
      captureAudio = sources.audio; captureCamera = sources.camera;
      std::fprintf(stderr, "Pen capture discovery: supported=%d audio=%d camera=%d ambiguous_audio=%d ambiguous_camera=%d\n",
          sources.supported, !captureAudio.empty(), !captureCamera.empty(), sources.ambiguous_audio, sources.ambiguous_camera);
    }
    int browserControl=-1;
    // Persistent profile directories must not retain diagnostic or Wayland
    // sockets across launches/restarts. Use one short, exclusive IPC namespace
    // per generation, also avoiding AF_UNIX's 108-byte pathname limit.
    std::string ipc = "/run/pen-browser-" + session + "-" + std::to_string(++epoch);
    GpuStartupTrace gpuTrace;
    pen_gpu_trace_open(&gpuTrace.value,var.c_str(),session.c_str(),epoch,PEN_GPU_SUPERVISOR);
#ifdef PEN_SUPERVISOR_HOST_TEST
    ipc = root + "/ipc-" + std::to_string(epoch);
#endif
    if (mkdir(ipc.c_str(), 0700)) { result = 93; break; }
    int ipcFd = open(ipc.c_str(), O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
    if (ipcFd < 0) { result = 93; break; }
    common["XDG_RUNTIME_DIR"] = ipc;
    common["CHROMIUM_PLATFORM_GENERATION"] = std::to_string(epoch);
    int displayDirectory=pen::private_state::Directory(var);
    if(displayDirectory<0 || !pen::private_state::Atomic(displayDirectory,"display-generation",
        session+":"+std::to_string(epoch)))result=76;
    if(displayDirectory>=0)close(displayDirectory);
    if (!env("CHROMIUM_CAPTURE_SOCKET").empty()) {
      common["CHROMIUM_CAPTURE_DIRECTORY"] = ipc;
      common["CHROMIUM_CAPTURE_SOCKET"] = ipc + "/capture.sock";
      if (!pen::WriteSessionFile(var, "capture-endpoint", ipc + "/capture.sock")) result = 93;
    }
    if (unlink((var + "/browser-ready").c_str()) && errno != ENOENT) {
      fail("Could not invalidate previous browser readiness"); result = 76;
    }
    unlink((var + "/browser-renderer").c_str());
    unlink((var + "/toolbar-gesture.enabled").c_str());
    std::string gpuMode = readPrivate(var, "gpu-mode");
    if (gpuMode.empty()) gpuMode = env("CHROMIUM_GPU_MODE", "auto");
    std::string storedGpuMode;
    bool storedGuest=false, prefer60=true;
    const std::string databasePath = var + "/chromium/browser.sqlite3";
    if (!result && !runtimePreferences(databasePath, storedGpuMode, storedGuest, prefer60)) {
      fail("Runtime preference read failed; refusing stale sidecar fallback"); result = 2;
    }
    if(!result && !pen::WriteSessionFile(ipc,"prefer-60hz",prefer60?"1":"0"))
      std::fprintf(stderr,"Pen refresh preference: startup sidecar unavailable\n");
    if (!storedGpuMode.empty()) {
      gpuMode = storedGpuMode == "auto" && env("CHROMIUM_GPU_MODE") == "required" ? "required" : storedGpuMode;
      if (!pen::WriteSessionFile(var, "gpu-mode", storedGpuMode)) result = 2;
    }
    if (epoch == 1 && !gpuStartupOverride.empty()) gpuMode = gpuStartupOverride;
    pen::platform::Startup platform(session, epoch, gpuMode,
        {!cpuOnly, gpuPageCompatible, forceCpu, cpuTileRaster || maliExperiment});
    if (!result) result = platform.failure_code();
    if (result) platform.Fail(PEN_GPU_CONFIG, result);
    gpuTrace.value.record.requested=platform.mode();
    // Connector category only. Do not publish the device path or connector name.
    const auto connector=env("CHROMIUM_DRM_CONNECTOR");
    gpuTrace.value.record.connector=connector.rfind("DSI",0)==0?1:connector.rfind("eDP",0)==0?2:
      connector.rfind("LVDS",0)==0?3:connector.rfind("DPI",0)==0?4:connector.empty()?0:5;
    gpuTrace.Event(PEN_GPU_CONFIG,result?PEN_GPU_FAILED:PEN_GPU_OK);
    if(!cpuOnly && gpuMode!="off" && !gpuPageCompatible)gpuTrace.Event(PEN_GPU_PAGE_LAYOUT,PEN_GPU_FAILED);
    std::fprintf(stderr, "Pen GPU preference: source=%s requested=%s startup_override=%s\n",
        storedGpuMode.empty() ? "launch-default" : "chromium-db",
        gpuMode.c_str(), epoch == 1 && !gpuStartupOverride.empty() ? gpuStartupOverride.c_str() : "none");
    if (platform.mode() == PEN_GPU_MODE_REQUIRED && (cpuOnly || !gpuPageCompatible)) {
      fail(cpuOnly ? "GPU required but not packaged" : "GPU required but no page-compatible runtime");
    }
    std::string ownerProfile;
    const pen::gpu::FirmwareMaliStack* firmwareMali = nullptr;
    if (!result && platform.needs_owner()) {
      int control[2];
      if (pipe2(control, O_CLOEXEC)) { clearIpcDirectory(ipc, ipcFd); close(ipcFd); result = 91; break; }
      Environment gpuEnv = common;
      gpuEnv["CHROMIUM_GPU_MODE"] = gpuMode;
      if(nativeGpuOwner)gpuEnv["CHROMIUM_GPU_USERLAND"]=gpuUserland;
      unlink((var + "/gpu-profile").c_str());
      if (nativeGpuOwner) {
        unlink((var + "/gpu-owner-ready").c_str());
        unlink((var + "/gpu-owner-exit").c_str());
        unlink((var + "/gpu-owner-route").c_str());
      }
      const bool spawned = nativeGpuOwner
          ? spawn(gpu, gpuOwnerPath, {root, gpuWorkdir, session, std::to_string(epoch)}, gpuEnv, control[0])
          : spawn(gpu, "/bin/sh", {root + "/runtime/gpu-session.sh", root, var}, gpuEnv, control[0]);
      if (!spawned) {
        close(control[0]); close(control[1]); clearIpcDirectory(ipc, ipcFd); close(ipcFd); result = 91; break;
      }
      close(control[0]); gpuControl = control[1];
      auto deadline = Clock::now() + std::chrono::seconds(20);
      while (!stopRequested() && !gpu.exited() && Clock::now() < deadline) {
        if (nativeGpuOwner) {
          const auto ack = readPrivate(var, "gpu-owner-ready");
          if (!ack.empty()) {
            ownerProfile = readPrivate(var, "gpu-profile");
            const auto identity = gpuOwnerAck(session, epoch, gpu.pid, "");
            if (ownerProfile == "gpu" && pen::platform::OwnerRoute(readPrivate(var, "gpu-owner-route"), identity) !=
                pen::platform::Ownership::Unknown)
              firmwareMali = pen::gpu::FirmwareMaliFromReceipt(ack, identity);
            if (ownerProfile.empty() || (!firmwareMali && ack != identity + ownerProfile) ||
                (ownerProfile=="gpu" && gpuUserland=="firmware" && !firmwareMali)) {
              fail("Native GPU ready ACK mismatch"); result = 91;
            }
            break;
          }
        } else {
          ownerProfile = readPrivate(var, "gpu-profile");
          if (!ownerProfile.empty()) break;
        }
        std::this_thread::sleep_for(std::chrono::milliseconds(25));
      }
      const bool ready = !ownerProfile.empty() && (!nativeGpuOwner ||
          readPrivate(var, "gpu-owner-ready") == gpuOwnerAck(session, epoch, gpu.pid,
              firmwareMali ? firmwareMali->ready : ownerProfile));
      const bool gpuProbeTimedOut = !stopRequested() && !gpu.exited() &&
          !ready && Clock::now() >= deadline;
      if (gpuProbeTimedOut) fail(nativeGpuOwner ? "GPU probe timed out; requesting native owned cleanup" :
          "GPU probe timed out; cancelling the owned unready group");
      if(gpuProbeTimedOut)gpuTrace.Event(PEN_GPU_PROBE_RESULT,PEN_GPU_TIMEOUT);
      const auto ownership = ready && nativeGpuOwner ?
          pen::platform::OwnerRoute(readPrivate(var, "gpu-owner-route"), gpuOwnerAck(session, epoch, gpu.pid, "")) :
          pen::platform::Ownership::Unknown;
      platform.OwnerResult(ownerProfile, !result && !stopping && !gpu.exited() && ready, gpuProbeTimedOut, ownership);
      if (!result) result = platform.failure_code();
    }
    const std::string profile = platform.profile();
    const bool accelerated = platform.accelerated();
    gpuTrace.value.record.result=platform.diagnostic_result();
    gpuTrace.value.record.route=platform.ownership()==pen::platform::Ownership::Borrowed?PEN_GPU_BORROWED:
        platform.ownership()==pen::platform::Ownership::Owned?PEN_GPU_OWNED:PEN_GPU_ROUTE_UNKNOWN;
    gpuTrace.Event(PEN_GPU_PROFILE,result?PEN_GPU_FAILED:PEN_GPU_OK);
    if (!result && !pen::WriteSessionFile(var, "gpu-profile", profile)) result = 93;
    if (!result && !directMpp && profile == "gpu" && mppMode != "off") {
      int config = open((root + "/decoder.conf").c_str(), O_RDONLY | O_NOFOLLOW | O_CLOEXEC);
      char contents[4096]; ssize_t size = config >= 0 ? read(config, contents, sizeof(contents)) : -1;
      if (config >= 0) close(config);
      decoder = open("/dev/video-dec0", O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC, 0600);
      if (decoder < 0 || size < 1 || size == static_cast<ssize_t>(sizeof(contents)) || write(decoder, contents, size) != size) result = 92;
    }
    if (maliExperiment && !accelerated) {
      fail("Mali experiment failed GPU startup; CPU fallback is not a driver A/B result"); result=91;
    }
    if (cpuTileRaster && !accelerated) {
      fail("tile raster trial requires live GPU composition");result=91;
    }
    if (!result && !stopping) {
      Environment westonEnv = common;
      if(!parentSocket.empty()) {westonEnv["CHROMIUM_PARENT_SOCKET"]=parentSocket;westonEnv["CHROMIUM_PARENT_ROTATION"]=parentRotation;}
      if(rgaOutput && accelerated)westonEnv["CHROMIUM_RGA_OUTPUT_ROOT"]=root;
      if(visibilityCopy && accelerated)westonEnv["CHROMIUM_VISIBILITY_COPY_ROOT"]=root;
      if(visibilityReader && accelerated)westonEnv["CHROMIUM_VISIBILITY_READER_ROOT"]=root;
      if(visibilityGpu && accelerated)westonEnv["CHROMIUM_VISIBILITY_GPU_ROOT"]=root;
      if (accelerated) {
        westonEnv["LD_LIBRARY_PATH"] = firmwareMali ? root + "/lib" : root + "/gpu/mali/lib:" + root + "/lib";
        westonEnv["LD_PRELOAD"] = firmwareMali ? pen::gpu::FirmwareMaliPreload(root,*firmwareMali) :
            root + "/gpu/mali/lib/libpen-mali-gbm-compat.so:" + root + "/gpu/mali/lib/libmali.so.1";
      }
      if (!spawn(compositor, root + "/weston", platform.WestonArguments(root, var,
          common["CHROMIUM_SCANOUT_WIDTH"], common["CHROMIUM_SCANOUT_HEIGHT"], rotation), westonEnv)) result = 93;
      auto deadline = Clock::now() + std::chrono::seconds(5);
      while (!result && !stopRequested() && !socketReady(ipc + "/pen-chromium") && Clock::now() < deadline) {
        if (compositor.exited()) { result = 93; break; }
        std::this_thread::sleep_for(std::chrono::milliseconds(25));
      }
      if (!socketReady(ipc + "/pen-chromium")) result = 93;
      if (result) platform.Fail(PEN_GPU_WESTON, result);
      else platform.WestonReady();
      gpuTrace.Event(PEN_GPU_WESTON,result?PEN_GPU_FAILED:PEN_GPU_OK);
    }
    if (!result && !stopping) {
      std::vector<std::string> args = {"--pen-runtime", "--no-sandbox", "--ozone-platform=wayland",
          // Aura's desktop default is 15px; use a touchscreen-sized scroll threshold.
          "--touch-slop-distance=8",
          "--force-device-scale-factor=1", "--user-data-dir=" + var + "/profile",
          "--pen-workdir=" + var, "--pen-panel-width=" + std::to_string(width), "--pen-panel-height=" + std::to_string(height),
          "--pen-session=" + session, "--pen-renderer-status=" + profile,
          "--pen-control-fd=" + std::to_string(pen::kControlDescriptor), "--pen-control-generation="+std::to_string(epoch),
          "--pen-browser-mode=" + env("CHROMIUM_BROWSER_MODE", "native"),
          "--pen-memory-policy=" + env("CHROMIUM_PEN_MEMORY_POLICY", "auto"),
          "--pen-compiler-profile=auto", "--pen-pressure-policy=on", "--num-raster-threads=2",
          "--enable-logging=stderr", "--log-level=1", "--alsa-output-device=default",
          "--pen-audio-library=firmware"};
      if (audioBufferFrames) args.push_back("--audio-buffer-size=" + std::to_string(audioBufferFrames));
      const auto ui_profile=pen::platform::ReadDisplayUiProfile();
      if (ui_profile.rounded) args.push_back("--pen-rounded-display");
      if (ui_profile.tall_display) args.push_back("--pen-tall-display-ui");
      const auto dpi=readPrivate(ipc,"navigation-dpi");
      if (dpi.size()==3 && dpi.find_first_not_of("0123456789")==std::string::npos) {
        const int value=std::stoi(dpi);
        if (value>=100 && value<=650) args.push_back("--pen-navigation-dpi="+dpi);
      }
      if(generatedCodeCacheTrial) {
        args.push_back("--pen-generated-code-cache=profile-v1");
        std::fprintf(stderr,"Pen generated code cache: policy=profile-v1 baseline_memory=1\n");
      }
      if (accelerated && (webglSyncTiming || !webglSyncExperiment.empty())) {
        if (webglSyncTiming) args.push_back("--pen-webgl-sync-timing");
        if (!webglSyncExperiment.empty()) args.push_back("--pen-webgl-sync-experiment=" + webglSyncExperiment);
        const auto features = pen::WebGLSyncFeatures(webglSyncTiming, webglSyncExperiment);
        if (!features.empty()) args.push_back("--enable-angle-features=" + features);
      }
      args.push_back("--pen-audio-mixer="+audioMixer);
      const auto media = pen::platform::MediaLaunch::Select({
          mppMode != "off", cpuOnly, accelerated, directMpp, mppCpuOutput,
          mppCpuCacheable, mppHevc, mppEncoder});
      media.AppendMppArguments(root, args);
      const auto refresh = readPrivate(ipc, "display-rate-millihz");
      const bool predictScroll = accelerated && width >= 480 && height >= 480 &&
          refresh.size() == 5 && refresh.find_first_not_of("0123456789") == std::string::npos &&
          refresh >= "58000" && refresh <= "62000";
      std::string enabledFeatures = accelerated ? "AcceleratedVideoDecoder,WebRTCColorAccuracy" : "WebRTCColorAccuracy";
      // A touch report can span multiple refresh intervals. Let the compositor
      // resample an active drag on empty frames, never invent evdev contacts.
      if (predictScroll)
        enabledFeatures += ",WaitForLateScrollEvents:mode/UseScrollPredictorForEmptyQueue"
                           ",ResamplingScrollEvents:pen_sparse_scroll/true";
#if defined(PEN_MONOTONIC_WAYLAND_CLOCK_TRIAL)
      if (accelerated && env("CHROMIUM_PEN_DIAGNOSTICS") == "1" && timeout > 0)
        enabledFeatures += ",WaylandExternalBeginFrameSource";
#endif
      if (accelerated && gpuUploadReclaimTrial) enabledFeatures += ",PenUnusedUploadMemory";
      args.push_back("--enable-features=" + enabledFeatures);
      if ((restoreLaunch || resume) && storedGuest) args.push_back("--guest");
      if (restoreTabs) args.push_back("--pen-resume-session");
      if (env("CHROMIUM_PEN_DIAGNOSTICS") == "1") {
        args.push_back("--pen-diagnostics"); args.push_back("--remote-debugging-port=9222");
        const auto installTrial=env("CHROMIUM_PEN_UPDATE_INSTALL_TRIAL");
        if (pen_update_bridge::Version(installTrial)) args.push_back("--pen-update-install-trial="+installTrial);
        const auto updateTrial=env("CHROMIUM_PEN_UPDATE_DOWNLOAD_TRIAL");
        if (!updateTrial.empty() && updateTrial.size()<=2048) {
          args.push_back("--pen-update-download-trial="+updateTrial);
          const auto connections=env("CHROMIUM_PEN_UPDATE_CONNECTIONS");
          if (connections=="8" || connections=="12")
            args.push_back("--pen-update-connections-total="+connections);
        }
      }
      if (captureProbe) args.push_back("--pen-capture-consent-probe");
      pen::platform::AppendCaptureArguments(systemCapture, captureAudio, captureCamera, args);
      if (accelerated) {
        args.push_back(cpuTileRaster ? "--disable-gpu-rasterization" : "--enable-gpu-rasterization");
        if (cpuTileRaster) std::fprintf(stderr,"Pen tile raster trial: mode=cpu-tiles compositor=gpu\n");
        args.insert(args.end(), {"--gpu-launcher=/bin/sh " + root + "/runtime/gpu-launcher.sh" +
              (firmwareMali ? " " + std::string(firmwareMali->launcher) : ""),
            "--double-buffer-compositing",
            "--disable-gpu-sandbox", "--pen-gpu-library-scope=scoped", "--use-gl=angle", "--use-angle=gles",
            "--ignore-gpu-blocklist", "--render-node-override="+drmDevice, "--disable-features=Vulkan"});
#if defined(PEN_WAYLAND_SYNC_FILE_EXPERIMENT)
        args.push_back("--pen-wayland-sync-file");
#endif
      } else args.push_back("--disable-gpu");
      // MiniApp uses about:blank as the no-explicit-navigation placeholder,
      // including a 72 rotation restart. The embedder already restored tabs.
      if (!resume && url != "about:blank") args.push_back(url);
      int control[2];
      if(pipe2(control,O_CLOEXEC|O_NONBLOCK)) result=2;
      else {
        if (!spawn(browser, root + "/pen_browser", args, common,-1,control[0])) result=2;
        close(control[0]);browserControl=control[1];
      }
      if (!result && !pen::PreferBrowserOomVictim(browser.pid))
        fail("Browser OOM preference unavailable; emergency memory monitoring remains active");
      const auto observePresentation = [&] {
        if (!platform.AcceptsPresentation(readPrivate(ipc, "browser-ready"), browser.pid)) return;
        platform.Presented();
        gpuTrace.Event(PEN_GPU_FIRST_FRAME);
        if (!pen::WriteSessionFile(var, "browser-ready", session)) {
          fail("Presented UI could not publish readiness");
          platform.Fail(PEN_GPU_FIRST_FRAME, 76);
          result = 76;
        } else {
          everReady = true;
        }
      };
      const auto firstFrameDeadline = Clock::now() + std::chrono::seconds(10);
      while (!result && !stopping && !browser.exited()) {
        if (!platform.presented()) observePresentation();
        if (result) break;
        if (compositor.exited() || (gpu.pid > 1 && gpu.exited())) {
          result = 93; break;
        }
#ifdef PEN_BROWSER_PM_DIAGNOSTIC
        if(browserPmDiagnostic && platform.presented() && accelerated && !pmChild.Poll(gpu,common)) {result=93;break;}
#endif
        if (stopRequested()) break;
        if (Clock::now() >= nextMemoryCheck) {
          nextMemoryCheck = Clock::now() + std::chrono::milliseconds(500);
          const auto memory = pen::ReadSystemMemory();
          if (!memory && !memoryReadWarning) {
            fail("Memory safety sample unavailable; not treating unknown memory as zero");
            memoryReadWarning = true;
          }
          if (memoryEmergency.Observe(memory, Clock::now())) {
            std::fprintf(stderr, "Pen memory safety: stopping owned session available_kib=%s swap_free_kib=%s generation=%u\n",
                memory ? std::to_string(memory->available_kib).c_str() : "unknown",
                memory ? std::to_string(memory->swap_free_kib).c_str() : "unknown", epoch);
            memoryStopped = true;
            stopping = 1;
            result = 137;
            break;
          }
        }
        if (accelerated && !platform.presented() && Clock::now() >= firstFrameDeadline) {
          gpuTrace.Event(PEN_GPU_FIRST_FRAME,PEN_GPU_TIMEOUT);
          platform.Fail(PEN_GPU_FIRST_FRAME, 91);
          fail("GPU first presentation timed out"); result = 91; break;
        }
        std::this_thread::sleep_for(std::chrono::milliseconds(25));
      }
      // A child can present and exit (or lose Weston) between polls. Do not
      // retry on CPU once the current child has actually presented a frame.
      if (!platform.presented() && !stopping) observePresentation();
      if (!result && browser.code >= 0) result = browser.code;
      if (!platform.presented() && !stopping && result && (result < 71 || result > 75) &&
          platform.first_failure() != PEN_GPU_FIRST_FRAME) {
        platform.Fail(PEN_GPU_FIRST_FRAME, result);
        gpuTrace.Event(PEN_GPU_FIRST_FRAME, PEN_GPU_FAILED, PEN_GPU_EXIT, result);
      }
    }
    // Diagnostic PM can be in an uninterruptible kernel store or post-resume
    // probe. Join before touching any consumer or the owning GPU generation.
    bool pmReturned=true;
#ifdef PEN_BROWSER_PM_DIAGNOSTIC
    if(browserPmDiagnostic)pmReturned=pmChild.Join();
#endif
    if(!pmReturned)result=93;
    if(stopping) shutdown=requestBrowserStop(browser,browserControl,session,epoch);
    if(browserControl>=0) close(browserControl);
    const bool browserGone = finishConsumer(browser, "browser", session, epoch);
    pen::CaptureRouteOwner<> captureRoute(var, session, epoch, captureAudio);
    const bool routeGone = captureAudio.empty() || (browserGone && captureRoute.Recover());
    if (!captureAudio.empty()) std::fprintf(stderr, "Pen capture route cleanup: cleared=%d generation=%u\n", routeGone, epoch);
    if (!routeGone) { fail("Capture route cleanup unproven; retaining recovery journal"); result = 93; }
    const pid_t compositorLeader=compositor.pid;
    const bool compositorGone = finishConsumer(compositor, "compositor", session, epoch);
    const bool planesReleased = compositorGone && compositorLeader>1 &&
        readPrivate(ipc,"plane-release")==gpuOwnerAck(session,epoch,compositorLeader,"released");
    if (decoder >= 0) {
      struct stat owned, current;
      if (!fstat(decoder, &owned) && !lstat("/dev/video-dec0", &current) && owned.st_dev == current.st_dev && owned.st_ino == current.st_ino)
        unlink("/dev/video-dec0");
      close(decoder); decoder = -1;
    }
    bool gpuGone = true;
    const bool hadGpuOwner=gpuControl>=0;
    if (hadGpuOwner) {
      if (nativeGpuOwner) {
        gpuGone = finishGpuOwner(gpu, gpuControl, var, session, epoch, browserGone && compositorGone && pmReturned);
      } else if (platform.probe_timed_out() || (stopping && ownerProfile.empty())) {
        // Before publication the helper may still be inside EGL, not reading
        // commands. It never loads modules. Confirm its whole group is gone;
        // do not wait for a stop ACK that an unfinished probe cannot produce.
        close(gpuControl); gpuControl = -1;
        gpuGone = finishConsumer(gpu, "gpu-probe", session, epoch);
      } else {
        const char* command = browserGone && compositorGone ? "stop\n" : "retain\n";
        std::fprintf(stderr, "Pen GPU owner command: session=%s generation=%u pid=%ld owner=probe consumers_gone=%d action=%s",
            session.c_str(), epoch, static_cast<long>(gpu.pid), browserGone && compositorGone, command);
        if (write(gpuControl, command, std::strlen(command)) < 0) fail("GPU owner control pipe closed unexpectedly");
        close(gpuControl); gpuControl = -1;
        auto deadline = Clock::now() + std::chrono::seconds(8);
        while (!gpu.exited() && Clock::now() < deadline) std::this_thread::sleep_for(std::chrono::milliseconds(25));
        gpuGone = finishConsumer(gpu, "gpu-probe", session, epoch) && gpu.code == 0;
      }
      if (!gpuGone) result = 93;
    }
    if (!browserGone || !compositorGone) result = 93;
    if(hadGpuOwner)gpuTrace.Event(PEN_GPU_OWNER_CLEANUP,gpuGone?PEN_GPU_OK:PEN_GPU_RETAINED);
    const bool ipcCleared = browserGone && compositorGone && clearIpcDirectory(ipc, ipcFd);
    if (!ipcCleared) { fail("Session IPC cleanup failed; retaining unrecognized or busy entries"); result = 93; }
    close(ipcFd);
    stopRequested();
    if (stopping && pmReturned && browserGone && routeGone && compositorGone && gpuGone && ipcCleared) {
      if (shutdown == "exited_with_error") result = browser.code;
      else if (memoryStopped) result = 137;
      else result = timedOut ? 124 : 143;
    }
    const bool presented = platform.presented();
    const bool released = pmReturned && browserGone && routeGone && compositorGone && gpuGone && ipcCleared;
    if (stopping) {
      try {
        pen_update_bridge::Journal journal(var,true);
        journal.CancelSession(session);
      } catch (...) { /* No release/installation is admitted after Home. */ }
    }
    if (result == pen_update::kInstallExitCode) {
      try {
        const bool swapReleased=sessionSwap.Finish();
        pen_update_bridge::Need(swapReleased,"update_session_swap_cleanup_pending");
        pen_update_bridge::Need(!stopping && released && planesReleased && browser.code == 71 &&
            WIFEXITED(browser.waitStatus), "update_teardown_incomplete");
        pen_update_bridge::Journal journal(var,true);
        stopRequested();
        if(stopping)journal.CancelSession(session);
        pen_update_bridge::Need(!stopping,"update_cancelled_before_release");
        const auto job = journal.Load(journal.Active());
        pen_update_bridge::Need(job.at("stage") == "prepared" && job.at("session") == session &&
            job.at("generation") == std::to_string(epoch) &&
            job.at("supervisor") == std::to_string(getpid()) &&
            job.at("birth") == std::to_string(pen_update_bridge::Birth(getpid())), "update_handoff_mismatch");
        journal.Released(job);
      } catch (...) {
        fail("Update exit without a matching released native handoff"); result = 76;
      }
    }
    if (result && !stopping && (result < 71 || result > 75))
      platform.Fail(presented ? PEN_GPU_GENERATION_END : PEN_GPU_FIRST_FRAME, result);
    std::fprintf(stderr, "Pen platform startup: generation=%u profile=%s route=%u weston=%d first_failure=%u\n",
        epoch, profile.empty()?"unselected":profile.c_str(), static_cast<unsigned>(gpuTrace.value.record.route),
        platform.weston_ready(), static_cast<unsigned>(platform.first_failure()));
    std::fprintf(stderr, "Pen generation completed: session=%s generation=%u browser_code=%d result=%d presented=%d released=%d\n",
        session.c_str(), epoch, browser.code, result, presented,
        released);
    retryStartup = platform.RetryOnCpu(result, stopping, released);
    const bool retryFirmware=retryStartup && nativeGpuOwner && !maliExperiment && !cpuTileRaster &&
        !firmwareMali && gpuUserland=="packaged" && accelerated;
    if (!retryStartup) resume = !stopping && released && (result == 73 || result == 75);
    // Children, capture routes, GPU ownership and IPC are all released here.
    // Archive only a completed generation that will actually be replaced, not
    // the first loop's as-yet-unstarted generation or a terminal Home/exit.
    if (resume || retryStartup) {
      std::string error;
      if (!pen::run_evidence::PreserveRestart(var, session, epoch, result, presented, released, true, error)) {
        fail("generation evidence preservation failed; refusing restart");
        evidenceFailed = true;
        result = 76;
        resume = retryStartup = false;
      }
    }
    if (retryStartup) {
      gpuTrace.Event(retryFirmware?PEN_GPU_RETRY_FIRMWARE:PEN_GPU_RETRY_CPU,PEN_GPU_OK,PEN_GPU_EXIT,result);
      std::fprintf(stderr, "Pen native supervisor: GPU startup failed code=%d; retrying %s\n", result,
          retryFirmware?"firmware userland":"CPU once");
      if(retryFirmware)gpuUserland="firmware";
      else forceCpu=true;
    } else if (resume) {
      gpuUserland="packaged";
      restoreTabs = result == 73;
      if (result == 73) forceCpu = false;
    }
    gpuTrace.Event(PEN_GPU_GENERATION_END,stopping?PEN_GPU_CANCELLED:
        (presented && (result==0 || result==71))?PEN_GPU_OK:PEN_GPU_FAILED,PEN_GPU_EXIT,result);
  } while (resume || retryStartup);
  if(!sessionSwap.Finish())fail("session swap cleanup pending; retained for next startup");
  const std::string reason = memoryStopped && result == 137 ? "memory_pressure" :
      result == 71 ? "update_install" : result == 74 || (result == 0 && everReady) ? "user_shutdown" : result == 72 ? "rotation_change" :
      result == 143 ? "host_stop" : result == 124 ? "diagnostic_timeout" :
      !everReady ? "start_failed" : "crash";
  std::string mode = readPrivate(var, "display-mode");
  // JSAPI publishes one terminal LF; native menu writes publish the bare token.
  if (!mode.empty() && mode.back() == '\n') mode.pop_back();
  if (mode != "native" && mode != "rotate90" && mode != "rotate180" && mode != "rotate270") mode = "native";
  const std::string receipt="{\"reason\":\"" + reason + "\",\"code\":" + std::to_string(result)
      + ",\"browserMode\":\"" + mode + "\",\"session\":\"" + session + "\",\"shutdown\":\"" + shutdown +
      "\",\"everReady\":" + (everReady ? "true" : "false") + "}";
  // Failure to archive never authorizes replacing the unarchived receipt with
  // this terminal error receipt. The caller gets exit 76; original files stay.
  if (evidenceFailed) fail("unarchived generation receipt retained after exit 76");
  else if (!pen::WriteSessionFile(var, "browser-exit.json", receipt)) fail("exit receipt publication failed");
  else std::fprintf(stderr,"Pen exit receipt: %s\n",receipt.c_str());
  startup.completed = true;
  return result;
}
