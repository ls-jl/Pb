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
// Actual ownership coordinator; only kernel/sysfs/probe IO is mocked.
#include "../runtime/pen-gpu-owner-state.h"
#include <cassert>
#include <string>
#include <vector>

using namespace pen::gpu;
struct Fake : Operations {
  bool existing=false, admitted=true, cancelled=false, probe=true, writable=true, verifiable=true;
  bool returned=true, unknownProbe=false;
  int fail=-1;
  LoadResult failure=LoadResult::Rejected;
  std::vector<unsigned> loaded,removed;
  std::vector<Snapshot> records;
  bool Existing() override { return existing; }
  bool Admit() override { return admitted; }
  bool Cancelled() override { return cancelled; }
  bool Journal(const Snapshot& state) override { records.push_back(state);return writable; }
  LoadResult Load(unsigned index,Identity& identity) override {
    if(static_cast<int>(index)==fail)return failure;
    loaded.push_back(index);identity={1,index+10,"note"};return LoadResult::Loaded;
  }
  bool Verify(unsigned,const Identity&) override { return verifiable; }
  bool Remove(unsigned index,const Identity&) override { removed.push_back(index);return true; }
  ProbeResult Probe() override { return unknownProbe?ProbeResult::Unknown:probe?ProbeResult::Ready:ProbeResult::Failed; }
  bool Returned() override { return returned; }
};

int main() {
  {
    Fake ops;Owner owner(ops);
    assert(owner.Start()==Profile::Gpu && owner.state().count()==3);
    assert(ops.loaded==std::vector<unsigned>({0,1,2}));
    assert(owner.Stop(false) && owner.state().count()==0);
    assert(ops.removed==std::vector<unsigned>({2,1,0}));
    assert(owner.Stop(false) && ops.removed.size()==3);
    for(unsigned index=0;index<3;++index) {
      bool intent=false;
      for(const auto& row:ops.records)if(row.phase==Phase::Loading && row.operation==static_cast<int>(index))intent=true;
      assert(intent);
    }
  }
  {
    Fake ops;ops.existing=true;Owner owner(ops);
    assert(owner.Start()==Profile::Gpu && owner.state().borrowed);
    assert(owner.Stop(true) && ops.loaded.empty() && ops.removed.empty());
  }
  {
    Fake ops;ops.admitted=false;Owner owner(ops);
    assert(owner.Start()==Profile::Unavailable && owner.Stop(false));
    assert(ops.loaded.empty() && ops.removed.empty());
  }
  {
    Fake ops;ops.fail=1;Owner owner(ops);
    assert(owner.Start()==Profile::Unavailable && owner.state().count()==0);
    assert(ops.loaded==std::vector<unsigned>({0}) && ops.removed==std::vector<unsigned>({0}));
  }
  {
    Fake ops;ops.fail=2;ops.failure=LoadResult::Unknown;Owner owner(ops);
    assert(owner.Start()==Profile::Error && owner.state().uncertain);
    assert(!owner.Stop(false) && ops.removed.empty() && owner.state().count()==2);
  }
  {
    Fake ops;ops.probe=false;Owner owner(ops);
    assert(owner.Start()==Profile::Fallback && owner.state().count()==0);
    assert(ops.removed==std::vector<unsigned>({2,1,0}));
  }
  {
    Fake ops;Owner owner(ops);assert(owner.Start()==Profile::Gpu);
    ops.verifiable=false;assert(!owner.Stop(false) && ops.removed.empty());
    ops.verifiable=true;assert(owner.Stop(false) && ops.removed.size()==3);
  }
  {
    Fake ops;Owner owner(ops);assert(owner.Start()==Profile::Gpu);
    assert(!owner.Stop(true) && ops.removed.empty() && owner.state().count()==3);
  }
  {
    Fake ops;ops.writable=false;Owner owner(ops);
    assert(owner.Start()==Profile::Error && ops.loaded.empty());
  }
  {
    Fake ops;ops.cancelled=true;Owner owner(ops);
    assert(owner.Start()==Profile::Error && ops.loaded.empty());
  }
  {
    Fake ops;ops.existing=true;ops.unknownProbe=true;Owner owner(ops);
    assert(owner.Start()==Profile::Error && !owner.Stop(false));
  }
  {
    Fake ops;ops.probe=false;ops.returned=false;Owner owner(ops);
    assert(owner.Start()==Profile::Error && owner.state().uncertain);
  }
  return 0;
}
