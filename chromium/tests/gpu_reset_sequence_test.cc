// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#include "gpu_reset_sequence.h"
#include <cassert>
using namespace pen::diagnostic;
struct Fixture final : ResetOperations {
  unsigned resets=0,draws=0,count=17,fail=0;
  bool admit=true,advance=true;
  bool Admit() override {return admit;}
  bool Draw(unsigned sequence) override {++draws;return sequence<=3;}
  bool Counter(uint32_t& value) override {value=count;return true;}
  bool ResetAndWait() override {
    ++resets;if(resets==fail)return false;
    if(advance)count+=2;
    return true;
  }
};
int main() {
  Fixture normal;auto result=RunResetSequence(normal);
  assert(result.success() && normal.draws==4 && normal.resets==3);
  Fixture rejected;rejected.admit=false;
  assert(!RunResetSequence(rejected).success() && !rejected.draws && !rejected.resets);
  for(unsigned fail=1;fail<=3;++fail) {
    Fixture f;f.fail=fail;result=RunResetSequence(f);
    assert(!result.success() && result.reset_error && f.resets==fail && f.draws==fail);
  }
  Fixture stale;stale.advance=false;result=RunResetSequence(stale);
  assert(!result.success() && stale.resets==1 && stale.draws==1);
  uint8_t pixel[4];ResetColor(3,pixel);assert(ResetPixels(3,pixel));
  pixel[0]=0;assert(!ResetPixels(3,pixel));
  ResetColor(1,pixel);pixel[3]=0;assert(!ResetPixels(1,pixel));
}
