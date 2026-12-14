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
#include "pm_device_transaction.h"
#include <cassert>
#include <string>
#include <vector>

using namespace pen::diagnostic;
struct Fixture final : PmOperations {
  std::string test="[none] devices",times="0",control="auto",state="freeze mem";
  std::vector<std::string> writes;
  unsigned fail=0;
  bool admit=true,partial=false;
  unsigned foreign=0;
  bool Admit() override { return admit; }
  std::string Read(PmFile file) override {
    switch(file) {
      case PmFile::Test:return test;
      case PmFile::Times:return times;
      case PmFile::Control:return control;
      case PmFile::State:return state;
    }
    return {};
  }
  bool Write(PmFile file,const std::string& value) override {
    writes.push_back(std::to_string(static_cast<int>(file))+"="+value);
    const bool ok=writes.size()!=fail;
    if(!ok && !partial)return false;
    switch(file) {
      case PmFile::Test:test="["+value+"] none devices";break;
      case PmFile::Times:times=value;break;
      case PmFile::Control:control=value;break;
      case PmFile::State:
        if(foreign==1)test="[platform] none devices";
        if(foreign==2)control="foreign";
        if(foreign==3)times="foreign";
        break;
    }
    return ok;
  }
};
int main() {
  Fixture normal;
  auto result=RunDevicePmTest(normal);
  assert(result.attempted && result.kernel_returned && result.restored);
  assert(normal.times=="0" && normal.control=="auto" && SelectedPmTest(normal.test)=="none");
  assert(normal.writes.size()==7 && normal.writes[3]=="3=mem");
  for(unsigned failure=1;failure<=7;++failure) {
    Fixture f;f.fail=failure;
    result=RunDevicePmTest(f);
    assert(!result.success());
    if(failure<=4)assert(result.restored);
    else assert(!result.restored);
  }
  for(unsigned failure=1;failure<=3;++failure) {
    Fixture f;f.fail=failure;f.partial=true;
    result=RunDevicePmTest(f);
    assert(!result.success() && result.restored && !result.attempted);
  }
  for(unsigned foreign=1;foreign<=3;++foreign) {
    Fixture f;f.foreign=foreign;result=RunDevicePmTest(f);
    assert(result.attempted && result.kernel_returned && !result.restored);
    if(foreign==1)assert(SelectedPmTest(f.test)=="platform");
    if(foreign==2)assert(f.control=="foreign");
    if(foreign==3)assert(f.times=="foreign");
  }
  for(unsigned variant=0;variant<6;++variant) {
    Fixture f;
    switch(variant) {
      case 0:f.admit=false;break;
      case 1:f.test="none [devices]";break;
      case 2:f.test="[none] [devices]";break;
      case 3:f.times="unknown";break;
      case 4:f.control="unknown";break;
      case 5:f.state="freeze";break;
    }
    assert(!RunDevicePmTest(f).success() && f.writes.empty());
  }
  Fixture on;on.control="on";on.times="1";
  assert(RunDevicePmTest(on).success() && on.control=="on" && on.times=="1");
}
