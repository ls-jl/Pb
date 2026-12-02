// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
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
