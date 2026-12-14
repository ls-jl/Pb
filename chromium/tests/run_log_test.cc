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
#include "pen-device-consent.h"
#include "pen-run-log.h"
#include "pen-run-evidence.h"
#include <cassert>
#include <dirent.h>
#include <sys/wait.h>
#include <signal.h>

int main(int argc,char** argv) {
  assert(argc==2);
  std::string work=argv[1];
  int parent=pen::private_state::Directory(work);assert(parent>=0);
  int dir=pen::private_state::Child(parent,"diagnostics");assert(dir>=0);
  assert(pen::private_state::Atomic(dir,"launch-consent","beta-"+std::string(32,'a')));
  pen::device_consent::State consent;
  assert(pen::device_consent::Load(dir,consent) && !consent.enabled() && !consent.decided());
  assert(pen::private_state::Read(dir,"launch-consent",64)=="off");
  assert(pen::device_consent::Set(dir,true,consent) && consent.enabled());
  auto old=consent.epoch;
  assert(pen::device_consent::Permitted(dir,old));
  assert(pen::device_consent::Set(dir,false,consent) && consent.decided());
  assert(!pen::device_consent::Permitted(dir,old));
  assert(pen::device_consent::Set(dir,true,consent) && consent.epoch!=old);
  assert(!pen::device_consent::Permitted(dir,old));
  assert(pen::private_state::Atomic(dir,"launch-consent","off"));
  assert(!pen::device_consent::Permitted(dir,consent.epoch));
  assert(!pen::device_consent::Load(dir,consent));
  assert(pen::private_state::Atomic(dir,"device-consent-v2","corrupt"));
  assert(pen::device_consent::Load(dir,consent) && !consent.enabled() && !consent.decided());
  close(dir);close(parent);
  pen::run_log::Journal log(work);assert(log.valid());
  assert(log.Enabled());
  assert(log.Append("Pen local: application-open",true));
  assert(log.Append("console secret https://private.invalid/?token=secret",true));
  assert(log.Append("Pen GPU text=private password=secret",true));
  assert(log.Append("Pen GPU preference: source=Alice",true));
  assert(log.Append("[1:1:INFO:CONSOLE(0)] Pen native supervisor: generation=99",true));
  assert(log.Snapshot().find("secret")==std::string::npos);
  assert(log.Snapshot().find("Alice")==std::string::npos);
  assert(log.Snapshot().find("generation=99")==std::string::npos);
  assert(log.Append("Pen local: event=browser stage=10 result=1 input=1 presented=1 generation=2 count=1",true));
  assert(log.Append("Pen local: event=browser stage=11 result=1 generation=2 count=1",true));
  assert(log.Append("Pen local: event=browser stage=11 result=1 generation=3 count=1 url=https://private.invalid",true));
  assert(log.Snapshot().find("stage=10 result=1 input=1 presented=1 generation=2 count=1")!=std::string::npos);
  assert(log.Snapshot().find("stage=11 result=1 generation=2 count=1")!=std::string::npos);
  assert(log.Snapshot().find("private.invalid")==std::string::npos);
  assert(log.Snapshot().find("generation=3")==std::string::npos);
  assert(log.Append("[1:1:ERROR:alsa_output.cc:1] Failure preparing stream (private https://example.invalid)",true));
  assert(log.Snapshot().find("prepare_failed")!=std::string::npos);
  assert(log.Snapshot().find("example.invalid")==std::string::npos);
  for(const auto* event:{"null_stdin_preserved","null_stdin_unavailable"}) {
    const auto line=std::string("Pen audio stdio: ")+event;
    assert(pen::run_log::Sanitize("[1:1:WARNING:audio_manager_alsa.cc:1] "+line)==line);
    assert(pen::run_log::Sanitize(line)==line);
    assert(pen::run_log::Sanitize("[1:1:WARNING:unrelated.cc:1] "+line).empty());
    assert(pen::run_log::Sanitize(line+" private").empty());
  }
  const std::string audio="[1:1:WARNING:pen_audio_routes.cc(128)] ";
  assert(log.Append(audio+"Pen audio route result: generation=4 ready=1 muted=0 route=speaker",true));
  assert(log.Append(audio+"Pen audio playback failure: generation=4 route=bluetooth muted=1",true));
  assert(log.Append(audio+"Pen audio speaker recovery: event=scheduled delay_ms=250",true));
  assert(log.Append(audio+"Pen audio speaker recovery: retry",true));
  assert(log.Append(audio+"Pen audio service: disconnected",true));
  assert(log.Append(audio+"Pen audio gain: percent=100",true));
  assert(log.Snapshot().find("generation=4 ready=1 muted=0 route=speaker")!=std::string::npos);
  assert(log.Snapshot().find("generation=4 route=bluetooth muted=1")!=std::string::npos);
  assert(log.Snapshot().find("scheduled delay_ms=250")!=std::string::npos);
  assert(log.Snapshot().find("Pen audio speaker recovery: retry")!=std::string::npos);
  assert(log.Snapshot().find("Pen audio service: disconnected")!=std::string::npos);
  assert(log.Snapshot().find("Pen audio gain: percent=100")!=std::string::npos);
  const auto canonical=pen::run_log::Sanitize(audio+"Pen audio route result: generation=5 ready=1 muted=0 route=speaker");
  assert(!canonical.empty() && pen::run_log::Sanitize(canonical)==canonical);
  assert(log.Append(canonical,true));
  assert(log.Snapshot().find("generation=5 ready=1 muted=0 route=speaker")!=std::string::npos);
  assert(log.Append("[1:1:WARNING:unrelated.cc(12)] Pen audio route result: generation=777 ready=1 muted=0 route=speaker",true));
  assert(log.Append("[1:1:INFO:CONSOLE(0)] Pen audio gain: percent=888",true));
  assert(log.Append(audio+"Pen audio gain: percent=999 url=https://private.invalid",true));
  assert(log.Snapshot().find("777")==std::string::npos);
  assert(log.Snapshot().find("888")==std::string::npos);
  assert(log.Snapshot().find("999")==std::string::npos);
  std::string padding;for(int i=0;i<140;++i)padding+=" count=12345678901234567890";
  for(int i=0;i<700;++i)assert(log.Append("Pen native supervisor: generation="+std::to_string(i)+padding));
  assert(log.Bytes()<=pen::run_log::kLimit && log.Bytes()>1900*1024);
  auto latest=log.Snapshot();
  assert(latest.find("application-open")==std::string::npos && latest.find("generation=699 ")!=std::string::npos);
  assert(latest.size()<pen::run_log::kLimit);
  // A real child can die without a destructor; subsequent sessions recover it.
  pid_t child=fork();assert(child>=0);
  if(!child){pen::run_log::Journal next(work);assert(next.Append("Pen local: code=901",true));raise(SIGKILL);_exit(1);}
  int status=0;assert(waitpid(child,&status,0)==child && WIFSIGNALED(status));
  assert(pen::run_log::Journal(work).Snapshot().find("code=901")!=std::string::npos);
  assert(pen::run_log::Journal(work).Append("Pen local: code=902",true));
  assert(pen::run_log::Journal(work).Snapshot().find("code=902")!=std::string::npos);
  assert(pen::run_log::Journal(work).Sync());
  pen::run_log::Journal peer(work);
  const auto before=log.Snapshot();
  const auto initial=log.RecordingEpoch();
  child=fork();assert(child>=0);
  if(!child)_exit(peer.SetEnabled(false)?0:1);
  assert(waitpid(child,&status,0)==child && WIFEXITED(status) && !WEXITSTATUS(status));
  assert(!log.Enabled() && !pen::run_log::Journal(work).Enabled());
  assert(log.Append("Pen local: code=903",true) && log.Snapshot()==before);
  parent=pen::private_state::Directory(work);assert(parent>=0);
  for(const char* name:{"chromium.log","weston.log","browser.unreceipted-run.json"})
    assert(pen::private_state::Atomic(parent,name,"legacy"));
  assert(pen::private_state::Atomic(parent,"browser-exit.json","{}"));
  std::string receipt,error;
  assert(pen::run_evidence::Preserve(work,false,receipt,error) && receipt=="{}");
  auto bundle=pen::private_state::Read(parent,"browser.previous-run.json",4096);
  assert(bundle.find("\"receipt\":\"7b7d\",\"app\":\"\",\"weston\":\"\"")!=std::string::npos);
  assert(peer.Clear() && !log.Enabled() && !log.Bytes() && log.Snapshot().empty());
  for(const char* name:{"chromium.log","weston.log","browser.previous-run.json","browser.unreceipted-run.json"})
    assert(faccessat(parent,name,F_OK,0)<0 && errno==ENOENT);
  assert(pen::private_state::Read(parent,"browser-exit.json",2)=="{}");
  assert(log.Clear() && peer.SetEnabled(true) && log.Enabled());
  assert(pen::private_state::Atomic(parent,"chromium.log","legacy"));
  assert(pen::run_evidence::Preserve(work,true,receipt,error));
  assert(pen::private_state::Read(parent,"browser.previous-run.json",4096)==bundle);
  close(parent);
  assert(log.Append("Pen local: code=904",true,&initial) && !peer.Bytes());
  const auto pending=peer.RecordingEpoch();
  assert(log.Append("Pen local: code=905") && peer.Bytes());
  dir=pen::private_state::Directory(work+"/run-logs");assert(dir>=0);
  assert(pen::private_state::Atomic(dir,"segment-0","torn"));
  assert(pen::private_state::Atomic(dir,"other","keep"));
  assert(log.Clear() && peer.Enabled() && !peer.Bytes());
  assert(faccessat(dir,"segment-0",F_OK,0)<0 && errno==ENOENT);
  assert(pen::private_state::Read(dir,"other",4)=="keep");
  assert(peer.Append("Pen local: code=906",true,&pending) && log.Snapshot().empty());
  assert(pen::private_state::Atomic(dir,"recording","corrupt"));
  assert(!peer.Enabled() && log.Append("Pen local: code=907") && !peer.Bytes());
  assert(log.SetEnabled(true) && peer.Append("Pen local: code=908") && log.Bytes());
  close(dir);
  puts("Production log/consent: rotation, privacy, crash, migration, pause, clear and stale epochs pass");
}
