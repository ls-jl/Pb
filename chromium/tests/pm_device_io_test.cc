// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#define main pen_pm_device_entry
#include "pm_device_test.cc"
#undef main
#include <cassert>
int main(int argc,char** argv) {
  assert(argc==2);
  assert(read(argv[1])=="fixture");
  assert(!birth(std::to_string(getpid())).empty());
  rtc_time date{};
  assert(pen::diagnostic::EpochToRtc(0,date));
  int64_t epoch=-1;
  assert(pen::diagnostic::RtcToEpoch(date,epoch) && epoch==0);
  date.tm_year=124;date.tm_mon=1;date.tm_mday=29;
  assert(pen::diagnostic::RtcToEpoch(date,epoch));
  date.tm_mday=30;assert(!pen::diagnostic::RtcToEpoch(date,epoch));
}
