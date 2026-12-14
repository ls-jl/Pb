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
#pragma once
#include "pen-private-state.h"
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <ctime>
#include <sstream>
#include <vector>

namespace pen { namespace run_log {
constexpr size_t kSegment=64*1024,kSlots=32,kLimit=kSegment*kSlots,kLine=4096;
// Only owned diagnostic producers are retained. Arbitrary Chromium/website text
// is not an anonymous log, even when it happens to lack a recognizable URL.
inline std::string Sanitize(std::string line) {
  if(line.empty() || line.size()>kLine)return {};
  std::string original=line;
  for(auto& c:original)if(c>='A' && c<='Z')c=static_cast<char>(c+32);
  if(original.find("console")!=std::string::npos)return {};
  std::string source;
  if(line[0]=='['){auto end=line.find("] ");if(end==std::string::npos || end>160)return {};source=line.substr(0,end);line.erase(0,end+2);}
  if(source.find("alsa_output.cc")!=std::string::npos){
    if(line.find("Failure preparing stream (")==0)return "Pen audio output: prepare_failed";
    if(line.find("Failure clearing playback device (")==0)return "Pen audio output: drop_failed";
    if(line.find("Failed to write to pcm device: ")==0)return "Pen audio output: write_failed";
  }
  const bool audio_route=line.compare(0,10,"Pen audio ")==0 &&
      (line.compare(10,6,"route ")==0 || line.compare(10,9,"playback ")==0 ||
       line.compare(10,8,"speaker ")==0 || line.compare(10,6,"gain: ")==0 ||
       line.compare(10,9,"service: ")==0);
  // Journal and upload paths also validate already-canonical records.
  if(audio_route && !source.empty() && source.find("pen_audio_routes.cc")==std::string::npos)return {};
  if(line.compare(0,17,"Pen audio stdio: ")==0 && !source.empty() &&
      source.find("audio_manager_alsa.cc")==std::string::npos)return {};
  std::string producer;
  for(const auto* prefix:{"Pen local: ","Pen native supervisor: ","Pen platform startup: ",
      "Pen GPU ","Pen KMS failure: ","Pen process group blocked: ","Pen consumer finished: ",
      "Pen generation completed: ","Pen memory safety: ","Pen shutdown:","Pen capture discovery: ",
      "Pen distribution: ","Pen display route: ","Pen supervisor: ",
      "Pen display capability: ","Pen display lease: ","Pen hardware identity: ",
      "Pen GPU owner command: ","Pen GPU owner: ","Pen GPU ownership pending: ",
      "Pen GPU removal check: ","Pen GPU kernel features: ","Pen GPU unavailable: ",
      "Pen GPU probe failed: ","Pen GPU preference: ","Pen GPU admission: ",
      "Pen audio route result: ","Pen audio playback failure: ",
      "Pen audio speaker recovery: ","Pen audio gain: "})
    if(line.compare(0,std::string(prefix).size(),prefix)==0 && std::string(prefix).size()>producer.size())producer=prefix;
  for(const auto* fixed:{"Pen local: application-open","Pen local: start-requested",
      "Pen local: supervisor-start-failed","Pen local: recorder-start-failed",
      "Pen shutdown: browser database barrier and storage callbacks completed",
      "Pen shutdown: storage save/flush incomplete; bounded failure",
      "Pen MPP native decoder initialization failed","Pen EGL output creation failed",
      "Pen plane disable failed; retaining live buffers until process exit",
      "Pen audio backend: firmware ALSA with firmware PCM plugins",
      "Pen audio backend: firmware ALSA binding unavailable",
      "Pen audio stdio: null_stdin_preserved","Pen audio stdio: null_stdin_unavailable",
      "Pen audio output: physical_open_failed fake_fallback=disabled",
      "Pen audio output: prepare_failed","Pen audio output: drop_failed","Pen audio output: write_failed",
      "Pen audio speaker recovery: retry","Pen audio service: disconnected",
      "EGL_NOT_INITIALIZED","ALSA lib: underrun occurred"})if(line==fixed)return line;
  if(producer.empty())return {};
  std::string lower=line;
  for(auto& c:lower)if(c>='A' && c<='Z')c=static_cast<char>(c+32);
  for(const auto* word:{"http", "www.","cookie","bearer","authorization","password","token",
      "console","url=","text=","title=","serial","sha256","/userdisk/","/home/","@"})
    if(lower.find(word)!=std::string::npos)return {};
  for(auto& c:line){if(c=='\t' || c=='\r')c=' ';if(static_cast<unsigned char>(c)<32 || static_cast<unsigned char>(c)>126)return {};}
  std::istringstream tokens(line.substr(producer.size()));
  std::string output=producer,token;bool any=false;
  while(tokens>>token){
    const auto equal=token.find('=');
    if(equal==std::string::npos)return producer+"event=unclassified";
    const auto key=token.substr(0,equal);auto value=token.substr(equal+1);bool allowed=false;
    for(const auto* known:{"browser-session","session","generation","pid","group","consumer","owner","action",
        "gone","code","wait_status","wait_errno","consumers_gone","count","omitted_records","event",
        "elapsed_ms","total_us","max_us","p95_us","references","stop_requested","page_size","audio_buffer_frames","session_timeout_seconds",
        "route","weston","first_failure","available_kib","swap_free_kib","input","plane","expected_fb",
        "expected_crtc","observed","observed_fb","observed_crtc","errno","audio","camera","ambiguous_audio",
        "ambiguous_camera","presented","released","browser_code","result","source","requested","startup_override",
        "profile","security","alsa_device","shared_memory","path","driver_search","firmware_plugins","policy",
        "variant","hardware_video","role","reason","stage","op","module","device","connector",
        "ready","muted","percent","delay_ms","placement","submission","completion","primary_format",
        "first_errno","allowed","family","soc","proc","sysfs"})if(key==known)allowed=true;
    if(!allowed)return {};
    const auto numeric=value.size()<=20 && !value.empty() && value!="-" &&
        value.find_first_not_of("0123456789",value[0]=='-'?1:0)==std::string::npos;
    bool known=numeric || ((key=="session" || key=="browser-session") && private_state::IsId(value));
    for(const auto* label:{"on","off","auto","enabled","disabled","packaged","firmware","gpu","cpu-off",
        "cpu-unavailable","cpu-fallback","gpu-private","cpu-clean","allocator","matched","rejected","native",
        "probe","browser","weston","remove","stop","release","prepare","keep","borrowed","owned","none",
        "default","clear","unknown","unclassified","development-no-sandbox","explicit-scoped","tmpfs",
        "lifetime-v1","setting","environment","unset","normal","direct","present","disable","plane-read",
        "speaker","bluetooth","scheduled","underlay","upper","atomic","legacy","blocking-commit","crtc-vblank",
        "rockchip","cvi","conflict","proc","sysfs","read","open_failed","empty","too_large","not_regular",
        "selection","primary-query","primary-format","plane-order","atomic-client","atomic-probe","vblank-proof",
        "atomic-present","atomic-disable","stock-boot-mismatch","probe-gbm-device","probe-egl-context",
        "probe-dmabuf-scanout","heap-unmeasured-board","/dev/shm","DSI-1","eDP-1","bifrost_kbase"})
      if(value==label)known=true;
    if(!known)value="unknown";
    if(any)output+=' ';
    output+=key+"="+value;any=true;
  }
  return any?output:std::string();
}
class Journal {
 public:
  explicit Journal(const std::string& work) {
    parent_=private_state::Directory(work);dir_=private_state::Child(parent_,"run-logs");
  }
  ~Journal(){if(dir_>=0)close(dir_);if(parent_>=0)close(parent_);}
  Journal(const Journal&)=delete;
  Journal& operator=(const Journal&)=delete;
  bool valid()const{return dir_>=0;}
  bool SetEnabled(bool enabled) {
    if(dir_<0)return false;
    private_state::Lock lock(dir_,"lock",true);if(!lock)return false;
    return SetLocked(enabled);
  }
  bool Enabled()const{return !RecordingEpoch().empty();}
  // A recorder binds partial lines and deferred counters to this epoch.
  std::string RecordingEpoch()const {
    if(dir_<0)return {};
    private_state::Lock lock(dir_,"lock",true);if(!lock)return {};
    return EpochLocked();
  }
  // Explicit uploads may use retained records across pause/resume, never clear.
  std::string ClearEpoch()const {
    if(dir_<0)return {};
    private_state::Lock lock(dir_,"lock",true);if(!lock)return {};
    return ReadEpochLocked("clear-epoch");
  }
  bool Clear() {
    if(dir_<0)return false;
    private_state::Lock lock(dir_,"lock",true);if(!lock)return false;
    // Invalidate buffered input before deleting even torn/unscannable slots.
    const auto epoch=private_state::Id();
    if(epoch.empty() || !private_state::Atomic(dir_,"clear-epoch",epoch) ||
       !SetLocked(!EpochLocked().empty()))return false;
    bool ok=true;
    for(size_t i=0;i<kSlots;++i)
      if(unlinkat(dir_,Name(i).c_str(),0) && errno!=ENOENT)ok=false;
    for(const char* name:{"chromium.log","weston.log","browser.previous-run.json",
                          "browser.unreceipted-run.json",".browser.previous-run.tmp"})
      if(unlinkat(parent_,name,0) && errno!=ENOENT)ok=false;
    if(fsync(parent_))ok=false;
    return !fsync(dir_) && ok;
  }
  size_t Bytes()const {
    if(dir_<0)return 0;
    private_state::Lock lock(dir_,"lock");if(!lock)return 0;
    size_t total=0;for(auto row:Scan())total+=row.second;return total;
  }
  bool Sync()const {
    if(dir_<0)return false;
    private_state::Lock lock(dir_,"lock",true);if(!lock)return false;
    auto rows=Scan();if(rows.empty())return true;
    int fd=openat(dir_,Name(rows.back().first).c_str(),O_RDONLY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);
    bool ok=private_state::Regular(fd) && !fdatasync(fd) && !fsync(dir_);
    if(fd>=0)close(fd);
    return ok;
  }
  bool Append(const std::string& input,bool durable=false,const std::string* expected=nullptr) {
    if(dir_<0)return false;
    private_state::Lock lock(dir_,"lock",true);if(!lock)return false;
    const auto epoch=EpochLocked();
    if(epoch.empty() || (expected && *expected!=epoch))return true;
    const auto line=Sanitize(input);if(line.empty())return true;
    auto rows=Scan();uint64_t seq=rows.empty()?1:rows.back().first;
    auto name=Name(seq);auto body=rows.empty()?std::string():private_state::Read(dir_,name.c_str(),kSegment);
    auto last=body.rfind('\n');if(last!=std::string::npos)body.resize(last+1);else body.clear();
    std::string record=std::to_string(std::time(nullptr))+" "+line+"\n";
    bool reset=body.empty();
    if(reset)body=Header(seq);
    if(body.size()+record.size()>kSegment){
      int previous=openat(dir_,name.c_str(),O_RDONLY|O_NOFOLLOW|O_CLOEXEC);
      const bool synced=private_state::Regular(previous) && !fdatasync(previous);
      if(previous>=0)close(previous);
      if(!synced)return false;
      ++seq;name=Name(seq);body=Header(seq);reset=true;
    }
    int fd=openat(dir_,name.c_str(),O_RDWR|O_CREAT|O_NOFOLLOW|O_CLOEXEC|O_NONBLOCK,0600);
    if(!private_state::Regular(fd)){if(fd>=0)close(fd);return false;}
    // Rotation reuses exactly one of 32 slots; no old open file is used by a producer.
    bool ok=!ftruncate(fd,static_cast<off_t>(body.size())) &&
        lseek(fd,reset?0:static_cast<off_t>(body.size()),SEEK_SET)>=0 &&
        (!reset || private_state::WriteAll(fd,body)) && private_state::WriteAll(fd,record);
    if(ok && durable)ok=!fdatasync(fd) && !fsync(dir_);
    close(fd);return ok;
  }
  std::string Snapshot(size_t limit=kLimit)const {
    if(dir_<0 || !limit)return {};
    private_state::Lock lock(dir_,"lock",true);if(!lock)return {};
    return SnapshotLocked(limit);
  }
  // Legacy evidence has no epoch. Once recording is controlled, use only
  // current journal records. Keep archival publication inside the same lock.
  template<class Consumer>
  void WithEvidence(size_t limit,Consumer consume)const {
    if(dir_<0)return consume(std::string(),false);
    private_state::Lock lock(dir_,"lock",true);
    const auto epoch=lock?EpochLocked():std::string();
    consume(epoch.empty()?std::string():SnapshotLocked(limit),epoch=="initial");
  }
 private:
  std::string SnapshotLocked(size_t limit)const {
    limit=std::min(limit,kLimit);
    const auto rows=Scan();std::vector<std::string> chunks;size_t total=0;
    for(auto row=rows.rbegin();row!=rows.rend() && total<limit+kLine;++row) {
      auto body=private_state::Read(dir_,Name(row->first).c_str(),kSegment);
      const auto begin=body.find('\n'),end=body.rfind('\n');
      if(begin!=std::string::npos && end>begin){chunks.push_back(body.substr(begin+1,end-begin));total+=chunks.back().size();}
    }
    std::string out;out.reserve(total);
    for(auto chunk=chunks.rbegin();chunk!=chunks.rend();++chunk)out+=*chunk;
    if(out.size()>limit){out.erase(0,out.size()-limit);auto end=out.find('\n');if(end!=std::string::npos)out.erase(0,end+1);else out.clear();}
    return out;
  }
  std::string EpochLocked()const {return ReadEpochLocked("recording");}
  std::string ReadEpochLocked(const char* name)const {
    struct stat st{};
    if(fstatat(dir_,name,&st,AT_SYMLINK_NOFOLLOW))
      return errno==ENOENT?"initial":"";
    const auto state=private_state::Read(dir_,name,32);
    return private_state::IsId(state)?state:std::string();
  }
  bool SetLocked(bool enabled) {
    const auto state=enabled?private_state::Id():std::string("off");
    return !state.empty() && private_state::Atomic(dir_,"recording",state);
  }
  static std::string Name(uint64_t seq){return "segment-"+std::to_string(seq%kSlots);}
  static std::string Header(uint64_t seq){return "PENLOG1 "+std::to_string(seq)+"\n";}
  std::vector<std::pair<uint64_t,size_t>> Scan()const {
    std::vector<std::pair<uint64_t,size_t>> rows;
    for(size_t i=0;i<kSlots;++i){
      const auto name="segment-"+std::to_string(i);
      int fd=openat(dir_,name.c_str(),O_RDONLY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);
      struct stat st{};std::string body;
      if(private_state::Regular(fd) && !fstat(fd,&st) && st.st_size>=0 && st.st_size<=static_cast<off_t>(kSegment)){
        std::array<char,64> header{};auto n=read(fd,header.data(),header.size());if(n>0)body.assign(header.data(),static_cast<size_t>(n));
      }
      if(fd>=0)close(fd);
      auto end=body.find('\n');if(end==std::string::npos || end>32 || body.compare(0,8,"PENLOG1 "))continue;
      auto number=body.substr(8,end-8);if(number.empty() || number.size()>18 || number.find_first_not_of("0123456789")!=std::string::npos)continue;
      // At most 18 verified decimal digits, strictly below uint64_t's limit.
      // Keep this header usable by both the C++11 host bridge and Chromium.
      uint64_t seq=0;
      for(char digit:number)seq=seq*10+static_cast<unsigned>(digit-'0');
      if(seq && seq%kSlots==i && Header(seq)==body.substr(0,end+1))rows.emplace_back(seq,static_cast<size_t>(st.st_size));
    }
    std::sort(rows.begin(),rows.end());return rows;
  }
  int parent_=-1,dir_=-1;
};
}} // namespace pen::run_log
