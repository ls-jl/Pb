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

#include <fcntl.h>
#include <sys/inotify.h>
#include <sys/stat.h>
#include <unistd.h>

#include "base/at_exit.h"
#include "base/check.h"
#include "base/command_line.h"
#include "base/containers/span.h"
#include "base/files/scoped_file.h"
#include "base/functional/bind.h"
#include "base/run_loop.h"
#include "base/task/single_thread_task_executor.h"
#include "base/task/thread_pool.h"
#include "base/task/thread_pool/thread_pool_instance.h"
#include "pen_browser/pen-keyboard-region.h"
#include "ui/gfx/animation/animation.h"

// No desktop animation settings service in the host test.
bool gfx::Animation::PrefersReducedMotion() { return false; }

namespace {
void Pump(int ms) {
  base::RunLoop run;
  base::SingleThreadTaskRunner::GetCurrentDefault()->PostDelayedTask(
      FROM_HERE,run.QuitClosure(),base::Milliseconds(ms));
  run.Run();
}
void Publish(const std::string& dir,const pen_orientation_state& state,
             const char* name="orientation-state.v1") {
  const auto stage=dir+"/stage";
  base::ScopedFD fd(open(stage.c_str(),O_WRONLY|O_CREAT|O_EXCL|O_CLOEXEC,0600));
  CHECK(fd.is_valid() && write(fd.get(),&state,sizeof(state))==sizeof(state));
  fd.reset();
  CHECK(rename(stage.c_str(),(dir+"/"+name).c_str())==0);
}
template<typename T> T Read(const std::string& path) {
  base::ScopedFD fd(open(path.c_str(),O_RDONLY|O_CLOEXEC));
  T value{};
  CHECK(fd.is_valid() && read(fd.get(),&value,sizeof(value))==sizeof(value));
  return value;
}
void Stable(const std::string& dir) {
  // Include the staging name and read closes to keep inotify from
  // coalescing consecutive renames or opens of the same file.
  base::ScopedFD events(inotify_init1(IN_CLOEXEC|IN_NONBLOCK));
  CHECK(inotify_add_watch(events.get(),dir.c_str(),IN_MOVED_FROM|IN_MOVED_TO)>=0);
  CHECK(inotify_add_watch(events.get(),(dir+"/orientation-state.v1").c_str(),
                          IN_OPEN|IN_CLOSE_NOWRITE)>=0);
  Pump(1500);
  std::array<uint8_t,4096> buffer;
  ssize_t n=read(events.get(),buffer.data(),buffer.size());
  CHECK(n>0);
  auto records=base::span(buffer).first(static_cast<size_t>(n));
  unsigned writes=0,opens=0;
  while(!records.empty()) {
    inotify_event event;
    base::byte_span_from_ref(event).copy_from(records.take_first<sizeof(event)>());
    records=records.subspan(event.len);
    if(event.mask&IN_OPEN)++opens;
    if(event.mask&IN_MOVED_TO)++writes;
  }
  printf("client idle 1.5s: %u state opens, %u keyboard writes (previous 30 each)\n",opens,writes);
  CHECK(opens>=1 && opens<=2 && writes>=7 && writes<=11);
}
}  // namespace

int main(int argc,char** argv) {
  base::AtExitManager exit_manager;
  base::CommandLine::Init(argc,argv);
  auto* command=base::CommandLine::ForCurrentProcess();
  const std::string directory=command->GetArgs().at(0);
  const std::string session="0123456789abcdef0123456789abcdef";
  command->AppendSwitchASCII("pen-session",session);
  command->AppendSwitchASCII("pen-control-generation","7");
  CHECK(!setenv("XDG_RUNTIME_DIR",directory.c_str(),1) && !mkdir(directory.c_str(),0700));
  base::SingleThreadTaskExecutor ui;
  base::ThreadPoolInstance::CreateAndStartWithDefaultParams("Orientation");
  auto io=base::ThreadPool::CreateSequencedTaskRunner(
      {base::MayBlock(),base::TaskShutdownBehavior::BLOCK_SHUTDOWN});
  pen_orientation_state state{};
  state.magic=PEN_ORIENTATION_MAGIC;state.version=1;state.generation=7;state.epoch=1;
  state.geometry={936,280,0,0,0};base::span(state.session).copy_from(session);
  const auto keyboard=directory+"/"+PEN_ORIENTATION_KEYBOARD_FILE;
  Publish(directory,state);
  bool open=false;
  unsigned applied=0;
  auto changed=base::BindRepeating([](unsigned* count,const pen_orientation_state&){
    ++*count;return true;
  },&applied);
  auto editing=base::BindRepeating([](bool* value){return *value;},&open);
  {
    pen::OrientationClient client(io,changed,editing);
    Pump(120);
    CHECK(applied==1 && client.state()==state && !Read<pen_orientation_keyboard>(keyboard).open);
    Stable(directory);
    open=true;client.KeyboardChanged();
    Pump(35);CHECK(Read<pen_orientation_keyboard>(keyboard).open);
    open=false;client.KeyboardChanged();
    Pump(35);CHECK(!Read<pen_orientation_keyboard>(keyboard).open);
    open=true;Publish(directory,state,PEN_KEYBOARD_REGION_FILE);
    Pump(90);CHECK(Read<pen_orientation_keyboard>(keyboard).open);
    open=false;client.Request(PEN_ORIENT_MANUAL,1);
    Pump(90);CHECK(!Read<pen_orientation_keyboard>(keyboard).open);
    auto request=Read<pen_orientation_request>(directory+"/orientation-request.v1");
    CHECK(pen_orientation_request_valid(&request,&state) && request.mode==1);
    state.sequence=request.sequence;state.phase=PEN_ORIENT_PREPARING;state.target=1;
    ++state.epoch;Publish(directory,state);
    Pump(150);CHECK(client.state()==state);
    auto ack=Read<pen_orientation_ack>(directory+"/orientation-ui-ready.v1");
    CHECK(ack.epoch==state.epoch && ack.generation==7 && ack.animation_ms==PEN_ORIENTATION_ANIMATION_MS);
    state.phase=PEN_ORIENT_IDLE;state.mode=1;Publish(directory,state);Pump(100);
    CHECK(client.state()==state);
    auto invalid=state;--invalid.epoch;Publish(directory,invalid);Pump(80);
    invalid=state;invalid.generation=8;Publish(directory,invalid);Pump(80);
    CHECK(client.state()==state && applied==3);
    // Lose the watched directory. Subsequent changes must be seen even
    // after the immediate rescan, without waiting for the slow watchdog.
    CHECK(!rename(directory.c_str(),(directory+".old").c_str()));
    CHECK(!mkdir(directory.c_str(),0700));Publish(directory,state);Pump(120);
    ++state.epoch;Publish(directory,state);Pump(150);
    CHECK(client.state()==state);
  }
  CHECK(!pen::CurrentOrientation());
  CHECK(!rename(directory.c_str(),(directory+".gone").c_str()));
  {
    pen::OrientationClient client(io,changed,editing);
    Pump(100);CHECK(!client.state());
    CHECK(!mkdir(directory.c_str(),0700));Publish(directory,state);Pump(150);
    CHECK(client.state()==state && !Read<pen_orientation_keyboard>(keyboard).open);
    Publish(directory,state);
  }
  Pump(80);CHECK(!pen::CurrentOrientation());
  base::ThreadPoolInstance::Get()->Shutdown();
}
