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
#include "pen_browser/pen_orientation_client.h"
#include "pen_browser/pen_exit.h"
#include "pen_browser/pen-keyboard-region.h"
#include "base/command_line.h"
#include "base/containers/span.h"
#include "base/files/file.h"
#include "base/files/file_descriptor_watcher_posix.h"
#include "base/files/scoped_file.h"
#include "base/functional/bind.h"
#include "base/strings/string_number_conversions.h"
#include "base/strings/string_view_util.h"
#include "base/task/bind_post_task.h"
#include "ui/gfx/animation/animation.h"
#include <cstdlib>
#include <cstring>
#include <algorithm>
#include <array>
#include <bit>
#include <cerrno>
#include <fcntl.h>
#include <memory>
#include <sys/inotify.h>
#include <sys/stat.h>
#include <unistd.h>
#include <utility>

namespace pen {
namespace {
std::optional<pen_orientation_state> current;
constexpr std::array<const char*,4> modes={"native","rotate90","rotate180","rotate270"};
template<class T> std::optional<T> ReadObject(const std::string& path,const char* name) {
  base::ScopedFD directory(open(path.c_str(),O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC));
  struct stat st;
  if(!directory.is_valid() || fstat(directory.get(),&st) || st.st_uid!=geteuid() || (st.st_mode&0777)!=0700)
    return std::nullopt;
  base::File file(openat(directory.get(),name,O_RDONLY|O_NOFOLLOW|O_CLOEXEC|O_NONBLOCK));
  if(!file.IsValid() || fstat(file.GetPlatformFile(),&st) || !S_ISREG(st.st_mode) ||
     st.st_uid!=geteuid() || st.st_nlink!=1 || (st.st_mode&0777)!=0600 || st.st_size!=static_cast<off_t>(sizeof(T)))return std::nullopt;
  std::array<uint8_t,sizeof(T)> bytes{};
  if(file.ReadAtCurrentPos(bytes)!=bytes.size())return std::nullopt;
  return std::bit_cast<T>(bytes);
}
template<class T> bool WriteObject(const std::string& directory,const char* name,const T& value) {
  const auto bytes=std::bit_cast<std::array<char,sizeof(T)>>(value);
  return WriteSessionFile(directory,name,std::string(base::as_string_view(base::span(bytes))));
}
std::optional<pen_orientation_state> ReadState(const std::string& directory,
    const std::string& session,uint32_t generation) {
  auto record=ReadObject<pen_orientation_state>(directory,"orientation-state.v1");
  if(!record)return std::nullopt;
  const auto& state=*record;
  bool valid=
      state.magic==PEN_ORIENTATION_MAGIC && state.version==1 && state.generation==generation &&
      generation && state.epoch && state.mode<4 && state.target<4 &&
      state.phase<=PEN_ORIENT_ROLLBACK && state.automatic<=1 && state.calibration_step<=PEN_CALIBRATION_CAPTURE_SECOND &&
      state.sensor<=PEN_SENSOR_CHECKING && state.reason<=PEN_ORIENT_INTERRUPTED && session.size()==32 &&
      std::ranges::equal(base::span(state.session),session) && pen_orientation_geometry_valid(&state.geometry);
  return valid?std::optional(state):std::nullopt;
}
}

// Install before the first read, on the same blocking sequence. The writers
// replace files by rename, so watch the directory, not a particular inode.
class OrientationClient::Watch {
 public:
  Watch(const std::string& directory,base::RepeatingCallback<void(Change)> notify)
      :notify_(std::move(notify)),fd_(inotify_init1(IN_NONBLOCK|IN_CLOEXEC)) {
    if(fd_.is_valid() && inotify_add_watch(fd_.get(),directory.c_str(),
        IN_ONLYDIR|IN_DONT_FOLLOW|IN_MOVED_TO|IN_CLOSE_WRITE|IN_DELETE|IN_MOVED_FROM|
        IN_DELETE_SELF|IN_MOVE_SELF)>=0) {
      controller_=base::FileDescriptorWatcher::WatchReadable(fd_.get(),
          base::BindRepeating(&Watch::Ready,base::Unretained(this)));
    }
    if(!controller_)Lost();
  }
 private:
  void Lost() {
    controller_.reset();
    fd_.reset();
    notify_.Run(Change::kWatchLost);
  }
  void Ready() {
    std::array<uint8_t,4096> bytes;
    const ssize_t n=read(fd_.get(),bytes.data(),bytes.size());
    if(n<0 && (errno==EAGAIN || errno==EINTR))return;
    if(n<=0)return Lost();
    auto records=base::span(bytes).first(static_cast<size_t>(n));
    bool state=false,keyboard=false;
    while(!records.empty()) {
      inotify_event event;
      if(records.size()<sizeof(event))return Lost();
      base::byte_span_from_ref(event).copy_from(records.take_first<sizeof(event)>());
      if(event.len>records.size() ||
         (event.mask&(IN_Q_OVERFLOW|IN_IGNORED|IN_UNMOUNT|IN_MOVE_SELF|IN_DELETE_SELF)))return Lost();
      auto name=base::as_string_view(records.take_first(event.len));
      name=name.substr(0,name.find('\0'));
      state|=name=="orientation-state.v1";
      keyboard|=name==PEN_KEYBOARD_REGION_FILE;
    }
    if(state || keyboard)notify_.Run(state?Change::kState:Change::kKeyboard);
  }
  base::RepeatingCallback<void(Change)> notify_;
  base::ScopedFD fd_;
  std::unique_ptr<base::FileDescriptorWatcher::Controller> controller_;
};

std::optional<pen_orientation_state> CurrentOrientation() {return current;}
std::string CurrentBrowserMode() {
  return current?modes[current->phase==PEN_ORIENT_IDLE?current->mode:current->target]:
      base::CommandLine::ForCurrentProcess()->GetSwitchValueASCII("pen-browser-mode");
}
int CurrentPageToolsInset() {
  if(current)return current->geometry.right_inset;
  int value=-1;const char* text=std::getenv("CHROMIUM_TOOLS_RIGHT_INSET");
  return text && base::StringToInt(text,&value) && value>=0 && value<=65?value:-1;
}
OrientationClient::OrientationClient(scoped_refptr<base::SequencedTaskRunner> io,
    base::RepeatingCallback<bool(const pen_orientation_state&)> changed,
    base::RepeatingCallback<bool()> keyboard_open)
    :io_(std::move(io)),changed_(std::move(changed)),keyboard_open_(std::move(keyboard_open)) {
  const auto* command=base::CommandLine::ForCurrentProcess();
  session_=command->GetSwitchValueASCII("pen-session");
  const char* directory=std::getenv("XDG_RUNTIME_DIR");
  if(directory)directory_=directory;
  if(directory_.empty() || session_.size()!=32 ||
     !base::StringToUint(command->GetSwitchValueASCII("pen-control-generation"),&generation_) || !generation_)return;
  watch_=base::SequenceBound<Watch>(io_,directory_,base::BindPostTaskToCurrentDefault(
      base::BindRepeating(&OrientationClient::Notified,weak_factory_.GetWeakPtr())));
  timer_.Start(FROM_HERE,base::Milliseconds(50),this,&OrientationClient::Poll);
  Poll();
}
OrientationClient::~OrientationClient() {current.reset();}
void OrientationClient::Notified(Change change) {
  if(change==Change::kWatchLost)watch_lost_=true;
  PublishKeyboard();
  if(change!=Change::kKeyboard)Refresh();
}
void OrientationClient::Poll() {
  PublishKeyboard();
  if(!pending_ && (watch_lost_ || !state_ || state_->phase!=PEN_ORIENT_IDLE ||
      pen_orientation_calibrating(state_->calibration_step) ||
      base::TimeTicks::Now()>=next_read_))Refresh();
}
void OrientationClient::PublishKeyboard() {
  const bool open=keyboard_open_.Run();
  const auto now=base::TimeTicks::Now();
  // A change must get ahead of the next request/ack, even with a read or
  // heartbeat in flight. Only unchanged renewals may be coalesced.
  if(!keyboard_observed_.is_null() && keyboard_value_==open &&
      (keyboard_pending_ || now-keyboard_observed_<base::Milliseconds(150)))return;
  keyboard_value_=open;
  keyboard_observed_=now;
  keyboard_pending_=true;
  pen_orientation_keyboard editing{};
  editing.magic=PEN_ORIENTATION_MAGIC;editing.version=1;editing.generation=generation_;
  editing.open=open;
  editing.observed_ns=static_cast<uint64_t>(now.since_origin().InNanoseconds());
  base::span(editing.session).copy_from(base::span(session_));
  if(!io_->PostTaskAndReplyWithResult(FROM_HERE,
      base::BindOnce(&WriteObject<pen_orientation_keyboard>,directory_,PEN_ORIENTATION_KEYBOARD_FILE,editing),
      base::BindOnce(&OrientationClient::KeyboardWritten,weak_factory_.GetWeakPtr(),now)))
    KeyboardWritten(now,false);
}
void OrientationClient::KeyboardWritten(base::TimeTicks observed,bool written) {
  if(observed!=keyboard_observed_)return;
  keyboard_pending_=false;
  if(!written)keyboard_observed_=base::TimeTicks();
}
void OrientationClient::Refresh() {
  if(pending_){refresh_again_=true;return;}
  next_read_=base::TimeTicks::Now()+base::Seconds(1);
  pending_=io_->PostTaskAndReplyWithResult(FROM_HERE,
      base::BindOnce(&ReadState,directory_,session_,generation_),
      base::BindOnce(&OrientationClient::Read,weak_factory_.GetWeakPtr()));
}
void OrientationClient::Read(std::optional<pen_orientation_state> state) {
  pending_=false;
  if(std::exchange(refresh_again_,false))Refresh();
  if(!state){next_read_=base::TimeTicks();return;}
  if(state_ && (state->epoch<state_->epoch || state->sequence<state_->sequence))return;
  if(state_ && *state_==*state)return;
  const auto previous=state_;
  state_=state;current=state;
  sequence_=std::max(sequence_,state->sequence);
  auto alive=weak_factory_.GetWeakPtr();
  bool applied=changed_.Run(*state);
  if(!alive)return;
  if(!applied){state_=previous;current=previous;next_read_=base::TimeTicks();return;}
  if(state->phase!=PEN_ORIENT_IDLE) {
    PublishKeyboard();
    pen_orientation_ack ack{};ack.magic=PEN_ORIENTATION_MAGIC;ack.version=PEN_ORIENTATION_ACK_VERSION;
    ack.animation_ms=gfx::Animation::PrefersReducedMotion()?0:PEN_ORIENTATION_ANIMATION_MS;
    ack.generation=generation_;ack.epoch=state->epoch;base::span(ack.session).copy_from(base::span(session_));
    io_->PostTask(FROM_HERE,base::BindOnce([](std::string directory,pen_orientation_ack value) {
      WriteObject(directory,"orientation-ui-ready.v1",value);
    },directory_,ack));
  }
}
void OrientationClient::Request(unsigned action,unsigned mode) {
  if(!state_ || sequence_==UINT32_MAX)return;
  if((action==PEN_ORIENT_AUTO || action==PEN_ORIENT_CALIBRATE) &&
     !pen_orientation_sensor_available(&*state_))return;
  PublishKeyboard();
  next_read_=base::TimeTicks();
  pen_orientation_request request{};request.magic=PEN_ORIENTATION_MAGIC;request.version=1;
  request.generation=generation_;request.sequence=++sequence_;request.action=action;request.mode=mode;
  base::span(request.session).copy_from(base::span(session_));
  io_->PostTask(FROM_HERE,base::BindOnce([](std::string directory,pen_orientation_request value) {
    WriteObject(directory,"orientation-request.v1",value);
  },directory_,request));
}
}  // namespace pen
