#include "pen_keyboard_performance.h"
#include <cassert>
int main() {
  using Perf=pen::KeyboardPerformance;
  Perf perf;
  assert(perf.Take()[Perf::kRead].P95()==0);
  for(int i=0;i<100;++i)perf.Record(Perf::kRead,i<95?750:150000);
  const auto report=perf.Take();
  assert(report[Perf::kRead].count==100 && report[Perf::kRead].P95()==1000);
  assert(report[Perf::kRead].max_us==150000);
  assert(perf.Take()[Perf::kRead].count==0);
  {Perf::Scope disabled(nullptr,Perf::kRead);}
  {Perf::Scope timer(&perf,Perf::kLayout);}
  assert(perf.Take()[Perf::kLayout].count==1);
}
