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
#include "../shared/pen-process-identity.h"
#include <cassert>
#include <cstdio>
#include <initializer_list>
int main() {
  const auto uid=geteuid();const auto gid=getegid();
  assert(!pen::security::ApplicationUid(0));
  assert(!pen::security::ApplicationUid(49999));
  assert(pen::security::ApplicationUid(50000));
  assert(pen::security::ApplicationUid(59999));
  assert(!pen::security::ApplicationUid(60000));
  for(unsigned invalid:{0u,1000u,49999u,60000u,65534u}) {
    const auto result=pen::security::DropIdentity(invalid);
    assert(!result.ok && result.error==EINVAL);
    assert(geteuid()==uid && getegid()==gid);
  }
  if(uid!=58973)assert(!pen::security::InspectIdentity(58973).ok);
  puts("Identity range and observation fail closed without mutating host credentials; positive drop is tested on pens");
}
