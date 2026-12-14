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
#include "../runtime/pen-session-swap.h"
#include <cassert>
#include <filesystem>
#include <functional>

namespace fs=std::filesystem;
using namespace pen::memory;
struct Fake final : SwapOperations {
  std::atomic<bool> active{false},deny_disable{false},unknown{false};
  std::atomic<int> initialize{0},enabled{0},disabled{0};
  bool deny_initialize=false;
  SwapPresence Presence(const std::string&) override {
    return unknown?SwapPresence::Unknown:active?SwapPresence::Active:SwapPresence::Absent;
  }
  bool Initialize(const std::string&) override {++initialize;return !deny_initialize;}
  bool Enable(const std::string&) override {++enabled;active=true;return true;}
  bool Disable(const std::string&) override {
    ++disabled;if(deny_disable){errno=ENOMEM;return false;}active=false;return true;
  }
  bool CommandPending() const override{return false;}
};
std::string read(const fs::path& path) {
  std::ifstream input(path);return {std::istreambuf_iterator<char>(input),std::istreambuf_iterator<char>()};
}
void wait(const std::function<bool()>& test) {
  const auto end=std::chrono::steady_clock::now()+std::chrono::seconds(5);
  while(!test() && std::chrono::steady_clock::now()<end)std::this_thread::sleep_for(std::chrono::milliseconds(5));
  assert(test());
}
int main(int argc,char** argv) {
  assert(argc==2);
  const fs::path root=argv[1];
  auto make=[&](const char* name){auto path=root/name;assert(mkdir(path.c_str(),0700)==0);return path;};
  {
    std::istringstream valid("Filename Type Size Used Priority\n/userdisk/test\\040swap file 262140 16 -3\n");
    assert(ReadSwapPresence(valid,"/userdisk/test swap")==SwapPresence::Active);
    std::istringstream missing("Filename Type Size Used Priority\n");
    assert(ReadSwapPresence(missing,"/ours")==SwapPresence::Absent);
    std::istringstream malformed("Filename Type Size Used Priority\n/a file 10 11 -3\n");
    assert(ReadSwapPresence(malformed,"/ours")==SwapPresence::Unknown);
    std::istringstream no_header("unavailable\n");
    assert(ReadSwapPresence(no_header,"/ours")==SwapPresence::Unknown);
    assert(DecodeSwapPath("/a\\00").empty());
  }
  {
    auto base=make("normal");Fake ops;SessionSwap owner(base,ops);owner.Start();
    wait([&]{return read(base/"platform-memory/status").find("\"phase\":\"active\"")!=std::string::npos;});
    const auto file=base/"platform-memory/session.swap";struct stat st{};
    assert(!stat(file.c_str(),&st) && st.st_size==SessionSwap::kBytes && (st.st_mode&0777)==0600);
    assert(owner.Finish() && !fs::exists(file) && !ops.active);
    assert(ops.initialize==1 && ops.enabled==1 && ops.disabled==1);
    assert(owner.Finish() && ops.disabled==1);
  }
  {
    auto base=make("recovery");Fake ops;ops.deny_disable=true;
    {
      SessionSwap owner(base,ops);owner.Start();wait([&]{return ops.active.load();});
      assert(!owner.Finish() && fs::exists(base/"platform-memory/session.swap"));
      assert(read(base/"platform-memory/status").find("cleanup-pending")!=std::string::npos);
    }
    assert(ops.disabled==1);ops.deny_disable=false;
    SessionSwap recovered(base,ops);recovered.Start();wait([&]{return ops.enabled==2;});
    assert(recovered.Finish() && !fs::exists(base/"platform-memory/session.swap"));
    assert(ops.disabled==3);
  }
  {
    auto base=make("busy");Fake ops;SessionSwap owner(base,ops);owner.Start();
    wait([&]{return read(base/"platform-memory/status").find("\"phase\":\"active\"")!=std::string::npos;});
    const auto status=read(base/"platform-memory/status");
    SessionSwap other(base,ops);other.Start();std::this_thread::sleep_for(std::chrono::milliseconds(50));
    assert(other.Finish() && ops.enabled==1 && read(base/"platform-memory/status")==status);
    assert(owner.Finish());
  }
  {
    auto base=make("symlink");auto dir=base/"platform-memory";assert(mkdir(dir.c_str(),0700)==0);
    auto foreign=base/"keep";{std::ofstream out(foreign);out<<"preserve";}
    fs::create_symlink(foreign,dir/"session.swap");
    Fake ops;SessionSwap owner(base,ops);owner.Start();
    wait([&]{return fs::exists(dir/"status");});
    assert(!owner.Finish() && read(foreign)=="preserve" && fs::is_symlink(dir/"session.swap"));
    assert(ops.initialize==0 && ops.enabled==0 && ops.disabled==0);
  }
  {
    auto base=make("bad-inode");auto dir=base/"platform-memory";assert(mkdir(dir.c_str(),0700)==0);
    {std::ofstream out(dir/"session.swap");out<<"do not delete";}chmod((dir/"session.swap").c_str(),0600);
    {std::ofstream out(dir/"lease");out<<"1:2\n";}chmod((dir/"lease").c_str(),0600);
    Fake ops;SessionSwap owner(base,ops);owner.Start();wait([&]{return fs::exists(dir/"status");});
    assert(!owner.Finish() && read(dir/"session.swap")=="do not delete" && ops.enabled==0);
  }
  {
    auto base=make("unknown");Fake ops;ops.unknown=true;
    SessionSwap owner(base,ops);owner.Start();wait([&]{return fs::exists(base/"platform-memory/status");});
    assert(!owner.Finish() && ops.enabled==0 && ops.disabled==0);
  }
  {
    auto base=make("initialize-failure");Fake ops;ops.deny_initialize=true;
    SessionSwap owner(base,ops);owner.Start();wait([&]{return ops.initialize==1;});
    assert(owner.Finish() && !fs::exists(base/"platform-memory/session.swap") && ops.enabled==0);
    assert(read(base/"platform-memory/status").find("activation-failed")!=std::string::npos);
  }
  {
    auto base=make("torn-status");auto dir=base/"platform-memory";assert(mkdir(dir.c_str(),0700)==0);
    {std::ofstream out(dir/"status.new");out<<"partial write from previous process";}
    chmod((dir/"status.new").c_str(),0600);
    Fake ops;SessionSwap owner(base,ops);owner.Start();
    wait([&]{return read(dir/"status").find("\"phase\":\"active\"")!=std::string::npos;});
    assert(owner.Finish() && !fs::exists(dir/"status.new"));
    assert(read(dir/"status").find("\"phase\":\"removed\"")!=std::string::npos);
  }
  {
    auto base=make("stopped-before-start");Fake ops;SessionSwap owner(base,ops);
    assert(owner.Finish());owner.Start();assert(ops.initialize==0 && !fs::exists(base/"platform-memory"));
  }
  puts("Session swap: real ownership, lease/inode checks, bounded admission, cancellation, retention and recovery passed");
}
