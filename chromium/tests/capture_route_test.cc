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
#include "pen-capture-route.h"
#include <cassert>
#include <memory>
#include <vector>

struct State {
  unsigned value = 0;
  bool closed = true, probed = true, write = true;
  uint64_t identity = 17;
  std::vector<unsigned> writes;
};
struct Hardware {
  std::shared_ptr<State> state = std::make_shared<State>();
  bool Probe(unsigned c, unsigned d) { return state->probed && c == 0 && d == 1; }
  bool Closed() const { return state->closed; }
  bool Read(unsigned& value) const { value = state->value; return true; }
  bool Write(unsigned value) {
    if (!state->write) return false;
    state->writes.push_back(value); state->value = value; return true;
  }
  unsigned Off() const { return 0; }
  unsigned On() const { return 1; }
  unsigned Element() const { return 9; }
  uint64_t Identity() const { return state->identity; }
  uint64_t Inode() const { return 10; }
};
using Owner = pen::CaptureRouteOwner<Hardware>;
const std::string session(32, 'a');
int main() {
  const std::string meb = "00-01: ff830000.pdm-rk817-hifi rk817-hifi-1 : ff830000.pdm-rk817-hifi rk817-hifi-1 : capture 1\n";
  const std::string y07 = "01-00: ff830000.pdm-rk817-hifi rk817-hifi-0 : ff830000.pdm-rk817-hifi rk817-hifi-0 : capture 1\n";
  assert(pen::CaptureRoutePDM(meb, 0, 1) && pen::CaptureRoutePDM(y07, 1, 0));
  assert(pen::CaptureRoutePDM(meb + y07, 1, 0));
  assert(pen::CaptureRoutePDM(std::string_view(y07).substr(0, y07.size() - 1), 1, 0));
  for (const auto& text : {std::string(), meb, y07 + y07, y07 + "01-00: unknown\n",
      "01-00: unknown\n" + y07, y07.substr(0, y07.size() - 1) + "extra\n", " " + y07,
      std::string("01-00: ff810000.sai-dummy_codec dummy-codec-0 : ff810000.sai-dummy_codec dummy-codec-0 : playback 1 : capture 1\n")})
    assert(!pen::CaptureRoutePDM(text, 1, 0));
  auto wrong = y07; wrong.replace(wrong.find("hifi-0"), 6, "hifi-1");
  assert(!pen::CaptureRoutePDM(wrong, 1, 0));
  assert(!pen::CaptureRoutePDM(y07, 0, 1) && !pen::CaptureRoutePDM(y07, 16, 0));
  char path[] = "/tmp/pen-route-test-XXXXXX";
  assert(mkdtemp(path));
  const std::string root(path);
  const auto journal = root + "/capture-route.journal";
  auto exists = [&]() { return access(journal.c_str(), F_OK) == 0; };
  auto make = [&](unsigned epoch = 1) { return std::make_unique<Owner>(root, session, epoch, "plughw:0,1"); };
  auto first = make(); auto state = first->hardware().state;
  state->closed = false;
  assert(!first->Acquire() && state->writes.empty() && !exists());
  state->closed = true; state->value = 2;
  assert(!first->Acquire() && state->writes.empty() && !exists());
  state->value = 0;
  unsigned checks = 0;
  assert(!first->Acquire([&] { return ++checks < 2; }) && checks == 2 && state->writes.empty() && !exists());
  assert(first->Acquire() && exists() && state->value == 1);
  struct stat info{}; assert(!lstat(journal.c_str(), &info) && (info.st_mode & 0777) == 0600);
  auto competing = make(); competing->hardware().state = state;
  assert(!competing->Acquire() && !competing->Recover());
  assert(first->Acquire() && first->Acquire() && first->Acquire() && !first->Acquire());
  state->closed = false;
  for (int n = 0; n < 4; ++n) first->Release();
  assert(!first->Poll() && exists() && state->value == 1);
  state->closed = true;
  assert(first->Poll() && !exists() && state->value == 0);
  assert(state->writes == std::vector<unsigned>({1, 0}));
  assert(first->Acquire());
  // Abrupt browser death closes the flock but deliberately leaves durable intent.
  first.reset(); assert(exists() && state->value == 1);
  auto recovery = make(2); recovery->hardware().state = state;
  assert(!recovery->Recover() && exists() && state->value == 1);
  recovery = make(); recovery->hardware().state = state;
  state->identity = 99;
  assert(!recovery->Recover() && exists() && state->value == 1);
  state->identity = 17;
  state->closed = false;
  assert(!recovery->Recover() && exists());
  state->closed = true;
  assert(recovery->Poll() && !exists() && state->value == 0);
  assert(recovery->Acquire());
  state->value = 2; recovery->Release();
  assert(!recovery->Poll() && exists() && state->value == 2);
  state->value = 1; state->write = false;
  assert(!recovery->Poll() && exists() && state->value == 1);
  state->write = true;
  assert(recovery->Poll() && !exists() && state->value == 0);
  // Unknown/stale journals, symlinks, wrong permissions and noncanonical input
  // never become permission to write an unrelated control.
  assert(symlink("/dev/null", journal.c_str()) == 0);
  assert(!recovery->Acquire() && !recovery->Recover());
  assert(unlink(journal.c_str()) == 0);
  assert(chmod(root.c_str(), 0755) == 0);
  assert(!recovery->Acquire());
  assert(chmod(root.c_str(), 0700) == 0);
  unsigned c = 0, d = 0;
  for (const char* invalid : {"hw:0,1", "plughw:00,1", "plughw:16,0", "plughw:0,1\n", "plughw:0,1;id"})
    assert(!pen::CaptureRouteDevice(invalid, c, d));
  assert(unlink((root + "/capture-route.lock").c_str()) == 0);
  assert(rmdir(root.c_str()) == 0);
}
