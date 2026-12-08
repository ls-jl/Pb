// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#include "pen_browser/pen_orientation_client.h"
#include "pen_browser/pen_exit.h"
#include "base/command_line.h"
#include "base/containers/span.h"
#include "base/files/file.h"
#include "base/files/scoped_file.h"
#include "base/functional/bind.h"
#include "base/strings/string_number_conversions.h"
#include "base/strings/string_view_util.h"
#include "ui/gfx/animation/animation.h"
#include <cstdlib>
#include <cstring>
#include <algorithm>
#include <array>
#include <bit>
#include <fcntl.h>
#include <sys/stat.h>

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
template<class T> void WriteObject(const std::string& directory,const char* name,const T& value) {
  const auto bytes=std::bit_cast<std::array<char,sizeof(T)>>(value);
  WriteSessionFile(directory,name,std::string(base::as_string_view(base::span(bytes))));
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
  timer_.Start(FROM_HERE,base::Milliseconds(50),this,&OrientationClient::Poll);
  Poll();
}
OrientationClient::~OrientationClient() {current.reset();}
void OrientationClient::Poll() {
  if(pending_)return;
  pending_=true;
  pen_orientation_keyboard editing{};
  editing.magic=PEN_ORIENTATION_MAGIC;editing.version=1;editing.generation=generation_;
  editing.open=keyboard_open_.Run();
  editing.observed_ns=base::TimeTicks::Now().since_origin().InNanoseconds();
  base::span(editing.session).copy_from(base::span(session_));
  io_->PostTaskAndReplyWithResult(FROM_HERE,base::BindOnce([](std::string directory,
      std::string session,uint32_t generation,pen_orientation_keyboard value) {
    WriteObject(directory,PEN_ORIENTATION_KEYBOARD_FILE,value);
    return ReadState(directory,session,generation);
  },directory_,session_,generation_,editing),
      base::BindOnce(&OrientationClient::Read,weak_factory_.GetWeakPtr()));
}
void OrientationClient::Read(std::optional<pen_orientation_state> state) {
  pending_=false;
  if(!state || (state_ && (state->epoch<state_->epoch || state->sequence<state_->sequence)))return;
  if(state_ && *state_==*state)return;
  const auto previous=state_;
  state_=state;current=state;
  sequence_=std::max(sequence_,state->sequence);
  auto alive=weak_factory_.GetWeakPtr();
  bool applied=changed_.Run(*state);
  if(!alive)return;
  if(!applied){state_=previous;current=previous;return;}
  if(state->phase!=PEN_ORIENT_IDLE) {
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
  pen_orientation_request request{};request.magic=PEN_ORIENTATION_MAGIC;request.version=1;
  request.generation=generation_;request.sequence=++sequence_;request.action=action;request.mode=mode;
  base::span(request.session).copy_from(base::span(session_));
  io_->PostTask(FROM_HERE,base::BindOnce([](std::string directory,pen_orientation_request value) {
    WriteObject(directory,"orientation-request.v1",value);
  },directory_,request));
}
}  // namespace pen
