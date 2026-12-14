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
#include "gpu_fault_sequence.h"
#include <cassert>
#include <initializer_list>
struct Io final : pen::diagnostic::FaultOperations {
  int arm=0,status=0,reads=0,draws=0,writes=0,ticks=0;
  bool admitted=true,inject_ok=true,read_ok=true,delayed=false,timeout=false;
  bool Admit() override {return admitted;}
  bool Draw(unsigned n) override {assert(n==0 && !writes);++draws;return true;}
  bool ReadFault(int& a,int& s) override {
    ++reads;if(!read_ok)return false;
    if(writes && arm==2 && !timeout && (!delayed || ticks>0))status=3;
    a=arm;s=status;return true;
  }
  bool InjectFault() override {assert(!writes++ && draws==1);if(!inject_ok)return false;arm=2;status=2;return true;}
  bool WaitTick() override {++ticks;assert(ticks<=1);return !timeout;}
};
int main() {
  for(bool delay:{false,true}) {Io io;io.delayed=delay;assert(pen::diagnostic::RunFaultSequence(io).success());assert(io.draws==1 && io.writes==1);}
  {Io io;io.admitted=false;assert(!pen::diagnostic::RunFaultSequence(io).success() && !io.draws && !io.writes);}
  {Io io;io.arm=1;assert(!pen::diagnostic::RunFaultSequence(io).success() && !io.draws && !io.writes);}
  {Io io;io.inject_ok=false;assert(!pen::diagnostic::RunFaultSequence(io).success() && io.writes==1 && io.draws==1);}
  {Io io;io.timeout=true;auto result=pen::diagnostic::RunFaultSequence(io);assert(!result.success() && !result.retired && result.status==2 && io.writes==1 && io.draws==1);}
  {Io io;io.read_ok=false;assert(!pen::diagnostic::RunFaultSequence(io).success() && !io.writes);}
}
